# Repora — AI-Powered Agentic Report Generator

<div align="center">

![Repora Banner](https://img.shields.io/badge/Repora-Agentic%20AI-6C63FF?style=for-the-badge&logo=google&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=for-the-badge&logo=flask&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-API-4285F4?style=for-the-badge&logo=google&logoColor=white)
![Redis](https://img.shields.io/badge/Upstash%20Redis-Progress%20Tracking-DC382D?style=for-the-badge&logo=redis&logoColor=white)
![GCS](https://img.shields.io/badge/Google%20Cloud%20Storage-Persistent-4285F4?style=for-the-badge&logo=googlecloud&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)

**An agentic AI system that autonomously plans, writes, formats, and exports full professional reports — not a chatbot, but a production-grade workflow engine.**

[📖 Architecture](#-architecture) · [⚙️ Setup](#%EF%B8%8F-setup) · [🔌 API Reference](#-api-reference) · [🤝 Contributing](#-contributing)

</div>

---

## ✨ What is Repora?

Repora is a **multi-agent document generation system** powered by Google Gemini. Unlike a chatbot that returns raw text, Repora operates as an autonomous pipeline:

1. 🧠 **Plans** a full report outline from your single instruction
2. 📝 **Writes** each section independently with deep context awareness
3. 🎨 **Formats** to academic standards (IEEE, APA) — font sizes, headings, citations
4. 📊 **Generates** Mermaid diagrams, markdown tables, and visual anchors automatically
5. 📡 **Streams progress** live to the browser via Upstash Redis — section-by-section
6. 📄 **Exports** a fully structured, styled Word/PDF document

> **Tell it:** *"Generate a comprehensive market report on Quantum Computing"*
> **It delivers:** A 10–50 page report with Abstract, Intro, Methodology, Diagrams, IEEE References, and Appendices — tracked in real time.

---

## 🏗️ Architecture

### Agent Workflow

```
User Instruction
      │
      ▼
┌──────────────────────────────────────────────────┐
│                  Orchestrator                    │
│  • Intent detection (batch vs single edit)       │
│  • Context enrichment (topic, tone, length)      │
│  • Outline planning → section-by-section loop    │
└───────┬──────────────┬──────────────┬────────────┘
        │              │              │
        ▼              ▼              ▼
 ┌────────────┐ ┌────────────┐ ┌────────────┐
 │  Section   │ │ Formatting │ │  Visual    │
 │   Agent    │ │   Agent    │ │   Agent    │
 │ (Content)  │ │ (IEEE/APA) │ │ (Mermaid)  │
 └──────┬─────┘ └──────┬─────┘ └──────┬─────┘
        └──────────────┴──────────────┘
                        │
                        ▼
              ┌──────────────────┐
              │  Google Gemini   │  ← Returns structured JSON actions
              │  (w/ exp backoff)│     Retry: 2s → 4s → 8s
              └──────────────────┘
                        │
                        ▼
              ┌──────────────────┐
              │ Document Applyer │  ← Executes actions atomically
              └──────────────────┘
                        │
              ┌─────────┴──────────┐
              │                    │
              ▼                    ▼
   ┌──────────────────┐  ┌──────────────────┐
   │  Google Cloud    │  │  Upstash Redis   │
   │  Storage (GCS)   │  │  (Job progress)  │
   │  Persistent docs │  │  Real-time bar   │
   └──────────────────┘  └──────────────────┘
              │
              ▼
     Frontend live progress bar
     "Writing section 4 of 12: Market Analysis..."  ████░░░░ 33%
```

### Background Job System

```
POST /doc/<id>/edit  ──►  ThreadPoolExecutor (max 5 workers)
        │                          │
        ▼                          ▼ (background thread)
Returns job_id              run_async_generation()
   in < 1s                         │
        │              progress_callback() after each section
        │                          │
        ▼                          ▼
Frontend polls             Upstash Redis  ←─────────────┐
GET /job_status?job_id=X          │                     │
        │                   { state, current,      set_job_state()
        ▼                     total, section,       2hr TTL
  Live progress bar            started_at }
  429 if pool full
  "stuck" if > 10min
```

### Core Agents

| Agent | File | Responsibility |
|:---|:---|:---|
| **Orchestrator** | `doc_editor/agents/orchestrator.py` | Routes requests, manages batch loop, fires `progress_callback` |
| **Section Agent** | `doc_editor/agents/section_agent.py` | Content generation, style cloning, Mermaid diagrams, IEEE refs |
| **Formatting Agent** | `doc_editor/agents/formatting_agent.py` | IEEE/APA font compliance, heading structure |
| **Visual Agent** | `doc_editor/agents/visual_agent.py` | Flowcharts, diagrams |
| **Document Applyer** | `doc_editor/applyer.py` | Deterministic action executor on document state |
| **Redis Client** | `doc_editor/redis_client.py` | Upstash REST wrapper — job state with 2hr TTL |

### Action Schema (Structured LLM Output)

Repora instructs Gemini to return typed JSON — not prose:

```json
{
  "actions": [
    { "action": "update_style_font", "style_name": "Heading 1", "size_pt": 16, "bold": true, "font_name": "Times New Roman" },
    { "action": "insert_paragraph",  "section_id": "intro", "new_text": "Quantum computing represents...", "style_type": "text" },
    { "action": "replace_text_globally", "old_text": "[DATE]", "new_text": "July 2026" }
  ],
  "suggestions": ["Add a literature review", "Include SWOT analysis"]
}
```

---

## 🚀 Features

| Feature | Description |
|:---|:---|
| 🤖 **True Agentic Workflow** | Multi-step orchestration, not single-prompt generation |
| 📋 **Intelligent Outline Planning** | Gemini plans a full TOC before writing a single word |
| 🔁 **Section-by-Section Generation** | Prevents hallucination, stays within token limits |
| 📡 **Live Progress Bar** | Upstash Redis streams section progress to the browser in real time |
| 🏊 **Thread Pool (max 5)** | Concurrent report limit with 429 guard — no runaway threads |
| ⏱️ **Stuck Job Detection** | Auto-detects stalled jobs (>10 min) and shows retry message |
| 🔄 **Exponential Backoff** | Gemini retries at 2s → 4s → 8s; 429s scale to 15s → 30s → 45s |
| 🎓 **Academic Standards** | Auto-enforces IEEE (Times New Roman 12pt body, 16pt headings) |
| 🖼️ **Vision LLM Support** | Upload a rubric image; Repora parses structure automatically |
| 📊 **Auto Visuals** | Mermaid diagrams + markdown tables generated inline |
| 🌐 **Reference Style Cloning** | Upload a reference doc; Repora clones its tone and depth |
| ☁️ **GCS Persistent Storage** | All documents stored in Google Cloud Storage — survives redeploys |
| 🔐 **Firebase Auth** | Firebase token verification on all protected routes |
| 🩺 **Smart Health Check** | `/health` pings Redis + verifies Gemini key, returns 503 if degraded |
| 🛡️ **Input Validation** | 4000-char limit + prompt injection guard on all instructions |
| 📦 **Export** | Fully formatted PDF / DOCX output, ready to submit |

---

## ⚙️ Setup

### Prerequisites

- Python 3.10+
- [Google Gemini API Key](https://makersuite.google.com/app/apikey)
- Google Cloud project with a GCS bucket
- Firebase project (for auth)
- [Upstash Redis](https://upstash.com) account (free tier works)

### 1. Clone & Install

```bash
git clone https://github.com/SufyanChamadia/Repora.git
cd Repora
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Fill in `.env`:

```env
# Core
GEMINI_API_KEY=your_gemini_api_key_here
FLASK_SECRET_KEY=change_this_to_a_random_secret
ALLOWED_ORIGIN=*

# Google Cloud Storage (persistent document storage)
GCS_BUCKET_NAME=your-gcs-bucket-name

# Upstash Redis (background job progress tracking)
UPSTASH_REDIS_REST_URL=https://your-db.upstash.io
UPSTASH_REDIS_REST_TOKEN=your_upstash_token_here

# OnlyOffice (optional, for in-browser editing)
ONLYOFFICE_API_URL=https://onlyoffice.briefdeck.tech/web-apps/apps/api/documents/api.js
ONLYOFFICE_SECRET=your_random_secret_here

# Local dev bypass (skips Firebase auth)
# LOCAL_DEV=true
```

### 3. Run

```bash
python wsgi.py
# → http://localhost:5002
```

---

## 🐳 Docker

```bash
docker build -t repora .
docker run -p 8080:8080 --env-file .env repora
```

---

## ☁️ Google Cloud Run

```bash
gcloud run deploy repora \
  --source . \
  --platform managed \
  --region us-central1 \
  --set-env-vars GEMINI_API_KEY=...,GCS_BUCKET_NAME=...,UPSTASH_REDIS_REST_URL=...,UPSTASH_REDIS_REST_TOKEN=...
```

---

## 📂 Project Structure

```
Repora/
├── app.py                          # Flask app factory + /health endpoint
├── wsgi.py                         # WSGI entry point
├── requirements.txt
├── Dockerfile                      # gthread workers, LibreOffice, Cloud Run ready
├── Procfile                        # 2 workers × 4 threads
│
├── doc_editor/
│   ├── agents/
│   │   ├── orchestrator.py         # ★ Central workflow orchestrator + progress_callback
│   │   ├── section_agent.py        # Content generation specialist
│   │   ├── formatting_agent.py     # Layout & style compliance
│   │   └── visual_agent.py         # Diagram & visual generator
│   │
│   ├── redis_client.py             # ★ Upstash REST wrapper (set/get job state, 2hr TTL)
│   ├── applyer.py                  # Atomic document action executor
│   ├── llm.py                      # Gemini API — exponential backoff, structured output
│   ├── gcs_utils.py                # Google Cloud Storage client
│   ├── storage.py                  # StorageProvider abstraction (Local / GCS / Firestore)
│   ├── parsers.py                  # DOCX parsing
│   ├── routes.py                   # Flask API — ThreadPoolExecutor, input validation
│   ├── auth.py                     # Firebase token verification
│   └── models.py                   # Pydantic data models
│
└── static/                         # Frontend (HTML/CSS/JS)
    ├── index1.html                 # ★ Editor UI with live progress bar
    ├── app.js                      # ★ Polling, job_id tracking, 429/stuck handlers
    └── dashboard.html
```

---

## 🔌 API Reference

### `POST /doc/<doc_id>/edit`

Submit an edit instruction. For batch ("full report") requests, returns immediately with a `job_id`.

**Request:**
```json
{ "instruction": "Generate a comprehensive report on AI in Healthcare", "context": null }
```

**Response (single edit — synchronous):**
```json
{ "status": "ok", "actions": [...], "suggestions": [...] }
```

**Response (batch — async, 202):**
```json
{ "status": "processing", "job_id": "job_abc123_f4e2a1b0" }
```

---

### `GET /doc/<doc_id>/job_status?job_id=<job_id>`

Poll for background job progress.

**Response (in progress):**
```json
{ "state": "processing", "current": 4, "total": 12, "section": "Market Analysis", "started_at": 1722163200 }
```

**Response (complete):**
```json
{ "state": "completed", "result": { "status": "ok", "docx_download_url": "..." } }
```

**Response (stuck > 10 min):**
```json
{ "state": "stuck", "message": "Generation stalled after 11 minutes. Please retry.", "elapsed_seconds": 680 }
```

---

### `GET /health`

Returns `200 OK` if all services are healthy, `503` if degraded.

```json
{
  "status": "ok",
  "timestamp": 1722163200,
  "services": {
    "redis": "ok",
    "gemini_key": "ok"
  }
}
```

---

## 🧪 Testing

```bash
pytest tests/
python test_generation.py
python test_server.py
```

---

## 🗺️ Roadmap

- [ ] API versioning (`/api/v1/`)
- [ ] Per-user rate limiting (Flask-Limiter)
- [ ] Multi-format export (LaTeX, Markdown)
- [ ] Extensible agent plugin registry
- [ ] Citation database integration (CrossRef, Semantic Scholar)
- [ ] Real-time collaborative editing

---

## 🤝 Contributing

1. Fork the repo
2. `git checkout -b feature/AmazingFeature`
3. `git commit -m 'Add AmazingFeature'`
4. `git push origin feature/AmazingFeature`
5. Open a Pull Request

---

## 📜 License

MIT License — see [`LICENSE`](LICENSE).

---

## 👤 Author

**Sufyan Chamadia**

[![GitHub](https://img.shields.io/badge/GitHub-SufyanChamadia-181717?style=flat&logo=github)](https://github.com/SufyanChamadia)

---

<div align="center">

**Built with ❤️ using Google Gemini · Flask · Upstash Redis · Google Cloud Storage**

*Repora — Because writing reports shouldn\'t feel like writing a report.*

</div>
