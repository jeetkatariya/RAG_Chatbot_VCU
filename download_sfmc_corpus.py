#!/usr/bin/env python3
"""
download_sfmc_corpus.py

Downloads public content for a Student Financial Management Center RAG bot:
- VCU Student Financial Services (HTML + PDFs) via crawling from seeds (sfs.vcu.edu)
- SCHEV informational pages (HTML) + SCHEV research reports (HTML/PDF/CSV when discoverable)
- Federal Student Aid (studentaid.gov) via sitemap (HTML/PDF), respecting robots.txt crawl-delay and disallows
- CFPB Paying for College (consumerfinance.gov) via sitemap (HTML/PDF), respecting robots.txt disallows

Output (RAG-friendly):
data/
  raw/<source>/...                 # raw HTML/PDF/CSV
  processed/docs.jsonl             # extracted text + metadata per document
  chunks/chunks.jsonl              # chunked text for embeddings

Install:
  pip install requests beautifulsoup4 trafilatura pypdf

Run:
  python download_sfmc_corpus.py --out data --max-vcu 600 --max-schev 500 --max-fsa 1500 --max-cfpb 1500
"""

import argparse
import csv as csvlib
import gzip
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup

import trafilatura
from pypdf import PdfReader


# -----------------------------
# Config: seeds and filters
# -----------------------------

VCU_SEEDS = [
    "https://sfs.vcu.edu/financial-aid/",         # :contentReference[oaicite:5]{index=5}
    "https://sfs.vcu.edu/billing-and-payments/",  # :contentReference[oaicite:6]{index=6}
    "https://sfs.vcu.edu/forms/",                 # :contentReference[oaicite:7]{index=7}
    "https://sfs.vcu.edu/money-management/",      # :contentReference[oaicite:8]{index=8}
]

SCHEV_SEEDS = [
    "https://www.schev.edu/financial-aid",        # :contentReference[oaicite:9]{index=9}
    "https://research.schev.edu/browse-reports",  # :contentReference[oaicite:10]{index=10}
]

FSA_SITEMAP = "https://studentaid.gov/sitemap.xml"       # :contentReference[oaicite:11]{index=11}
CFPB_SITEMAP = "https://www.consumerfinance.gov/sitemap.xml"  # :contentReference[oaicite:12]{index=12}

# Focused allowlists. You can loosen these later if you want broader coverage.
FSA_ALLOWLIST = [
    r"^https://studentaid\.gov/apply-for-aid/",
    r"^https://studentaid\.gov/understand-aid/",
    r"^https://studentaid\.gov/help-center/answers/",
    r"^https://studentaid\.gov/help-center/topic/",
    r"^https://studentaid\.gov/resources/",
    r"^https://studentaid\.gov/forms-library/",
]
CFPB_ALLOWLIST = [
    r"^https://www\.consumerfinance\.gov/paying-for-college/",
    r"^https://www\.consumerfinance\.gov/ask-cfpb/",  # but robots blocks search endpoints, we’ll respect that
]

# Default per-domain delays (we also parse Crawl-delay if present in robots.txt)
DEFAULT_DOMAIN_DELAY = {
    "studentaid.gov": 7.0,  # robots.txt Crawl-delay: 7 :contentReference[oaicite:13]{index=13}
    "sfs.vcu.edu": 1.0,
    "www.schev.edu": 1.0,
    "research.schev.edu": 1.0,
    "www.consumerfinance.gov": 1.0,
}

HEADERS = {
    "User-Agent": "SFMC-RAG-Collector/1.0 (public research; respect robots.txt)"
}
TIMEOUT = 30
FETCH_RETRIES = 3
SITEMAP_TIMEOUT = 30
SITEMAP_RETRIES = 3
SITEMAP_RETRY_SLEEP = 2
SITEMAP_DEBUG = os.environ.get("SITEMAP_DEBUG") == "1"


