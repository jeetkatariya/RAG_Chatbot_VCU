# VCU SFMC RAG Project Documentation

**Technical Documentation for VCU Student Financial Management Center Staff**

---

**Project Owner:** Jeet K.  
**Version:** 2.0  
**Last Updated:** 2026-01-28

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Introduction & Background](#2-introduction--background)
3. [System Architecture](#3-system-architecture)
4. [Project Approach & Methodology](#4-project-approach--methodology)
5. [Data Sources & Coverage](#5-data-sources--coverage)
6. [Detailed Pipeline Documentation](#6-detailed-pipeline-documentation)
7. [Backend Architecture Deep Dive](#7-backend-architecture-deep-dive)
8. [Installation Guide](#8-installation-guide)
9. [User Guide](#9-user-guide)
10. [Maintenance & Operations](#10-maintenance--operations)
11. [Working Examples](#11-working-examples)
12. [Appendices](#12-appendices)

---

## 1. Executive Summary

This project delivers an end-to-end **Retrieval-Augmented Generation (RAG) chatbot** designed specifically for the VCU Student Financial Management Center. The system provides instant, accurate answers to student financial questions by combining:

- A curated knowledge base built from official VCU and government sources
- Semantic search using FAISS vector indexing
- Local AI models via Ollama for privacy and cost-effectiveness
- A user-friendly web interface via Gradio

### Key Capabilities

| Feature | Description |
|---------|-------------|
| **Financial Aid Guidance** | FAFSA, scholarships, grants, SAP policies |
| **Billing Support** | Payment plans, fees, refunds |
| **Money Management** | Budgeting, financial wellness resources |
| **Source Citations** | Every answer includes traceable source links |
| **Fully Local** | No cloud dependencies, no data leaves the machine |

### What This Chatbot Does NOT Do

- ❌ Provide legal or professional financial advice
- ❌ Access student records or private data
- ❌ Make eligibility decisions or process appeals
- ❌ Replace human counselors for complex cases

---

## 2. Introduction & Background

### 2.1 Problem Statement

VCU Student Financial Services staff frequently answer repetitive questions from students about:
- FAFSA deadlines and procedures
- Scholarship eligibility and applications
- Payment plans and billing inquiries
- Financial wellness and budgeting

These questions often have well-documented answers spread across multiple websites and PDFs. Staff time could be better spent on complex cases requiring human judgment.

### 2.2 Solution: RAG Chatbot

A **Retrieval-Augmented Generation (RAG)** system combines the best of two approaches:

```mermaid
flowchart LR
    subgraph Traditional["Traditional Search"]
        A[Query] --> B[Keyword Match]
        B --> C[Return Documents]
    end
    
    subgraph LLM["Pure LLM"]
        D[Query] --> E[Model Memory]
        E --> F[Generate Response]
    end
    
    subgraph RAG["RAG Approach ✓"]
        G[Query] --> H[Semantic Search]
        H --> I[Retrieve Context]
        I --> J[LLM + Context]
        J --> K[Grounded Response]
    end
```

**Why RAG over alternatives?**

| Approach | Pros | Cons | Verdict |
|----------|------|------|---------|
| **Keyword Search** | Fast, simple | No understanding, poor matches | ❌ |
| **Pure LLM** | Natural responses | Hallucinations, outdated info | ❌ |
| **Fine-tuned LLM** | Domain-specific | Expensive, hard to update | ❌ |
| **RAG** | Grounded, updatable, traceable | More complex setup | ✅ |

### 2.3 What is RAG?

**Retrieval-Augmented Generation** is a technique that:

1. **Retrieves** relevant documents/chunks based on semantic similarity to the user's question
2. **Augments** the LLM prompt with this retrieved context
3. **Generates** a response grounded in the provided sources

This ensures answers are:
- **Accurate**: Based on real source documents
- **Traceable**: Every answer can cite its sources
- **Up-to-date**: Refresh the index to include new content

---

## 3. System Architecture

### 3.1 High-Level Overview

```mermaid
flowchart TB
    subgraph Sources["📚 Data Sources"]
        S1[VCU SFS Website]
        S2[SCHEV Research]
        S3[CFPB Resources]
        S4[Federal Student Aid]
    end
    
    subgraph Ingestion["🔄 Data Ingestion Pipeline"]
        C[Web Crawler]
        E[Text Extractor]
        CH[Chunker]
    end
    
    subgraph Storage["💾 Storage Layer"]
        JSONL[(Chunks JSONL)]
        FAISS[(FAISS Index)]
        META[(Metadata)]
    end
    
    subgraph Runtime["⚡ Query Runtime"]
        UI[Gradio UI]
        EMB[Embedding Service]
        RET[Retriever]
        LLM[LLM Service]
    end
    
    Sources --> C
    C --> E
    E --> CH
    CH --> JSONL
    JSONL --> EMB
    EMB --> FAISS
    EMB --> META
    
    UI --> EMB
    EMB --> RET
    RET --> FAISS
    RET --> META
    RET --> LLM
    LLM --> UI
```

### 3.2 Component Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Data Ingestion** | Python + requests + BeautifulSoup | Crawl and download web content |
| **Text Extraction** | trafilatura + pypdf | Extract clean text from HTML/PDF |
| **Embeddings** | Ollama + nomic-embed-text | Convert text to semantic vectors |
| **Vector Index** | FAISS (IndexFlatIP) | Fast similarity search |
| **LLM** | Ollama + qwen3:8b | Generate natural language responses |
| **UI** | Gradio | Web-based chat interface |
| **Runtime** | Python 3.10+ | Application runtime |

### 3.3 Detailed System Architecture Diagram

```mermaid
graph TB
    subgraph "Data Collection Layer"
        WEB1[VCU SFS Website<br/>sfs.vcu.edu]
        WEB2[SCHEV Website<br/>schev.edu]
        WEB3[Federal Student Aid<br/>studentaid.gov]
        WEB4[CFPB<br/>consumerfinance.gov]
    end
    
    subgraph "Ingestion Pipeline - download_sfmc_corpus.py"
        CRAWLER[Web Crawler<br/>requests + BeautifulSoup]
        ROBOTS[Robots.txt Manager<br/>Respects crawl-delay]
        EXTRACTOR[Text Extractor<br/>trafilatura + pypdf]
        CHUNKER[Text Chunker<br/>3500 chars, 300 overlap]
    end
    
    subgraph "Storage Layer"
        RAW[Raw Files<br/>data/raw/]
        DOCS[Processed Docs<br/>data/processed/docs.jsonl]
        CHUNKS[Text Chunks<br/>data/chunks/chunks.jsonl]
    end
    
    subgraph "Indexing Pipeline - build_index.py"
        EMBED_BUILD[Ollama Embeddings<br/>nomic-embed-text]
        FAISS_BUILD[FAISS Index Builder<br/>IndexFlatIP]
    end
    
    subgraph "Vector Index Storage"
        FAISS_IDX[FAISS Index<br/>data/index/faiss.index]
        META_STORE[Metadata Store<br/>data/index/meta.jsonl]
        INFO[Index Info<br/>data/index/index.json]
    end
    
    subgraph "Query Runtime - rag_app.py"
        GRADIO[Gradio Web UI<br/>Port 7860]
        EMBED_QUERY[Query Embedder<br/>Ollama API]
        RETRIEVER[Vector Retriever<br/>FAISS Search]
        LLM[LLM Generator<br/>qwen3:8b via Ollama]
    end
    
    subgraph "Ollama Service"
        OLLAMA_SERVER[Ollama Server<br/>localhost:11434]
        MODEL_EMBED[nomic-embed-text<br/>768 dimensions]
        MODEL_CHAT[qwen3:8b<br/>Chat model]
    end
    
    WEB1 --> CRAWLER
    WEB2 --> CRAWLER
    WEB3 --> CRAWLER
    WEB4 --> CRAWLER
    
    CRAWLER --> ROBOTS
    ROBOTS --> EXTRACTOR
    EXTRACTOR --> CHUNKER
    
    CHUNKER --> RAW
    CHUNKER --> DOCS
    CHUNKER --> CHUNKS
    
    CHUNKS --> EMBED_BUILD
    EMBED_BUILD --> OLLAMA_SERVER
    OLLAMA_SERVER --> MODEL_EMBED
    MODEL_EMBED --> FAISS_BUILD
    
    FAISS_BUILD --> FAISS_IDX
    FAISS_BUILD --> META_STORE
    FAISS_BUILD --> INFO
    
    GRADIO --> EMBED_QUERY
    EMBED_QUERY --> OLLAMA_SERVER
    OLLAMA_SERVER --> MODEL_EMBED
    
    EMBED_QUERY --> RETRIEVER
    RETRIEVER --> FAISS_IDX
    RETRIEVER --> META_STORE
    
    RETRIEVER --> LLM
    LLM --> OLLAMA_SERVER
    OLLAMA_SERVER --> MODEL_CHAT
    MODEL_CHAT --> GRADIO
    
    style WEB1 fill:#e1f5ff
    style WEB2 fill:#e1f5ff
    style WEB3 fill:#e1f5ff
    style WEB4 fill:#e1f5ff
    style OLLAMA_SERVER fill:#fff3cd
    style FAISS_IDX fill:#d4edda
    style GRADIO fill:#f8d7da
```

### 3.4 Data Flow Sequence Diagram

```mermaid
sequenceDiagram
    participant User
    participant UI as Gradio UI
    participant Embed as Embedder
    participant FAISS as FAISS Index
    participant Meta as Metadata Store
    participant LLM as Ollama LLM
    
    User->>UI: "How do I apply for FAFSA?"
    UI->>Embed: Embed query text
    Embed-->>UI: Query vector [768 dims]
    UI->>FAISS: Search(vector, top_k=5)
    FAISS-->>UI: [chunk_ids, scores]
    UI->>Meta: Get chunk texts & URLs
    Meta-->>UI: Context chunks
    
    Note over UI,LLM: Build prompt with context
    
    UI->>LLM: System prompt + Context + Question
    LLM-->>UI: Generated answer with citations
    UI-->>User: Answer + Source links
```

### 3.5 Complete Pipeline Flow Diagram

```mermaid
flowchart TD
    START[Start] --> CRAWL{Run Crawler?}
    
    CRAWL -->|Yes| DOWNLOAD[download_sfmc_corpus.py]
    DOWNLOAD --> FETCH[Fetch URLs<br/>Respect robots.txt]
    FETCH --> EXTRACT[Extract Text<br/>HTML: trafilatura<br/>PDF: pypdf]
    EXTRACT --> CHUNK[Chunk Text<br/>3500 chars, 300 overlap]
    CHUNK --> SAVE_CHUNKS[Save to chunks.jsonl]
    
    CRAWL -->|No, Use Existing| SAVE_CHUNKS
    
    SAVE_CHUNKS --> BUILD_IDX[build_index.py]
    BUILD_IDX --> LOAD_CHUNKS[Load chunks.jsonl]
    LOAD_CHUNKS --> EMBED_ALL[Embed all chunks<br/>via Ollama]
    EMBED_ALL --> NORMALIZE[Normalize vectors<br/>L2 normalization]
    NORMALIZE --> CREATE_FAISS[Create FAISS index<br/>IndexFlatIP]
    CREATE_FAISS --> SAVE_IDX[Save index files]
    
    SAVE_IDX --> RUN_APP[rag_app.py]
    RUN_APP --> LOAD_IDX[Load FAISS index]
    LOAD_IDX --> START_UI[Start Gradio UI]
    START_UI --> WAIT[Wait for user query]
    
    WAIT --> QUERY[User asks question]
    QUERY --> EMBED_Q[Embed query]
    EMBED_Q --> SEARCH[FAISS similarity search]
    SEARCH --> RETRIEVE[Retrieve top K chunks]
    RETRIEVE --> FORMAT[Format context]
    FORMAT --> GENERATE[LLM generates answer]
    GENERATE --> CITE[Add citations]
    CITE --> DISPLAY[Display to user]
    
    DISPLAY --> WAIT
    
    style DOWNLOAD fill:#e3f2fd
    style BUILD_IDX fill:#fff3e0
    style RUN_APP fill:#e8f5e9
    style GENERATE fill:#fce4ec
```

---

## 4. Project Approach & Methodology

### 4.0 Module Architecture & Code Organization

```mermaid
graph LR
    subgraph "download_sfmc_corpus.py - 770 lines"
        DL_MAIN[Main Function]
        DL_CRAWLER[Web Crawler]
        DL_ROBOTS[RobotsManager Class]
        DL_DOWN[Downloader Class]
        DL_EXTRACT[Text Extractors]
        DL_CHUNK[Chunking Logic]
    end
    
    subgraph "build_index.py - 130 lines"
        BI_MAIN[Main Function]
        BI_EMBED[Embedding Function]
        BI_FAISS[FAISS Builder]
        BI_SAVE[Save Index & Metadata]
    end
    
    subgraph "rag_app.py - 200 lines"
        RA_MAIN[Main Function]
        RA_LOAD[Index Loader]
        RA_EMBED[Query Embedder]
        RA_RETRIEVE[Retriever]
        RA_LLM[LLM Chat]
        RA_UI[Gradio Interface]
    end
    
    DL_MAIN --> DL_CRAWLER
    DL_CRAWLER --> DL_ROBOTS
    DL_ROBOTS --> DL_DOWN
    DL_DOWN --> DL_EXTRACT
    DL_EXTRACT --> DL_CHUNK
    DL_CHUNK -.-> |chunks.jsonl| BI_MAIN
    
    BI_MAIN --> BI_EMBED
    BI_EMBED --> BI_FAISS
    BI_FAISS --> BI_SAVE
    BI_SAVE -.-> |faiss.index<br/>meta.jsonl| RA_MAIN
    
    RA_MAIN --> RA_LOAD
    RA_LOAD --> RA_EMBED
    RA_EMBED --> RA_RETRIEVE
    RA_RETRIEVE --> RA_LLM
    RA_LLM --> RA_UI
    
    style DL_MAIN fill:#e3f2fd
    style BI_MAIN fill:#fff3e0
    style RA_MAIN fill:#e8f5e9
```

#### Key Module Responsibilities

| Module | Lines | Responsibility | Key Functions/Classes |
|--------|-------|----------------|----------------------|
| **download_sfmc_corpus.py** | 770 | Data ingestion, web crawling, text extraction | `Downloader`, `RobotsManager`, `extract_main_text_from_html()`, `chunk_text()` |
| **build_index.py** | 130 | Vector index creation from chunks | `ollama_embed()`, `build_index()`, FAISS index construction |
| **rag_app.py** | 200 | Query runtime and UI | `load_index()`, `retrieve()`, `answer_question()`, Gradio interface |

#### Data Flow Between Modules

```
download_sfmc_corpus.py
    ↓ produces
data/chunks/chunks.jsonl
    ↓ consumed by
build_index.py
    ↓ produces
data/index/faiss.index + meta.jsonl
    ↓ consumed by
rag_app.py
    ↓ serves
User via Gradio UI
```

---

## 4. Project Approach & Methodology

### 4.1 Design Philosophy

This project was built with three core principles:

1. **Privacy First**: All processing happens locally. No student questions or data are sent to external APIs.
2. **Transparency**: Every answer includes citations. Users can verify sources.
3. **Maintainability**: Simple architecture that VCU staff can update and extend.

### 4.2 Technology Selection & Tradeoffs

#### Embedding Model: nomic-embed-text

| Option Considered | Pros | Cons | Decision |
|-------------------|------|------|----------|
| **OpenAI ada-002** | Best quality | Cloud dependency, cost | ❌ |
| **sentence-transformers** | Good quality | Complex setup | ❌ |
| **nomic-embed-text** | Good quality, runs in Ollama | Slightly lower quality than ada | ✅ Selected |

**Rationale**: Runs locally via Ollama, no cloud costs, good balance of quality and speed.

#### Chat Model: qwen3:8b

| Option Considered | Pros | Cons | Decision |
|-------------------|------|------|----------|
| **GPT-4** | Best reasoning | Cloud only, expensive | ❌ |
| **llama3:8b** | Good quality | Slower reasoning | ❌ |
| **qwen3:8b** | Strong reasoning, efficient | Slightly slower | ✅ Selected |
| **qwen2.5:3b** | Very fast | Lower quality | Alternative for speed |

**Rationale**: Best balance of reasoning quality and local performance. Staff can switch to smaller models if speed is a priority.

#### Vector Index: FAISS IndexFlatIP

| Option Considered | Pros | Cons | Decision |
|-------------------|------|------|----------|
| **FAISS IndexFlatIP** | Exact search, simple | O(n) search time | ✅ Selected |
| **FAISS HNSW** | Faster search | Approximate, complex | Not needed yet |
| **Pinecone/Weaviate** | Managed, scalable | Cloud dependency | ❌ |

**Rationale**: With ~2,200 chunks, exact search is fast enough (<50ms). Keeps system simple.

### 4.3 Chunking Strategy

Text must be split into "chunks" for effective retrieval. The strategy involves tradeoffs:

```mermaid
flowchart LR
    subgraph Input["Original Document"]
        DOC["Long document text about financial aid, 
        spanning multiple paragraphs and topics...
        (5000+ characters)"]
    end
    
    subgraph Chunking["Chunking Process"]
        direction TB
        C1["Chunk 1 (3500 chars)"]
        OV1["↕ 300 char overlap"]
        C2["Chunk 2 (3500 chars)"]
        OV2["↕ 300 char overlap"]
        C3["Chunk 3 (remaining)"]
    end
    
    DOC --> C1
    C1 --> OV1
    OV1 --> C2
    C2 --> OV2
    OV2 --> C3
```

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| **Max chunk size** | 3,500 chars | Fits in LLM context with 5 chunks |
| **Overlap** | 300 chars | Preserves context at boundaries |
| **Min chunk size** | 200 chars | Filters out navigation/junk text |

### 4.4 Retrieval Parameters

| Parameter | Default | Effect |
|-----------|---------|--------|
| **Top K** | 5 | Number of chunks retrieved |
| **Min Similarity** | 0.20 | Threshold for relevance |

**Tuning guidance:**

| Scenario | Adjust |
|----------|--------|
| Getting irrelevant chunks | Increase Min Similarity to 0.30+ |
| Getting "no results" | Decrease Min Similarity to 0.15 |
| Need more context | Increase Top K to 7-10 |
| Responses too slow | Decrease Top K to 3 |

---

## 5. Data Sources & Coverage

### 5.1 Source Overview

The knowledge base is built from authoritative public sources:

| Source | Shortcode | Content | Chunks |
|--------|-----------|---------|--------|
| **VCU Student Financial Services** | VCU_SFS | Official VCU SFS pages, forms, FAQs | 179 |
| **SCHEV Research** | SCHEV_RESEARCH | State Council of Higher Education reports | 1,722 |
| **CFPB** | CFPB | Consumer Financial Protection Bureau resources | 325 |
| **Federal Student Aid** | FSA | studentaid.gov (FAFSA, aid types) | (optional) |

**Total indexed chunks: 2,226**

### 5.2 Crawling Architecture

```mermaid
flowchart TD
    subgraph Robots["robots.txt Compliance"]
        R1[Parse robots.txt]
        R2[Extract Crawl-delay]
        R3[Check Disallow rules]
    end
    
    subgraph Crawl["Crawl Process"]
        S[Seed URLs]
        Q[URL Queue]
        F[Fetch Page]
        E[Extract Links]
        D[Download Content]
    end
    
    subgraph Process["Processing"]
        HTML[HTML → trafilatura]
        PDF[PDF → pypdf]
        CSV[CSV → summary]
        OUT[(docs.jsonl)]
    end
    
    R1 --> R2 --> R3
    S --> Q
    Q --> R3
    R3 -->|Allowed| F
    R3 -->|Blocked| Q
    F --> E
    E --> Q
    F --> D
    D --> HTML
    D --> PDF
    D --> CSV
    HTML --> OUT
    PDF --> OUT
    CSV --> OUT
```

### 5.3 robots.txt Compliance

The crawler respects all website policies:

```python
# Default per-domain delays (also parses Crawl-delay from robots.txt)
DEFAULT_DOMAIN_DELAY = {
    "studentaid.gov": 7.0,      # robots.txt Crawl-delay: 7
    "sfs.vcu.edu": 1.0,
    "www.schev.edu": 1.0,
    "research.schev.edu": 1.0,
    "www.consumerfinance.gov": 1.0,
}
```

---

## 6. Detailed Pipeline Documentation

### 6.1 Stage 1: Data Ingestion

**Script:** `download_sfmc_corpus.py`

This script handles all data collection from source websites.

```mermaid
flowchart LR
    subgraph Input
        SEEDS[Seed URLs]
        SITEMAP[Sitemaps]
    end
    
    subgraph Downloader["Downloader Class"]
        ROBOTS[RobotsManager]
        LIMITER[RateLimiter]
        FETCH[fetch]
        SAVE[save_and_index]
    end
    
    subgraph Output
        RAW[data/raw/]
        DOCS[data/processed/docs.jsonl]
        CHUNKS[data/chunks/chunks.jsonl]
    end
    
    SEEDS --> FETCH
    SITEMAP --> FETCH
    ROBOTS --> FETCH
    LIMITER --> FETCH
    FETCH --> SAVE
    SAVE --> RAW
    SAVE --> DOCS
    DOCS --> CHUNKS
```

**Key Components:**

| Component | Purpose |
|-----------|---------|
| `RobotsManager` | Parses and caches robots.txt, enforces rules |
| `RateLimiter` | Respects crawl delays per domain |
| `Downloader` | Fetches URLs, extracts text, saves output |
| `chunk_text()` | Splits documents into overlapping chunks |

**Output Files:**

| File | Description |
|------|-------------|
| `data/raw/{SOURCE}/` | Original HTML/PDF files |
| `data/processed/docs.jsonl` | Extracted text with metadata |
| `data/chunks/chunks.jsonl` | Chunked text ready for embedding |

### 6.2 Stage 2: Embedding & Indexing

**Script:** `build_index.py`

This script converts text chunks into vectors and builds the searchable index.

```mermaid
flowchart TD
    subgraph Input
        CHUNKS[(chunks.jsonl)]
    end
    
    subgraph Embedding["Embedding Process"]
        READ[Read chunk text]
        FILTER[Filter short chunks]
        EMBED[Call Ollama embed API]
        NORM[Normalize vectors]
    end
    
    subgraph Index["FAISS Index"]
        BUILD[Build IndexFlatIP]
        WRITE[Write to disk]
    end
    
    subgraph Output
        FAISS[(faiss.index)]
        META[(meta.jsonl)]
        INFO[(index.json)]
    end
    
    CHUNKS --> READ
    READ --> FILTER
    FILTER --> EMBED
    EMBED --> NORM
    NORM --> BUILD
    BUILD --> WRITE
    WRITE --> FAISS
    WRITE --> META
    WRITE --> INFO
```

**Embedding Details:**

| Property | Value |
|----------|-------|
| Model | nomic-embed-text |
| Dimensions | 768 |
| Normalization | L2 normalized for cosine similarity |
| Index type | IndexFlatIP (inner product = cosine after L2 norm) |

**Output Files:**

| File | Description |
|------|-------------|
| `data/index/faiss.index` | Binary FAISS index file |
| `data/index/meta.jsonl` | Chunk metadata (text, URLs, sources) |
| `data/index/index.json` | Index summary (model, dimensions, counts) |

### 6.3 Stage 3: Query & Response

**Script:** `rag_app.py`

This script runs the chatbot interface and handles user queries.

```mermaid
flowchart TD
    subgraph UI["Gradio Interface"]
        INPUT[User Question]
        PARAMS[Top K, Min Similarity]
        CHAT[Chat History]
    end
    
    subgraph Query["Query Processing"]
        Q_EMBED[Embed Question]
        SEARCH[FAISS Search]
        FILTER[Score Filtering]
        CTX[Build Context]
    end
    
    subgraph Generation["Response Generation"]
        PROMPT[System Prompt + Context + Question]
        LLM[Ollama Chat API]
        FORMAT[Format with Citations]
    end
    
    subgraph Output
        ANSWER[Answer Text]
        SOURCES[Source Links]
    end
    
    INPUT --> Q_EMBED
    PARAMS --> SEARCH
    Q_EMBED --> SEARCH
    SEARCH --> FILTER
    FILTER --> CTX
    CTX --> PROMPT
    PROMPT --> LLM
    LLM --> FORMAT
    FORMAT --> ANSWER
    FORMAT --> SOURCES
    ANSWER --> CHAT
    SOURCES --> CHAT
```

**System Prompt:**

The LLM is instructed with specific guidelines:

```
You are the Student Financial Management Center (SFMC) assistant for 
Virginia Commonwealth University students.

Use ONLY the provided context to answer questions about financial aid, 
FAFSA, scholarships, billing, and money management.

If the context is insufficient or missing, say so explicitly and 
suggest contacting VCU Student Financial Services.

Be cautious with deadlines and dollar amounts; advise the student to 
verify on official pages.

Do not provide legal or financial advice. Provide clear, concise 
guidance and next steps.

Cite sources using bracketed numbers like [1], [2] that match the context.
```

---

## 7. Backend Architecture Deep Dive

### 7.1 File Structure

```
RAG/
├── download_sfmc_corpus.py    # Data ingestion script (771 lines)
├── build_index.py             # Index building script (184 lines)
├── rag_app.py                 # Chatbot application (270 lines)
├── requirements.txt           # Python dependencies
├── README.md                  # Quick start guide
├── VCU_SFMC_RAG_Documentation.md  # This document
│
├── data/
│   ├── raw/                   # Original downloaded files
│   │   ├── VCU_SFS/          # VCU SFS HTML/PDFs
│   │   ├── SCHEV_RESEARCH/   # SCHEV documents
│   │   └── CFPB/             # CFPB resources
│   │
│   ├── processed/
│   │   └── docs.jsonl         # Extracted documents
│   │
│   ├── chunks/
│   │   └── chunks.jsonl       # Text chunks for embedding
│   │
│   └── index/
│       ├── faiss.index        # Vector index
│       ├── meta.jsonl         # Chunk metadata
│       └── index.json         # Index summary
│
└── docs/
    └── images/                # Screenshots and diagrams
```

### 7.2 Key Code Components

#### Embedding Function

```python
def ollama_embed(text: str, model: str, host: str, timeout: int = 60) -> List[float]:
    """
    Embeds text using Ollama's embedding API.
    Tries multiple endpoints for compatibility with different Ollama versions.
    Returns a 768-dimensional vector.
    """
    api_base, v1_base = _normalize_host(host)
    endpoints = [
        (f"{api_base}/api/embeddings", {"model": model, "prompt": text}),
        (f"{api_base}/api/embed", {"model": model, "input": text}),
        (f"{v1_base}/embeddings", {"model": model, "input": text}),
    ]
    # Tries each endpoint until one works...
```

#### Retrieval Function

```python
def retrieve(query: str, index, metas, top_k: int, min_score: float):
    """
    1. Embeds the query using the same model as indexing
    2. Normalizes the vector
    3. Searches FAISS index for top_k similar chunks
    4. Filters results below min_score threshold
    5. Returns list of hits with scores and metadata
    """
    q_emb = ollama_embed(query, EMBED_MODEL, OLLAMA_HOST)
    q = np.array([q_emb], dtype="float32")
    faiss.normalize_L2(q)
    
    scores, ids = index.search(q, top_k)
    hits = []
    for score, idx in zip(scores[0], ids[0]):
        if idx < 0 or score < min_score:
            continue
        hit = dict(metas[idx])
        hit["score"] = float(score)
        hits.append(hit)
    return hits
```

### 7.3 Configuration Reference

All configuration is done through environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Ollama server URL |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Model for embeddings |
| `OLLAMA_CHAT_MODEL` | `qwen3:8b` | Model for chat |
| `OLLAMA_CHAT_TIMEOUT` | `300` | Chat request timeout (seconds) |
| `RAG_INDEX_DIR` | `data/index` | Path to index files |

---

## 8. Installation Guide

### 8.1 Prerequisites

| Requirement | Version | Check Command |
|-------------|---------|---------------|
| macOS or Linux | Any recent | N/A |
| Python | 3.10+ | `python3 --version` |
| Ollama | Latest | `ollama --version` |
| ~8GB disk space | - | For models and data |
| ~8GB RAM | - | For running qwen3:8b |

### 8.2 Step-by-Step Installation

#### Step 1: Install Ollama

Download from [ollama.ai](https://ollama.ai) or:

```bash
# macOS (Homebrew)
brew install ollama
```

Start Ollama:
```bash
ollama serve
```

#### Step 2: Pull Required Models

```bash
# Embedding model (required)
ollama pull nomic-embed-text

# Chat model (choose one)
ollama pull qwen3:8b          # Best quality, ~5GB, slower
# OR
ollama pull qwen2.5:3b        # Faster, ~2GB, good quality
```

#### Step 3: Configure pip (Homebrew Python only)

If using Homebrew Python, create/edit `~/.config/pip/pip.conf`:

```ini
[global]
break-system-packages = true
user = true
```

#### Step 4: Clone/Download the Project

Ensure you have the project at `/Users/jeetk/Desktop/RAG` (or your preferred location).

#### Step 5: Install Python Dependencies

```bash
cd /Users/jeetk/Desktop/RAG
python3 -m pip install -r requirements.txt
```

The dependencies are:
- `requests` - HTTP client
- `beautifulsoup4` - HTML parsing
- `trafilatura` - Main text extraction
- `pypdf` - PDF text extraction
- `numpy` - Numerical operations
- `faiss-cpu` - Vector search
- `gradio` - Web UI
- `tqdm` - Progress bars

#### Step 6: Verify Installation

```bash
# Check Ollama is running
curl http://127.0.0.1:11434/api/tags

# Check models are available
ollama list
```

### 8.3 Building the Knowledge Base

If starting fresh or updating content:

```bash
# Step 1: Download and process data
python3 download_sfmc_corpus.py --out data --max-vcu 0 --max-schev 0 --max-fsa 120 --max-cfpb 200

# Step 2: Build vector index
python3 build_index.py --chunks data/chunks/chunks.jsonl --out data/index
```

> [!NOTE]
> The `--max-*` flags limit pages per source for testing. Remove them or increase values for full corpus.

### 8.4 Running the Chatbot

```bash
python3 rag_app.py
```

Open in browser: **http://127.0.0.1:7860**

---

## 9. User Guide

### 9.1 Starting the Chatbot

1. Ensure Ollama is running (`ollama serve` or Ollama app)
2. Run `python3 rag_app.py`
3. Open http://127.0.0.1:7860 in your browser

### 9.2 Using the Interface

The interface has three main controls:

| Control | Purpose | Recommended |
|---------|---------|-------------|
| **Top K** | Number of source chunks to retrieve | 3-5 |
| **Min Similarity** | Threshold for relevance (0-1) | 0.20-0.35 |
| **Show Context** | Display retrieved chunks | Off (enable for debugging) |

### 9.3 Asking Questions

**Good question examples:**
- "How do I apply for FAFSA at VCU?"
- "What documents do I need for a dependency override?"
- "How does SAP warning affect my financial aid?"
- "What payment plan options does VCU offer?"

**Tips for best results:**
- Be specific in your questions
- Use terminology from financial aid (FAFSA, SAP, COA, etc.)
- Ask one question at a time

### 9.4 Understanding Responses

Each response includes:

1. **Answer**: Natural language response based on sources
2. **Citations**: Bracketed numbers [1], [2] referencing sources
3. **Sources**: List of URLs with source labels

**Example response:**

> To apply for FAFSA at VCU, you should complete the Free Application for Federal Student Aid at studentaid.gov [1]. VCU's school code is 003735 [2]. The priority deadline is typically March 1 for the upcoming academic year [1].
>
> Sources:
> [1] https://sfs.vcu.edu/financial-aid/fafsa/ (VCU_SFS)
> [2] https://studentaid.gov/... (FSA)

### 9.5 When to Escalate

The chatbot should be used for **informational questions only**. Refer students to human staff when:

- Question involves specific student account details
- Eligibility decisions are needed
- Appeals or exceptions are requested
- The chatbot says it lacks sufficient context
- Complex situations involving multiple issues

---

## 10. Maintenance & Operations

### 10.1 Refreshing Data

Re-crawl sources periodically to keep content current:

```bash
# Full refresh
python3 download_sfmc_corpus.py --out data

# Then rebuild index
python3 build_index.py --chunks data/chunks/chunks.jsonl --out data/index
```

**Recommended frequency:** Monthly or when policies change

### 10.2 Updating Models

To try different models:

```bash
# Pull new model
ollama pull llama3:8b

# Run with different model
OLLAMA_CHAT_MODEL=llama3:8b python3 rag_app.py
```

### 10.3 Monitoring

Check index statistics:

```bash
cat data/index/index.json
```

Example output:
```json
{
  "embedding_model": "nomic-embed-text",
  "dim": 768,
  "chunks": 2226,
  "sources": {
    "VCU_SFS": 179,
    "SCHEV_RESEARCH": 1722,
    "CFPB": 325
  },
  "created_at": "2026-01-26T02:10:51+00:00"
}
```

### 10.4 Backup

Important files to backup:
- `data/index/` - The vector index
- `data/chunks/chunks.jsonl` - Source chunks
- All Python scripts

---

## 11. Working Examples

### 11.1 Example Q&A Sessions

**Question 1: FAFSA Process**

> **User:** How do I apply for FAFSA at VCU?
>
> **Assistant:** To apply for FAFSA at VCU, follow these steps:
>
> 1. Create an FSA ID at studentaid.gov if you haven't already [1]
> 2. Complete the FAFSA at fafsa.gov using VCU's school code: 003735 [2]
> 3. Submit by VCU's priority deadline (typically March 1) for best consideration [2]
>
> After submission, you'll receive a Student Aid Report (SAR) and VCU will notify you of your financial aid package.
>
> Sources:
> [1] https://studentaid.gov/h/apply-for-aid/fafsa (FSA)
> [2] https://sfs.vcu.edu/financial-aid/ (VCU_SFS)

**Question 2: SAP Policy**

> **User:** What happens if I'm on SAP warning?
>
> **Assistant:** If you're on Satisfactory Academic Progress (SAP) Warning at VCU:
>
> 1. You can still receive financial aid for one more semester [1]
> 2. You must meet SAP requirements by the end of the warning period [1]
> 3. If you don't meet requirements after warning, you'll be placed on Financial Aid Suspension [1]
>
> To get back in good standing, you need to maintain both GPA requirements (2.0 minimum) and credit completion rate (67%) [2].
>
> Please verify specific requirements with SFS, as policies may be updated.
>
> Sources:
> [1] https://sfs.vcu.edu/financial-aid/sap/ (VCU_SFS)
> [2] https://research.schev.edu/... (SCHEV_RESEARCH)

### 11.2 Screenshots

*(Screenshots will be added in the docs/images/ folder)*

| Screenshot | Description |
|------------|-------------|
| `ui-home.png` | Landing page of the chatbot |
| `ui-answer.png` | Example question with response and citations |
| `index-build.png` | Terminal showing successful index build |

---

## 12. Appendices

### Appendix A: Troubleshooting

#### Problem: "Cannot reach Ollama"

**Solution:**
```bash
# Check if Ollama is running
curl http://127.0.0.1:11434/api/tags

# If not, start it
ollama serve
# OR use the Ollama app
```

#### Problem: Very slow responses

**Solutions:**
1. Reduce Top K to 3
2. Use a smaller model: `OLLAMA_CHAT_MODEL=qwen2.5:3b python3 rag_app.py`
3. Ensure no other heavy processes are running

#### Problem: "No results found"

**Solutions:**
1. Lower Min Similarity to 0.15
2. Rephrase the question with different terms
3. Check if the topic is covered in the indexed sources

#### Problem: Index not found

**Solution:**
```bash
# Rebuild the index
python3 build_index.py --chunks data/chunks/chunks.jsonl --out data/index
```

### Appendix B: Glossary

| Term | Definition |
|------|------------|
| **RAG** | Retrieval-Augmented Generation - combining search with LLM |
| **FAISS** | Facebook AI Similarity Search - vector search library |
| **Embedding** | Converting text to a numerical vector representation |
| **Chunk** | A segment of a document, sized for retrieval |
| **LLM** | Large Language Model - AI model that generates text |
| **Ollama** | Tool for running LLMs locally |
| **Cosine Similarity** | Measure of vector similarity (0-1, higher = more similar) |
| **Top K** | Number of most similar chunks to retrieve |

### Appendix C: Adding New Sources

To add a new data source:

1. Edit `download_sfmc_corpus.py`:
   - Add seed URLs to a new list (e.g., `NEW_SOURCE_SEEDS`)
   - Add URL patterns to allow list
   - Add domain delay configuration

2. Add crawl logic in the main function

3. Re-run ingestion and indexing

### Appendix D: Security & Privacy

| Aspect | Details |
|--------|---------|
| **Data Collection** | Only public website content |
| **Storage** | All data stored locally |
| **Network** | No data sent to external APIs |
| **Student PII** | None collected or processed |
| **Access Control** | OS-level (run on staff machine only) |

---

## Document History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-01-27 | Initial documentation |
| 2.0 | 2026-01-28 | Enhanced with diagrams, tradeoffs, detailed guides |

---

*For questions about this documentation or the RAG system, contact Jeet K.*
