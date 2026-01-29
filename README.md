# VCU SFMC RAG - Financial Aid Assistant

> **Retrieval-Augmented Generation (RAG) chatbot for VCU Student Financial Management Center**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

An intelligent chatbot that provides accurate, source-cited answers to student financial aid questions using:
- 🔍 Semantic search with FAISS vector indexing
- 🤖 Local LLMs via Ollama (privacy-first, no cloud dependencies)
- 📚 Curated knowledge base from VCU, SCHEV, Federal Student Aid, and CFPB sources
- 🌐 User-friendly Gradio web interface

---

## 📋 Table of Contents

- [Features](#-features)
- [Architecture](#-architecture)
- [Quick Start](#-quick-start)
- [Installation](#-installation)
- [Usage](#-usage)
- [Project Structure](#-project-structure)
- [Configuration](#-configuration)
- [Data Sources](#-data-sources)
- [Development](#-development)
- [Troubleshooting](#-troubleshooting)
- [Contributing](#-contributing)
- [License](#-license)

---

## ✨ Features

- **🔐 Privacy-First**: Fully local deployment - no student data leaves your machine
- **📖 Source Citations**: Every answer includes traceable references to official documents
- **🎯 Accurate Responses**: RAG architecture eliminates AI hallucinations by grounding answers in real sources
- **⚡ Fast Search**: FAISS vector indexing enables sub-second retrieval from 2000+ document chunks
- **🔧 Customizable**: Adjustable retrieval parameters (Top K, similarity threshold)
- **📊 Comprehensive Coverage**: Financial aid, FAFSA, scholarships, SAP policies, billing, and money management

### What This System Does NOT Do

- ❌ Access student records or private data
- ❌ Make eligibility decisions or process applications
- ❌ Provide legal or professional financial advice
- ❌ Replace human counselors for complex cases

---

## 🏗️ Architecture

### High-Level System Design

```
┌─────────────────────────────────────────────────────────────┐
│                     Data Sources                            │
│  VCU SFS │ SCHEV │ Federal Student Aid │ CFPB              │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│            Ingestion Pipeline (download_sfmc_corpus.py)      │
│  Web Crawler → Text Extraction → Chunking → JSONL Storage  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              Indexing (build_index.py)                       │
│  Load Chunks → Embed (Ollama) → Build FAISS Index          │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                Query Runtime (rag_app.py)                    │
│  User Query → Embed → FAISS Search → LLM → Cited Answer    │
│                 Gradio Web Interface (Port 7860)            │
└─────────────────────────────────────────────────────────────┘
```

### Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Web Crawling** | `requests`, `BeautifulSoup` | Download source content |
| **Text Extraction** | `trafilatura`, `pypdf` | Extract clean text from HTML/PDFs |
| **Embeddings** | Ollama + `nomic-embed-text` | Convert text to 768-dim vectors |
| **Vector Search** | FAISS (IndexFlatIP) | Fast cosine similarity search |
| **LLM** | Ollama + `qwen3:8b` | Natural language generation |
| **Web UI** | Gradio | Chat interface |
| **Runtime** | Python 3.10+ | Application environment |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10 or higher
- [Ollama](https://ollama.com/) installed and running
- 8GB RAM minimum (16GB recommended)
- 10GB free disk space

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/vcu-sfmc-rag.git
cd vcu-sfmc-rag
```

### 2. Set Up Python Environment

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Install Ollama Models

```bash
ollama pull qwen3:8b
ollama pull nomic-embed-text
```

### 4. Download and Process Data

```bash
# Quick test with limited data
python download_sfmc_corpus.py --out data --max-vcu 50 --max-schev 50 --max-fsa 100 --max-cfpb 100

# Full corpus (takes ~30-60 minutes)
python download_sfmc_corpus.py --out data
```

### 5. Build Vector Index

```bash
python build_index.py --chunks data/chunks/chunks.jsonl --out data/index
```

### 6. Launch the Chatbot

```bash
python rag_app.py
```

Open http://127.0.0.1:7860 in your browser and start asking questions! 🎉

---

## 📦 Installation

### Detailed Installation Steps

#### 1. System Requirements

- **Operating System**: macOS, Linux, or Windows (with WSL2)
- **Python**: 3.10 or higher
- **RAM**: 8GB minimum, 16GB recommended
- **Storage**: 10GB free space
- **Ollama**: Latest version

#### 2. Install Ollama

**macOS/Linux**:
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**Windows**:
Download from [ollama.com](https://ollama.com/download)

**Verify Installation**:
```bash
ollama --version
```

#### 3. Clone and Setup

```bash
# Clone repository
git clone https://github.com/yourusername/vcu-sfmc-rag.git
cd vcu-sfmc-rag

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

#### 4. Download AI Models

```bash
# Start Ollama service
ollama serve

# In a new terminal, pull models
ollama pull qwen3:8b        # Chat model (~4.7GB)
ollama pull nomic-embed-text  # Embedding model (~274MB)
```

**Alternative Models** (if you need faster/lighter options):
```bash
ollama pull qwen2.5:3b      # Faster, smaller chat model
ollama pull llama3:8b       # Alternative chat model
```

---

## 🎯 Usage

### Basic Usage

```bash
# 1. Ensure Ollama is running
ollama serve

# 2. Run the chatbot
python rag_app.py

# 3. Open browser to http://127.0.0.1:7860
```

### Interface Controls

The Gradio interface provides three main controls:

| Control | Default | Range | Purpose |
|---------|---------|-------|---------|
| **Top K** | 5 | 1-10 | Number of document chunks to retrieve |
| **Min Similarity** | 0.20 | 0-1 | Minimum cosine similarity threshold |
| **Show Context** | Off | On/Off | Display retrieved chunks (for debugging) |

### Example Questions

**Good Questions**:
- "How do I apply for FAFSA at VCU?"
- "What is the SAP policy for financial aid?"
- "What documents do I need for a dependency override?"
- "When is the priority deadline for scholarships?"
- "How do I set up a payment plan?"

**Tips for Best Results**:
- ✅ Be specific and use financial aid terminology (FAFSA, SAP, COA)
- ✅ Ask one question at a time
- ✅ Include context if asking about deadlines (e.g., "for Fall 2024")
- ❌ Avoid vague questions like "Tell me about money"

### Adjusting Parameters

#### When to Increase Top K (5 → 8-10)
- System says "I couldn't find that information" but you know it exists
- Question requires information from multiple policy areas
- Answers seem incomplete

#### When to Decrease Top K (5 → 3)
- Answers include irrelevant information
- System is slow
- Questions are simple and specific

#### When to Lower Min Similarity (0.20 → 0.10-0.15)
- System frequently can't find answers
- Exploring new topics
- Questions use different terminology than sources

#### When to Raise Min Similarity (0.20 → 0.30-0.40)
- Answers include loosely related or off-topic information
- Need very precise matches

---

## 📁 Project Structure

```
vcu-sfmc-rag/
│
├── download_sfmc_corpus.py   # Web crawler & data ingestion (770 lines)
├── build_index.py            # FAISS index builder (130 lines)
├── rag_app.py                # Gradio chatbot interface (200 lines)
├── requirements.txt          # Python dependencies
├── README.md                 # This file
│
├── data/                     # Generated data (not in git)
│   ├── raw/                  # Downloaded HTML/PDF files
│   │   ├── VCU_SFS/
│   │   ├── SCHEV_RESEARCH/
│   │   ├── FSA/
│   │   └── CFPB/
│   ├── processed/
│   │   └── docs.jsonl        # Extracted documents
│   ├── chunks/
│   │   └── chunks.jsonl      # Text chunks for embedding
│   └── index/
│       ├── faiss.index       # FAISS vector index
│       ├── meta.jsonl        # Chunk metadata
│       └── index.json        # Index statistics
│
└── docs/                     # Documentation
    ├── VCU_SFMC_RAG_Documentation.md
    └── VCU_RAG_Simple_Guide.md
```

### File Descriptions

| File | Purpose | Size |
|------|---------|------|
| `download_sfmc_corpus.py` | Crawls websites, extracts text, creates chunks | 770 lines |
| `build_index.py` | Embeds chunks and builds FAISS index | 130 lines |
| `rag_app.py` | Query runtime with Gradio UI | 200 lines |
| `requirements.txt` | Python package dependencies | 8 packages |
| `data/chunks/chunks.jsonl` | Text chunks (one per line) | ~2200 chunks |
| `data/index/faiss.index` | FAISS vector index | ~6.6MB |
| `data/index/meta.jsonl` | Chunk metadata (URLs, sources) | ~1.8MB |

---

## ⚙️ Configuration

### Environment Variables

```bash
# Ollama Configuration
export OLLAMA_HOST="http://127.0.0.1:11434"
export OLLAMA_EMBED_MODEL="nomic-embed-text"
export OLLAMA_CHAT_MODEL="qwen3:8b"
export OLLAMA_CHAT_TIMEOUT="300"  # seconds

# RAG Configuration
export RAG_INDEX_DIR="data/index"

# Debugging
export SITEMAP_DEBUG="1"  # Enable sitemap debugging
```

### Changing Models

```bash
# Use a different chat model
OLLAMA_CHAT_MODEL=llama3:8b python rag_app.py

# Use a different embedding model
OLLAMA_EMBED_MODEL=mxbai-embed-large python build_index.py
```

### Custom Data Collection

Edit `download_sfmc_corpus.py` to add new sources:

```python
# Add custom seed URLs
CUSTOM_SEEDS = [
    "https://example.com/financial-aid/",
]

# Add domain to allowlist
allowed_domains = {"example.com"}
```

---

## 📚 Data Sources

### Coverage Statistics

| Source | Pages | Topics Covered |
|--------|-------|----------------|
| **VCU SFS** | ~180 | Financial aid, billing, payment plans, forms |
| **SCHEV** | ~1700 | Virginia state aid, TAG grants, research |
| **Federal Student Aid** | ~120 | FAFSA, federal grants, loans, verification |
| **CFPB** | ~325 | Financial wellness, budgeting, debt management |

### Data Collection Details

#### VCU Student Financial Services (sfs.vcu.edu)
- **Method**: Recursive crawling from seed URLs
- **Content**: HTML pages + PDFs
- **Respect**: 1s delay between requests
- **Coverage**: Financial aid, billing, forms, money management

#### SCHEV (schev.edu, research.schev.edu)
- **Method**: Crawling + CSV download detection
- **Content**: HTML, PDFs, CSVs
- **Respect**: 1s delay between requests
- **Coverage**: Virginia state aid programs, research reports

#### Federal Student Aid (studentaid.gov)
- **Method**: Sitemap-based ingestion
- **Content**: HTML + PDFs (filtered to relevant sections)
- **Respect**: 7s crawl-delay per robots.txt
- **Coverage**: FAFSA help, understanding aid, forms library

#### CFPB (consumerfinance.gov)
- **Method**: Sitemap-based ingestion
- **Content**: HTML + PDFs ("Paying for College" section)
- **Respect**: robots.txt disallow rules
- **Coverage**: Financial wellness, college financing

### Robots.txt Compliance

All crawlers respect:
- ✅ `robots.txt` disallow rules
- ✅ Crawl-delay directives
- ✅ User-Agent identification
- ✅ Rate limiting per domain

---

## 🛠️ Development

### Running Tests

```bash
# Quick test with limited data
python download_sfmc_corpus.py --out data --max-vcu 10 --max-schev 10 --max-fsa 20 --max-cfpb 20

# Build small index for testing
python build_index.py --chunks data/chunks/chunks.jsonl --out data/index --max-chunks 100

# Test retrieval
python -c "from rag_app import load_index, retrieve; idx, meta, info = load_index(); print(retrieve('FAFSA deadline', idx, meta, 5, 0.2))"
```

### Development Workflow

1. **Modify data collection**: Edit `download_sfmc_corpus.py`
2. **Re-run ingestion**: `python download_sfmc_corpus.py --out data`
3. **Rebuild index**: `python build_index.py --chunks data/chunks/chunks.jsonl --out data/index`
4. **Test changes**: `python rag_app.py`

### Code Style

This project follows Python best practices:
- **Formatting**: Black (line length 120)
- **Type hints**: Used throughout
- **Docstrings**: Google style
- **Imports**: Grouped by standard, third-party, local

---

## 🐛 Troubleshooting

### Common Issues

#### 1. "Cannot reach Ollama"

**Problem**: Ollama service is not running

**Solution**:
```bash
# Check if Ollama is running
curl http://127.0.0.1:11434/api/tags

# If not running, start it
ollama serve
```

#### 2. Very Slow Responses

**Causes**: 
- Large Top K value
- Heavy model (qwen3:8b)
- Limited system resources

**Solutions**:
```bash
# Use a smaller/faster model
OLLAMA_CHAT_MODEL=qwen2.5:3b python rag_app.py

# Or reduce Top K in the UI (set to 3)
# Or upgrade system RAM
```

#### 3. "No results found" / Empty Responses

**Causes**:
- Min Similarity threshold too high
- Question terminology doesn't match sources
- Topic not covered in corpus

**Solutions**:
- Lower Min Similarity to 0.10-0.15
- Rephrase question with financial aid terminology
- Check if topic is in indexed sources
- Increase Top K to 8-10

#### 4. Index Not Found Error

**Problem**: FAISS index not built

**Solution**:
```bash
python build_index.py --chunks data/chunks/chunks.jsonl --out data/index
```

#### 5. Import Errors

**Problem**: Missing dependencies

**Solution**:
```bash
pip install -r requirements.txt --upgrade
```

#### 6. Memory Issues During Index Building

**Problem**: System runs out of RAM

**Solution**:
```bash
# Build index with limited chunks
python build_index.py --chunks data/chunks/chunks.jsonl --out data/index --max-chunks 1000

# Or close other applications to free RAM
```

### Debug Mode

Enable debug logging:

```bash
# Enable sitemap debugging
export SITEMAP_DEBUG=1
python download_sfmc_corpus.py --out data

# Enable verbose FAISS output
python build_index.py --chunks data/chunks/chunks.jsonl --out data/index --timeout 120
```

---

## 📊 Performance Metrics

### Typical Performance

| Metric | Value |
|--------|-------|
| **Index Build Time** | ~5-10 minutes (2200 chunks) |
| **Index Size** | ~6.6MB (FAISS) + 1.8MB (metadata) |
| **Query Latency** | 2-5 seconds (Top K=5) |
| **Embedding Latency** | ~50ms per query |
| **FAISS Search** | <50ms |
| **LLM Generation** | 1-4 seconds |
| **Memory Usage** | ~2-4GB (chatbot running) |

### Scalability

- **Current**: ~2200 chunks, exact search (O(n))
- **Scaling**: For 10k+ chunks, consider FAISS HNSW (approximate search)
- **Hardware**: 8GB RAM handles up to ~5000 chunks comfortably

---

## 🤝 Contributing

We welcome contributions! Here's how you can help:

### Ways to Contribute

1. **Add New Data Sources**: Expand coverage with additional financial aid resources
2. **Improve Chunking**: Optimize chunk size and overlap for better retrieval
3. **Enhance UI**: Add features to Gradio interface (chat history, export, etc.)
4. **Documentation**: Improve guides, add tutorials, create videos
5. **Testing**: Report bugs, test edge cases, improve error handling

### Contribution Guidelines

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Clone your fork
git clone https://github.com/yourusername/vcu-sfmc-rag.git
cd vcu-sfmc-rag

# Set up development environment
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install black pytest  # Dev dependencies

# Make changes and test
python -m pytest tests/
black . --line-length 120
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- **VCU Student Financial Services** - For comprehensive financial aid documentation
- **Ollama** - For making local LLMs accessible
- **FAISS** - For efficient vector similarity search
- **Gradio** - For rapid UI development
- **Trafilatura** - For robust web content extraction

---

## 📞 Contact & Support

- **Project Maintainer**: Jeet K.
- **Issues**: [GitHub Issues](https://github.com/yourusername/vcu-sfmc-rag/issues)
- **Documentation**: [Full Technical Docs](docs/VCU_SFMC_RAG_Documentation.md)
- **User Guide**: [Simple Guide](docs/VCU_RAG_Simple_Guide.md)

---

## 🗺️ Roadmap

### Planned Features

- [ ] **Chat History**: Save and reload previous conversations
- [ ] **Multi-language Support**: Spanish language interface and responses
- [ ] **Advanced Analytics**: Query pattern analysis and reporting
- [ ] **API Endpoint**: REST API for programmatic access
- [ ] **Mobile App**: Native mobile interface
- [ ] **Knowledge Graph**: Visualize relationships between financial aid topics
- [ ] **Automated Updates**: Scheduled re-crawling of sources
- [ ] **A/B Testing**: Compare different embedding models and chunk sizes

### Version History

- **v2.0** (2026-01-28): Enhanced documentation, added architecture diagrams
- **v1.0** (2026-01-27): Initial release with core RAG functionality

---

## 📈 Statistics

```
Total Lines of Code: ~1100
├── download_sfmc_corpus.py: 770 lines
├── build_index.py: 130 lines
└── rag_app.py: 200 lines

Dependencies: 8 packages
├── requests
├── beautifulsoup4
├── trafilatura
├── pypdf
├── numpy
├── faiss-cpu
├── gradio
└── tqdm

Data Coverage: ~2200 document chunks
├── VCU_SFS: 179 chunks
├── SCHEV_RESEARCH: 1722 chunks
├── FSA: ~120 chunks
└── CFPB: 325 chunks
```

---

<p align="center">
  Made with ❤️ for VCU students
  <br>
  <sub>Helping students navigate financial aid, one question at a time</sub>
</p>