# -----------------------------
# Helpers
# -----------------------------

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def sha1(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()

def normalize_url(url: str) -> str:
    url, _frag = urldefrag(url)
    return url.strip()

def safe_filename(url: str, ext: str) -> str:
    return f"{sha1(url)}{ext}"

def ensure_dir(p: str) -> None:
    os.makedirs(p, exist_ok=True)

def write_bytes(path: str, b: bytes) -> None:
    ensure_dir(os.path.dirname(path))
    with open(path, "wb") as f:
        f.write(b)

def write_text(path: str, t: str) -> None:
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as f:
        f.write(t)

def append_jsonl(path: str, obj: dict) -> None:
    ensure_dir(os.path.dirname(path))
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")

def guess_ext(url: str, content_type: str) -> str:
    u = url.lower()
    ct = (content_type or "").lower()
    if "application/pdf" in ct or u.endswith(".pdf"):
        return ".pdf"
    if "text/csv" in ct or u.endswith(".csv"):
        return ".csv"
    if "text/html" in ct or "application/xhtml" in ct or u.endswith("/") or u.endswith(".html") or u.endswith(".htm"):
        return ".html"
    # Fallback
    if ".pdf" in u:
        return ".pdf"
    if ".csv" in u:
        return ".csv"
    return ".bin"

def extract_main_text_from_html(html: str, url: str) -> str:
    # trafilatura usually does a good job stripping nav/footer.
    text = trafilatura.extract(
        html,
        url=url,
        include_tables=True,
        include_comments=False,
        include_images=False,
    )
    if text and text.strip():
        return text

    # Fallback: basic BeautifulSoup visible text
    soup = BeautifulSoup(html, "html.parser")
    # Remove scripts/styles
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text("\n", strip=True)

def extract_text_from_pdf(pdf_path: str) -> str:
    reader = PdfReader(pdf_path)
    parts = []
    for i, page in enumerate(reader.pages):
        txt = page.extract_text() or ""
        if txt.strip():
            parts.append(f"[Page {i+1}]\n{txt.strip()}")
    return "\n\n".join(parts).strip()

def summarize_csv(csv_path: str, max_rows: int = 25) -> str:
    # Turn CSV into a short “doc” describing columns and showing a preview.
    try:
        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            reader = csvlib.reader(f)
            rows = []
            for i, row in enumerate(reader):
                rows.append(row)
                if i >= max_rows:
                    break
        if not rows:
            return ""

        header = rows[0]
        preview = rows[1:]
        lines = []
        lines.append("CSV file")
        lines.append(f"Columns ({len(header)}): " + ", ".join([c.strip() for c in header if c is not None]))
        lines.append("")
        lines.append("Preview rows:")
        for r in preview[:10]:
            lines.append(" - " + " | ".join([str(x) for x in r[:min(len(r), 12)]]))
        return "\n".join(lines).strip()
    except Exception:
        return ""

def chunk_text(text: str, max_chars: int = 3500, overlap_chars: int = 300) -> List[str]:
    # Simple char-based chunker that behaves nicely for embedding
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []

    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        # Try to break at a paragraph boundary
        cut = text.rfind("\n\n", start, end)
        if cut == -1 or cut < start + int(max_chars * 0.6):
            cut = end
        chunk = text[start:cut].strip()
        if chunk:
            chunks.append(chunk)
        if cut >= n:
            break
        start = max(cut - overlap_chars, cut)  # overlap
        if start == cut:
            # If overlap would not move, advance
            start = cut
    return chunks


# -----------------------------
# Robots + rate limiting
# -----------------------------

@dataclass
class RobotsInfo:
    crawl_delay: float
    disallow: List[str]
    sitemap_urls: List[str]

class RobotsManager:
    def __init__(self, session: requests.Session):
        self.session = session
        self.cache: Dict[str, RobotsInfo] = {}

    def get(self, domain: str) -> RobotsInfo:
        if domain in self.cache:
            return self.cache[domain]

        robots_url = f"https://{domain}/robots.txt"
        crawl_delay = DEFAULT_DOMAIN_DELAY.get(domain, 1.0)
        disallow: List[str] = []
        sitemaps: List[str] = []

        try:
            r = self.session.get(robots_url, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 200:
                lines = r.text.splitlines()
                ua_star = False
                ua_match = False
                for line in lines:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    # Very small parser; enough for Crawl-delay, Disallow, Sitemap under User-agent: *
                    m = re.match(r"(?i)^User-agent:\s*(.+)$", line)
                    if m:
                        ua = m.group(1).strip()
                        ua_star = (ua == "*")
                        ua_match = ua_star
                        continue
                    if not ua_match:
                        # ignore directives for other user agents
                        continue
                    m = re.match(r"(?i)^Crawl-delay:\s*([0-9.]+)$", line)
                    if m:
                        try:
                            crawl_delay = float(m.group(1))
                        except Exception:
                            pass
                        continue
                    m = re.match(r"(?i)^Disallow:\s*(.*)$", line)
                    if m:
                        path = m.group(1).strip()
                        if path:
                            disallow.append(path)
                        continue
                    m = re.match(r"(?i)^Sitemap:\s*(.+)$", line)
                    if m:
                        sitemaps.append(m.group(1).strip())
        except Exception:
            pass

        info = RobotsInfo(crawl_delay=crawl_delay, disallow=disallow, sitemap_urls=sitemaps)
        self.cache[domain] = info
        return info

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        domain = p.netloc
        info = self.get(domain)
        path = p.path or "/"
        # naive disallow check: if path startswith disallow path.
        for d in info.disallow:
            if d == "/":
                return False
            if d and path.startswith(d):
                return False
        return True

class RateLimiter:
    def __init__(self):
        self.last: Dict[str, float] = {}

    def wait(self, domain: str, delay: float):
        now = time.time()
        last = self.last.get(domain, 0.0)
        wait_for = (last + delay) - now
        if wait_for > 0:
            time.sleep(wait_for)
        self.last[domain] = time.time()


# -----------------------------
# Core downloader
# -----------------------------

class Downloader:
    def __init__(self, out_dir: str):
        self.out_dir = out_dir
        self.session = requests.Session()
        self.robots = RobotsManager(self.session)
        self.limiter = RateLimiter()

        self.raw_dir = os.path.join(out_dir, "raw")
        self.docs_path = os.path.join(out_dir, "processed", "docs.jsonl")
        self.chunks_path = os.path.join(out_dir, "chunks", "chunks.jsonl")

        ensure_dir(self.raw_dir)
        ensure_dir(os.path.dirname(self.docs_path))
        ensure_dir(os.path.dirname(self.chunks_path))

        # Dedup within a run and across existing corpus
        self.seen: Set[str] = set()
        if os.path.exists(self.docs_path):
            try:
                with open(self.docs_path, "r", encoding="utf-8") as f:
                    for line in f:
                        try:
                            obj = json.loads(line)
                        except Exception:
                            continue
                        url = obj.get("url")
                        if url:
                            self.seen.add(normalize_url(url))
            except Exception:
                # If existing docs can't be read, fall back to in-run dedup
                pass

    def fetch(self, url: str) -> Optional[requests.Response]:
        url = normalize_url(url)
        if url in self.seen:
            return None

        p = urlparse(url)
        domain = p.netloc

        if not self.robots.allowed(url):
            return None

        robots_info = self.robots.get(domain)
        self.limiter.wait(domain, robots_info.crawl_delay)

        for attempt in range(FETCH_RETRIES):
            try:
                if domain == "studentaid.gov":
                    headers = dict(HEADERS)
                    headers["Connection"] = "close"
                    headers["Accept-Encoding"] = "identity"
                    r = requests.get(url, headers=headers, timeout=(10, TIMEOUT), allow_redirects=True)
                else:
                    r = self.session.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
                if r.status_code >= 400:
                    return None
                self.seen.add(url)
                return r
            except Exception:
                if attempt < FETCH_RETRIES - 1:
                    time.sleep(1.0 * (attempt + 1))
        return None

    def save_and_index(self, source: str, url: str, resp: requests.Response, tags: Optional[List[str]] = None) -> None:
        url = normalize_url(url)
        content_type = resp.headers.get("Content-Type", "")
        ext = guess_ext(url, content_type)

        raw_subdir = os.path.join(self.raw_dir, source)
        ensure_dir(raw_subdir)

        raw_path = os.path.join(raw_subdir, safe_filename(url, ext))
        rel_raw_path = os.path.relpath(raw_path, self.out_dir)

        if ext in [".html", ".bin"]:
            # store raw html as bytes, but write_text for readability
            try:
                write_text(raw_path, resp.text)
            except Exception:
                write_bytes(raw_path, resp.content)
        else:
            write_bytes(raw_path, resp.content)

        text = ""
        if ext == ".html" or "text/html" in content_type.lower():
            html = resp.text
            text = extract_main_text_from_html(html, url)
        elif ext == ".pdf":
            try:
                text = extract_text_from_pdf(raw_path)
            except Exception:
                text = ""
        elif ext == ".csv":
            # Keep raw CSV and create a short text summary for RAG
            try:
                # Ensure it’s readable as text, some CSVs might not be utf-8
                _ = resp.content.decode("utf-8", errors="ignore")
            except Exception:
                pass
            text = summarize_csv(raw_path)
        else:
            # unknown binary
            text = ""

        if not text.strip():
            # still keep raw, but don't emit docs/chunks
            return

        doc = {
            "id": sha1(url),
            "source": source,
            "url": url,
            "content_type": content_type or "",
            "retrieved_at": utc_now_iso(),
            "raw_path": rel_raw_path,
            "tags": tags or [],
            "text": text.strip(),
        }
        append_jsonl(self.docs_path, doc)

        # Chunk for embedding
        chunks = chunk_text(text)
        for i, ch in enumerate(chunks):
            chunk_obj = {
                "doc_id": doc["id"],
                "chunk_id": f"{doc['id']}_{i:04d}",
                "source": source,
                "url": url,
                "retrieved_at": doc["retrieved_at"],
                "tags": doc["tags"],
                "text": ch,
            }
            append_jsonl(self.chunks_path, chunk_obj)

    def extract_links(self, base_url: str, html: str) -> List[str]:
        links: List[str] = []
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.select("a[href]"):
            href = a.get("href")
            if not href:
                continue
            u = urljoin(base_url, href)
            u = normalize_url(u)
            links.append(u)
        return links


# -----------------------------
# Sitemap parsing
# -----------------------------

def urls_from_sitemap(
    session: requests.Session,
    sitemap_url: str,
    max_urls: int = 200000,
    _seen: Optional[Set[str]] = None,
) -> List[str]:
    try:
        if _seen is None:
            _seen = set()
        if sitemap_url in _seen:
            return []
        _seen.add(sitemap_url)

        r = None
        last_err = None
        for attempt in range(SITEMAP_RETRIES):
            try:
                # Use a fresh request for sitemaps; some domains are finicky with pooled sessions.
                r = requests.get(sitemap_url, headers=HEADERS, timeout=SITEMAP_TIMEOUT)
                if r.status_code == 200:
                    break
            except Exception as e:
                last_err = e
                r = None
            if attempt < SITEMAP_RETRIES - 1:
                time.sleep(SITEMAP_RETRY_SLEEP * (attempt + 1))
        if not r or r.status_code != 200:
            if SITEMAP_DEBUG and last_err:
                print(f"[sitemap] fetch failed for {sitemap_url}: {last_err}")
            return []

        content = r.content
        ctype = (r.headers.get("Content-Type") or "").lower()
        cenc = (r.headers.get("Content-Encoding") or "").lower()
        if sitemap_url.endswith(".gz") or "gzip" in ctype or "gzip" in cenc:
            try:
                content = gzip.decompress(content)
            except Exception:
                pass
        text = content.decode("utf-8", errors="replace")
        soup = BeautifulSoup(text, "xml")
        if SITEMAP_DEBUG:
            print(f"[sitemap] {sitemap_url} status={r.status_code} bytes={len(text)}")

        # If this is a sitemap index, recurse into child sitemaps
        if soup.find("sitemapindex") is not None:
            locs = [loc.get_text(strip=True) for loc in soup.find_all("loc")]
            urls: List[str] = []
            for loc in locs:
                urls.extend(urls_from_sitemap(session, loc, max_urls=max_urls, _seen=_seen))
                if len(urls) >= max_urls:
                    break
            return urls[:max_urls]

        # Regular URL set sitemap
        locs = [loc.get_text(strip=True) for loc in soup.find_all("loc")]
        if SITEMAP_DEBUG and not locs:
            print(f"[sitemap] no <loc> found for {sitemap_url} head={text[:200]!r}")
        return locs[:max_urls]
    except Exception as e:
        if SITEMAP_DEBUG:
            print(f"[sitemap] error for {sitemap_url}: {e}")
        return []

def match_any(url: str, patterns: List[str]) -> bool:
    for pat in patterns:
        if re.search(pat, url):
            return True
    return False


# -----------------------------
# Source collectors
# -----------------------------

def crawl_domain(
    dl: Downloader,
    source: str,
    seeds: List[str],
    allowed_domains: Set[str],
    max_pages: int,
    tags: Optional[List[str]] = None,
    skip_query_urls: bool = True,
    allowlist_patterns: Optional[List[str]] = None,
) -> None:
    queue: List[Tuple[str, int]] = [(normalize_url(s), 0) for s in seeds]
    seen_local: Set[str] = set()

    while queue and len(seen_local) < max_pages:
        url, depth = queue.pop(0)
        if url in seen_local:
            continue
        seen_local.add(url)

        p = urlparse(url)
        if p.netloc not in allowed_domains:
            continue
        if allowlist_patterns and not match_any(url, allowlist_patterns):
            continue
        if skip_query_urls and p.query:
            continue

        resp = dl.fetch(url)
        if not resp:
            continue

        dl.save_and_index(source, url, resp, tags=tags)

        ctype = (resp.headers.get("Content-Type", "") or "").lower()
        if "text/html" not in ctype:
            continue

        # Expand crawl frontier
        try:
            links = dl.extract_links(url, resp.text)
        except Exception:
            links = []

        for nxt in links:
            np = urlparse(nxt)
            if np.netloc in allowed_domains:
                # Keep PDFs/CSVs even if they live under /media/
                queue.append((nxt, depth + 1))


def collect_fsa_from_sitemap(dl: Downloader, max_urls: int, tags: Optional[List[str]] = None) -> None:
    # Pull broadly, then filter to relevant sections before applying max_urls
    urls = urls_from_sitemap(dl.session, FSA_SITEMAP, max_urls=200000)
    urls = [u for u in urls if match_any(u, FSA_ALLOWLIST)]
    urls = urls[:max_urls]
    if not urls:
        # Fallback crawl if sitemap fetch fails
        seeds = [
            "https://studentaid.gov/apply-for-aid/",
            "https://studentaid.gov/apply-for-aid/fafsa",
            "https://studentaid.gov/understand-aid/",
            "https://studentaid.gov/help-center/answers/",
            "https://studentaid.gov/help-center/topic/",
            "https://studentaid.gov/resources/",
            "https://studentaid.gov/forms-library/",
        ]
        crawl_domain(
            dl,
            source="FSA",
            seeds=seeds,
            allowed_domains={"studentaid.gov"},
            max_pages=max_urls,
            tags=tags,
            allowlist_patterns=FSA_ALLOWLIST,
        )
        return
    # Also rely on robots filter in dl.fetch() to avoid blocked paths.
    for u in urls[:max_urls]:
        resp = dl.fetch(u)
        if resp:
            dl.save_and_index("FSA", u, resp, tags=tags)


def collect_cfpb_from_sitemap(dl: Downloader, max_urls: int, tags: Optional[List[str]] = None) -> None:
    # Pull broadly, then filter to relevant sections before applying max_urls
    urls = urls_from_sitemap(dl.session, CFPB_SITEMAP, max_urls=200000)
    urls = [u for u in urls if match_any(u, CFPB_ALLOWLIST)]
    urls = urls[:max_urls]
    if not urls:
        seeds = [
            "https://www.consumerfinance.gov/paying-for-college/",
        ]
        crawl_domain(
            dl,
            source="CFPB",
            seeds=seeds,
            allowed_domains={"www.consumerfinance.gov"},
            max_pages=max_urls,
            tags=tags,
            allowlist_patterns=CFPB_ALLOWLIST,
        )
        return
    for u in urls[:max_urls]:
        resp = dl.fetch(u)
        if resp:
            dl.save_and_index("CFPB", u, resp, tags=tags)


def extract_csv_links_from_html(base_url: str, html: str) -> List[str]:
    # Generic "CSV download" heuristic for SCHEV research pages.
    soup = BeautifulSoup(html, "html.parser")
    out = set()

    for a in soup.select("a[href]"):
        href = a.get("href") or ""
        text = (a.get_text(" ", strip=True) or "").lower()
        u = normalize_url(urljoin(base_url, href))
        if u.lower().endswith(".csv"):
            out.add(u)
        # also: anchor text suggests download csv
        if "csv" in text and ("download" in text or "export" in text or "data" in text):
            out.add(u)
        # some sites use query params for CSV export
        if "csv" in href.lower() and ("download" in href.lower() or "export" in href.lower()):
            out.add(u)

    return list(out)


def crawl_schev_with_csv_hunt(dl: Downloader, max_pages: int) -> None:
    allowed = {"www.schev.edu", "research.schev.edu"}
    queue: List[str] = [normalize_url(s) for s in SCHEV_SEEDS]
    seen: Set[str] = set()

    while queue and len(seen) < max_pages:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)

        p = urlparse(url)
        if p.netloc not in allowed:
            continue

        # For SCHEV research, some useful endpoints use query params, so we do NOT blanket-skip.
        resp = dl.fetch(url)
        if not resp:
            continue

        # Index the page/file
        src = "SCHEV_RESEARCH" if p.netloc == "research.schev.edu" else "SCHEV"
        dl.save_and_index(src, url, resp, tags=["virginia"])

        ctype = (resp.headers.get("Content-Type", "") or "").lower()
        if "text/html" not in ctype:
            continue

        html = resp.text

        # Hunt CSV links and download them
        for csv_url in extract_csv_links_from_html(url, html):
            csv_resp = dl.fetch(csv_url)
            if csv_resp:
                dl.save_and_index("SCHEV_DATA", csv_url, csv_resp, tags=["virginia", "csv"])

        # Continue crawling
        for nxt in dl.extract_links(url, html):
            np = urlparse(nxt)
            if np.netloc in allowed:
                # avoid obvious infinite loops
                if len(nxt) > 350:
                    continue
                queue.append(nxt)


# -----------------------------
# Main
# -----------------------------

def main():
    parser = argparse.ArgumentParser(description="Download and process public aid + financial wellness content for RAG.")
    parser.add_argument("--out", default="data", help="Output directory root (default: data)")
    parser.add_argument("--max-vcu", type=int, default=600, help="Max VCU pages/files to crawl")
    parser.add_argument("--max-schev", type=int, default=600, help="Max SCHEV pages/files to crawl")
    parser.add_argument("--max-fsa", type=int, default=1500, help="Max FSA sitemap URLs to ingest (after filtering)")
    parser.add_argument("--max-cfpb", type=int, default=1500, help="Max CFPB sitemap URLs to ingest (after filtering)")
    args = parser.parse_args()

    dl = Downloader(args.out)

    print("1) Crawling VCU SFS (HTML + PDFs)...")
    crawl_domain(
        dl=dl,
        source="VCU_SFS",
        seeds=VCU_SEEDS,
        allowed_domains={"sfs.vcu.edu"},
        max_pages=args.max_vcu,
        tags=["vcu", "sfmc"],
        skip_query_urls=True,
    )

    print("2) Crawling SCHEV (info + research) and hunting CSV downloads...")
    crawl_schev_with_csv_hunt(dl, max_pages=args.max_schev)

    print("3) Ingesting Federal Student Aid via sitemap (filtered) with robots compliance...")
    collect_fsa_from_sitemap(dl, max_urls=args.max_fsa, tags=["federal", "fafsa"])

    print("4) Ingesting CFPB Paying for College via sitemap (filtered) with robots compliance...")
    collect_cfpb_from_sitemap(dl, max_urls=args.max_cfpb, tags=["financial-wellness", "budgeting"])

    print("\nDone.")
    print(f"- Docs JSONL:   {dl.docs_path}")
    print(f"- Chunks JSONL: {dl.chunks_path}")
    print(f"- Raw files:    {dl.raw_dir}")


if __name__ == "__main__":
    main()
