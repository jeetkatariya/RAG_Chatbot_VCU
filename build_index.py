#!/usr/bin/env python3
import argparse
import json
import os
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import requests

try:
    import faiss  # type: ignore
except Exception as e:  # pragma: no cover
    raise SystemExit(
        "faiss is required. Install with `pip install faiss-cpu` (or conda install -c conda-forge faiss-cpu)."
    ) from e

try:
    from tqdm import tqdm  # type: ignore
except Exception:  # pragma: no cover
    def tqdm(x, **kwargs):
        return x


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _normalize_host(host: str) -> tuple[str, str]:
    base = host.rstrip("/")
    if base.endswith("/v1"):
        v1_base = base
        api_base = base[: -len("/v1")]
        api_base = api_base.rstrip("/")
    else:
        api_base = base
        v1_base = f"{base}/v1"
    return api_base, v1_base


def _extract_embedding(data: dict) -> list | None:
    if not data:
        return None
    if "embedding" in data:
        return data.get("embedding")
    if "data" in data and data.get("data"):
        return data["data"][0].get("embedding")
    if "embeddings" in data and data.get("embeddings"):
        return data["embeddings"][0]
    return None


def ollama_embed(text: str, model: str, host: str, timeout: int) -> list:
    api_base, v1_base = _normalize_host(host)
    endpoints = [
        (f"{api_base}/api/embeddings", {"model": model, "prompt": text}),
        (f"{api_base}/api/embed", {"model": model, "input": text}),
        (f"{v1_base}/embeddings", {"model": model, "input": text}),
    ]

    last_err = None
    saw_404 = False
    for url, payload in endpoints:
        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 404:
                saw_404 = True
                continue
            r.raise_for_status()
            emb = _extract_embedding(r.json())
            if emb:
                return emb
        except requests.exceptions.RequestException as e:
            last_err = e

    if last_err:
        raise RuntimeError(f"Cannot reach Ollama at {host}. Is it running?") from last_err
    if saw_404:
        raise RuntimeError(
            "Ollama embeddings endpoint not found. Update Ollama or set OLLAMA_HOST "
            "to a compatible base (e.g., http://localhost:11434)."
        )
    raise RuntimeError("No embedding returned from Ollama.")


def build_index(
    chunks_path: str,
    out_dir: str,
    embed_model: str,
    host: str,
    batch_timeout: int,
    max_chunks: int | None,
    min_chars: int,
) -> None:
    os.makedirs(out_dir, exist_ok=True)

    metas = []
    vectors = []
    source_counts = Counter()

    with open(chunks_path, "r", encoding="utf-8") as f:
        lines = list(f)

    if max_chunks is not None:
        lines = lines[:max_chunks]

    for line in tqdm(lines, total=len(lines)):
        obj = json.loads(line)
        text = (obj.get("text") or "").strip()
        if len(text) < min_chars:
            continue

        emb = ollama_embed(text, embed_model, host, batch_timeout)
        vectors.append(emb)

        meta = {
            "chunk_id": obj.get("chunk_id"),
            "doc_id": obj.get("doc_id"),
            "source": obj.get("source"),
            "url": obj.get("url"),
            "retrieved_at": obj.get("retrieved_at"),
            "tags": obj.get("tags", []),
            "text": text,
        }
        metas.append(meta)
        source_counts[meta["source"]] += 1

    if not vectors:
        raise SystemExit("No vectors were built. Check your chunks file and filters.")

    arr = np.array(vectors, dtype="float32")
    faiss.normalize_L2(arr)

    dim = arr.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(arr)

    faiss.write_index(index, os.path.join(out_dir, "faiss.index"))

    meta_path = os.path.join(out_dir, "meta.jsonl")
    with open(meta_path, "w", encoding="utf-8") as f:
        for m in metas:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")

    info = {
        "embedding_model": embed_model,
        "dim": dim,
        "chunks": len(metas),
        "sources": dict(source_counts),
        "created_at": utc_now_iso(),
    }
    info_path = os.path.join(out_dir, "index.json")
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)

    print(f"Index written to: {out_dir}")
    print(f"Vectors: {len(metas)} | Dim: {dim}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a FAISS index from chunks.jsonl using Ollama embeddings.")
    parser.add_argument("--chunks", default="data/chunks/chunks.jsonl")
    parser.add_argument("--out", default="data/index")
    parser.add_argument("--embed-model", default=os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text"))
    parser.add_argument("--host", default=os.getenv("OLLAMA_HOST", "http://localhost:11434"))
    parser.add_argument("--timeout", type=int, default=60, help="Ollama request timeout (seconds)")
    parser.add_argument("--max-chunks", type=int, default=None, help="Optional limit for quick tests")
    parser.add_argument("--min-chars", type=int, default=200, help="Skip very short chunks")
    args = parser.parse_args()

    build_index(
        chunks_path=args.chunks,
        out_dir=args.out,
        embed_model=args.embed_model,
        host=args.host,
        batch_timeout=args.timeout,
        max_chunks=args.max_chunks,
        min_chars=args.min_chars,
    )


if __name__ == "__main__":
    main()
