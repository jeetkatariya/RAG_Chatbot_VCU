#!/usr/bin/env python3
import json
import os
from typing import List

import numpy as np
import requests

try:
    import faiss  # type: ignore
except Exception as e:  # pragma: no cover
    raise SystemExit(
        "faiss is required. Install with `pip install faiss-cpu` (or conda install -c conda-forge faiss-cpu)."
    ) from e

try:
    import gradio as gr  # type: ignore
except Exception as e:  # pragma: no cover
    raise SystemExit("gradio is required. Install with `pip install gradio`.") from e

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
if "localhost" in OLLAMA_HOST:
    OLLAMA_HOST = OLLAMA_HOST.replace("localhost", "127.0.0.1")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "qwen3:8b")
CHAT_TIMEOUT = int(os.getenv("OLLAMA_CHAT_TIMEOUT", "300"))

INDEX_DIR = os.getenv("RAG_INDEX_DIR", "data/index")
INDEX_PATH = os.path.join(INDEX_DIR, "faiss.index")
META_PATH = os.path.join(INDEX_DIR, "meta.jsonl")
INFO_PATH = os.path.join(INDEX_DIR, "index.json")

SYSTEM_PROMPT = """You are the Student Financial Management Center (SFMC) assistant for Virginia Commonwealth University students.
Use ONLY the provided context to answer questions about financial aid, FAFSA, scholarships, billing, and money management.
If the context is insufficient or missing, say so explicitly and suggest contacting VCU Student Financial Services.
Be cautious with deadlines and dollar amounts; advise the student to verify on official pages.
Do not provide legal or financial advice. Provide clear, concise guidance and next steps.
Reason internally, but do not reveal chain-of-thought or hidden reasoning.
Cite sources using bracketed numbers like [1], [2] that match the context.
"""

_INDEX = None
_METAS = None
_INFO = None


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


def _extract_embedding(data: dict) -> List[float] | None:
    if not data:
        return None
    if "embedding" in data:
        return data.get("embedding")
    if "data" in data and data.get("data"):
        return data["data"][0].get("embedding")
    if "embeddings" in data and data.get("embeddings"):
        return data["embeddings"][0]
    return None


def ollama_embed(text: str, model: str, host: str, timeout: int = 60) -> List[float]:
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


def ollama_chat(system_prompt: str, user_prompt: str, model: str, host: str, timeout: int = CHAT_TIMEOUT) -> str:
    api_base, v1_base = _normalize_host(host)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "temperature": 0.2,
    }

    last_err = None
    saw_404 = False
    for url in (f"{api_base}/api/chat", f"{v1_base}/chat/completions"):
        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 404:
                saw_404 = True
                continue
            r.raise_for_status()
            data = r.json()
            if "message" in data:
                message = data.get("message") or {}
                return (message.get("content") or "").strip()
            if "choices" in data and data.get("choices"):
                msg = data["choices"][0].get("message") or {}
                return (msg.get("content") or "").strip()
        except requests.exceptions.RequestException as e:
            last_err = e

    if last_err:
        raise RuntimeError(f"Cannot reach Ollama at {host}. Is it running?") from last_err
    if saw_404:
        raise RuntimeError(
            "Ollama chat endpoint not found. Update Ollama or set OLLAMA_HOST "
            "to a compatible base (e.g., http://localhost:11434)."
        )
    raise RuntimeError("No chat response returned from Ollama.")


def load_index():
    global _INDEX, _METAS, _INFO
    if _INDEX is not None and _METAS is not None:
        return _INDEX, _METAS, _INFO or {}

    if not os.path.exists(INDEX_PATH):
        raise FileNotFoundError(f"Index not found: {INDEX_PATH}")
    if not os.path.exists(META_PATH):
        raise FileNotFoundError(f"Metadata not found: {META_PATH}")

    index = faiss.read_index(INDEX_PATH)
    metas = []
    with open(META_PATH, "r", encoding="utf-8") as f:
        for line in f:
            metas.append(json.loads(line))

    info = {}
    if os.path.exists(INFO_PATH):
        with open(INFO_PATH, "r", encoding="utf-8") as f:
            info = json.load(f)

    _INDEX, _METAS, _INFO = index, metas, info
    return index, metas, info


def retrieve(query: str, index, metas, top_k: int, min_score: float):
    q_emb = ollama_embed(query, EMBED_MODEL, OLLAMA_HOST)
    q = np.array([q_emb], dtype="float32")
    faiss.normalize_L2(q)

    scores, ids = index.search(q, top_k)
    hits = []
    for score, idx in zip(scores[0], ids[0]):
        if idx < 0:
            continue
        if score < min_score:
            continue
        hit = dict(metas[idx])
        hit["score"] = float(score)
        hits.append(hit)
    return hits


def format_context(hits):
    parts = []
    for i, h in enumerate(hits, 1):
        parts.append(
            f"[{i}] Source: {h.get('source')}\nURL: {h.get('url')}\nContent: {h.get('text')}"
        )
    return "\n\n".join(parts)


def format_sources(hits):
    lines = []
    for i, h in enumerate(hits, 1):
        lines.append(f"[{i}] {h.get('url')} ({h.get('source')})")
    return "\n".join(lines)


def answer_question(question: str, top_k: int, min_score: float, include_context: bool):
    index, metas, _info = load_index()
    try:
        hits = retrieve(question, index, metas, top_k=top_k, min_score=min_score)
    except Exception:
        return (
            "The embedding model is not responding. Please confirm Ollama is running "
            "and try again."
        )

    if not hits:
        return (
            "I couldn't find that in the current sources. "
            "Please clarify your question or contact VCU Student Financial Services for official guidance."
        )

    context = format_context(hits)
    user_prompt = f"Context:\n{context}\n\nQuestion: {question}".strip()
    try:
        answer = ollama_chat(SYSTEM_PROMPT, user_prompt, CHAT_MODEL, OLLAMA_HOST)
    except Exception as e:
        return (
            "The model timed out or is not responding. Please try again in a moment. "
            "If this keeps happening, confirm Ollama is running and consider a smaller model."
        )

    sources = format_sources(hits)
    if include_context:
        return f"{answer}\n\nSources:\n{sources}\n\nContext:\n{context}"
    return f"{answer}\n\nSources:\n{sources}"


def main():
    with gr.Blocks(title="VCU SFMC RAG") as demo:
        gr.Markdown("# VCU SFMC Assistant")
        gr.Markdown(
            "Ask questions about financial aid, FAFSA, scholarships, billing, and money management. "
            "Responses are grounded in the indexed VCU/SCHEV/CFPB sources."
        )

        with gr.Row():
            top_k = gr.Slider(1, 10, value=5, step=1, label="Top K")
            min_score = gr.Slider(0, 1, value=0.2, step=0.01, label="Min Similarity")
            include_context = gr.Checkbox(False, label="Show retrieved context")

        chat = gr.Chatbot(height=420)
        msg = gr.Textbox(placeholder="Ask a question…", label="Question")
        send = gr.Button("Send")

        def respond(message, history, top_k_val, min_score_val, show_context):
            answer = answer_question(message, top_k_val, min_score_val, show_context)
            history = history or []
            history = history + [
                {"role": "user", "content": message},
                {"role": "assistant", "content": answer},
            ]
            return history, ""

        send.click(respond, [msg, chat, top_k, min_score, include_context], [chat, msg])
        msg.submit(respond, [msg, chat, top_k, min_score, include_context], [chat, msg])

    demo.launch()


if __name__ == "__main__":
    main()
