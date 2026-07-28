# Repora — Architecture Deep Dive

> A detailed breakdown of how the Repora agentic document generation system works under the hood.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Agent Workflow](#2-agent-workflow)
3. [Background Job System](#3-background-job-system)
4. [Document Action Schema](#4-document-action-schema)
5. [Storage Architecture](#5-storage-architecture)
6. [LLM Layer](#6-llm-layer)
7. [Authentication](#7-authentication)
8. [Deployment Architecture](#8-deployment-architecture)
9. [Data Flow — Full Request Lifecycle](#9-data-flow--full-request-lifecycle)
10. [Production Safeguards](#10-production-safeguards)

---

## 1. System Overview

Repora is **not a chatbot**. It is an agentic AI system — a pipeline of specialized agents that autonomously decompose, plan, execute, and verify a complex document generation task.

```
┌──────────────────────────────────────────────────────────────────────────┐
│                           REPORA SYSTEM                                  │
│                                                                          │
│   User ──► Frontend ──► Flask API ──► ThreadPoolExecutor                │
│                            │                    │                        │
│                            ◄── job_id ◄──────────┘                      │
│                            │                                             │
│    Frontend polls ──► /job_status ──► Upstash Redis                    │
│                                            │                             │
│    Background Thread ──────────────────────┘                            │
│         │                                                                │
│         ├── Orchestrator (plan)                                          │
│         ├── Section Agent × N (generate)                                │
│         ├── Formatting Agent (style)                                     │
│         ├── Document Applyer (execute)                                   │
│         └── GCS Storage (persist)                                        │
└──────────────────────────────────────────────────────────────────────────┘
```

### Key Design Principles

| Principle | Implementation |
|:---|:---|
| **Structured output** | Gemini returns typed JSON actions, not prose |
| **Atomic execution** | `Applyer` executes each action independently — failures are isolated |
| **Progressive delivery** | Progress is pushed to Redis after every section |
| **Cloud-first storage** | GCS for documents, Upstash Redis for ephemeral job state |
| **Resilient LLM calls** | Exponential backoff (2s→4s→8s) with 429-aware retry |

---

## 2. Agent Workflow

### Routing Decision (Orchestrator)

Every user instruction hits the Orchestrator first:

```python
# doc_editor/agents/orchestrator.py
def route_request(doc_id, instruction, full_structure, context_pid=None, progress_callback=None):

    lower_inst = instruction.lower()

    batch_keywords = ["full report", "generate a comprehensive", "create a full", ...]
    if any(kw in lower_inst for kw in batch_keywords):
        return handle_batch_generation(...)   # → Async pipeline

    format_keywords = ["font", "heading", "ieee", "apa", "modern", ...]
    if any(kw in lower_inst for kw in format_keywords):
        return handle_formatting(...)         # → Formatting Agent

    if "diagram" in lower_inst or "mermaid" in lower_inst:
        return handle_visuals(...)            # → Visual Agent

    return handle_section(...)               # → Section Agent (default)
```

### Batch Generation Pipeline

For full-report requests, the Orchestrator runs a multi-step autonomous loop:

```
Step 1: plan_outline()
        ┌─────────────────────────────────────────┐
        │  Gemini prompt:                         │
        │  "Plan a 12-section outline for a       │
        │   research paper on Quantum Computing.  │
        │   Format: return JSON list of titles."  │
        └─────────────────────────────────────────┘
                          │
                          ▼
        ["Abstract", "Introduction", "Background",
         "Methodology", "Results", "Discussion",
         "Market Analysis", "Case Studies",
         "Limitations", "Future Work",
         "Conclusion", "References"]

Step 2: For each section_title in outline:
        ├── progress_callback(idx, total, section_title)   → Redis
        ├── handle_section(instruction=f"Write '{title}'")  → Gemini
        ├── collect actions[]
        └── apply_actions(structure) → update local state

Step 3: apply_actions(all_actions) → GCS → save_revision()
```

### Agent Specializations

#### Section Agent (`section_agent.py`)
- Generates content for a single named section
- Clones reference document's depth and tone
- Injects inline Mermaid diagrams when content calls for it
- Outputs IEEE-style references when citation mode is active
- Calls `plan_outline()` for batch mode outline generation

#### Formatting Agent (`formatting_agent.py`)
- Applies document-wide style changes
- Enforces IEEE: Times New Roman, 12pt body, 16/14pt headings
- Converts paragraph styles (h1 → h2, text → list_item, etc.)

#### Visual Agent (`visual_agent.py`)
- Detects where a diagram would add value
- Generates Mermaid flowchart / sequence diagram syntax
- Inserts as a code block in a dedicated paragraph

---

## 3. Background Job System

### Why a Background System?

Full report generation takes 60–120 seconds (12 sections × ~8s Gemini call + backoff). Synchronous HTTP would time out on Cloud Run (60s default). The background system solves this:

```
POST /doc/<id>/edit
      │
      ├── is_batch? Yes
      │       │
      │       ├── Check thread pool capacity (max 5)
      │       │   └── If full → 429 Too Many Requests
      │       │
      │       ├── Generate job_id = "job_{doc_id}_{uuid8}"
      │       ├── executor.submit(run_async_generation, ..., job_id)
      │       └── Return {"status":"processing","job_id":"job_abc_xyz"} ← 202
      │
      └── is_batch? No → synchronous → return result immediately
```

### Thread Pool

```python
# module-level — created once at import time
_generation_executor = ThreadPoolExecutor(
    max_workers=5,                    # hard cap: 5 simultaneous reports
    thread_name_prefix="repora_gen"   # visible in thread dumps
)
```

Workers are shared across all gunicorn threads within a single process. With `--workers 2`, each worker has its own pool (max 10 total across the server).

### Job State Machine

```
          ┌──────────┐
          │ SUBMITTED│  (job_id generated, thread submitted)
          └────┬─────┘
               │ thread starts
               ▼
          ┌──────────────────────────────────────────┐
          │ PROCESSING                                │
          │ { state, current, total, section,         │
          │   started_at }                            │
          │  → updated in Redis after each section    │
          └─────┬──────────────────┬─────────────────┘
                │ success          │ exception
                ▼                  ▼
          ┌──────────┐       ┌──────────┐
          │ COMPLETED│       │  ERROR   │
          └────┬─────┘       └──────────┘
               │
               │ > 10 min without COMPLETED
               ▼
          ┌──────────┐
          │  STUCK   │  (detected at poll time by /job_status)
          └──────────┘
```

### Redis Key Design

```
Key:    job:{job_id}          e.g. "job:job_1722163200_abc123"
TTL:    7200 seconds (2 hours)
Value:  JSON string

Processing:
{
  "state": "processing",
  "current": 4,
  "total": 12,
  "section": "Market Analysis",
  "started_at": 1722163200
}

Completed:
{
  "state": "completed",
  "result": {
    "status": "ok",
    "docx_download_url": "/doc/1722163200/download/3",
    "preview_html_url": "/doc/1722163200/structure",
    "actions": [...],
    "changes": [...]
  }
}
```

### Frontend Polling

```javascript
// static/app.js
async function pollJobStatus(jobId) {
    // Show progress bar
    const interval = setInterval(async () => {
        const status = await fetch(`/doc/${docId}/job_status?job_id=${jobId}`);

        if (status.state === "processing") {
            // Update bar: "Writing section 4 of 12: Market Analysis..."  ████░░ 33%
        } else if (status.state === "completed") {
            clearInterval(interval);
            handleEditSuccess(status.result);
        } else if (status.state === "stuck") {
            // "Generation stalled after 11 minutes. Please retry."
            clearInterval(interval);
        } else if (status.state === "error") {
            clearInterval(interval);
            showError(status.message);
        }
    }, 2500);  // poll every 2.5 seconds
}
```

---

## 4. Document Action Schema

Repora defines a strict vocabulary of document mutations. Gemini is constrained to return only these action types — no free-form text output.

### Action Types

| Action | Effect |
|:---|:---|
| `insert_paragraph` | Inserts a new paragraph with content + style |
| `replace_paragraph` | Replaces an existing paragraph by ID |
| `replace_text_globally` | Find-and-replace across entire document |
| `update_paragraph_style` | Changes style type (text→h1, list_item, etc.) |
| `update_style_font` | Changes font name/size/weight for a named style |
| `noop` | No-op, returned on failure/clarification needed |

### JSON Contract

```json
{
  "actions": [
    {
      "action": "update_style_font",
      "style_name": "Normal",
      "size_pt": 12,
      "bold": false,
      "font_name": "Times New Roman"
    },
    {
      "action": "insert_paragraph",
      "section_id": "s1",
      "new_text": "Quantum computing leverages superposition...",
      "style_type": "text"
    },
    {
      "action": "replace_text_globally",
      "old_text": "[COMPANY NAME]",
      "new_text": "Acme Corp"
    }
  ],
  "suggestions": [
    "Consider adding a SWOT analysis",
    "Include recent IEEE citations from 2023–2024"
  ]
}
```

### JSON Extraction Resilience (`llm.py → extract_json()`)

Gemini occasionally wraps output in markdown fences or adds commentary. The extraction pipeline has 4 fallback strategies:

```
Strategy 1: Full JSON block extraction (balanced brace matching)
     ↓ fail
Strategy 2: Array extraction (balanced bracket matching)
     ↓ fail
Strategy 3: Slice from first { to last }
     ↓ fail
Strategy 4: Brute-force regex segment extraction (finds any valid {action:...} fragment)
     ↓ fail
Exception: ValueError("No valid JSON structure found")
```

---

## 5. Storage Architecture

### Provider Abstraction

```python
class StorageProvider(ABC):
    def create_document(...)
    def get_structure(...)
    def save_revision(...)
    def get_metadata(...)
    def list_documents(...)
    def delete_document(...)
    def get_or_create_user(...)
    def deduct_credits(...)
```

### Provider Selection (Runtime)

```python
def get_provider():
    bucket = os.environ.get("GCS_BUCKET_NAME")

    if bucket and USE_FIRESTORE:
        return FirestoreStorageProvider(bucket)   # Firestore + GCS

    if bucket:
        return GCSStorageProvider(bucket)          # GCS only ← Production

    return LocalStorageProvider()                  # Local disk ← Dev only
```

### GCS Sync Strategy

`GCSStorageProvider` extends `LocalStorageProvider` — it writes locally first, then syncs to GCS:

```
create_document() → local write → sync_to_gcs()
save_revision()   → local write → sync_to_gcs()
get_structure()   → sync_from_gcs() → local read
list_documents()  → GCS list prefixes → download metadata → local list
```

### Document Structure in GCS

```
gs://your-bucket/
└── {doc_id}/                        e.g. "1722163200123/"
    ├── original.docx                Original uploaded file
    ├── structure.json               Parsed paragraph tree
    ├── metadata.json                Topic, tone, length, user_id
    ├── reference.txt                Reference text (optional)
    ├── style_reference.json         Style clone data (optional)
    └── revisions/
        ├── 0.docx                   Original
        ├── 1.docx                   After first edit
        └── 2.docx                   After second edit ...
```

---

## 6. LLM Layer

### Gemini API Integration (`llm.py`)

```
get_edit_actions(instruction, structure)
       │
       ├── Build system_prompt (action schema rules)
       ├── Build prompt (instruction + doc context JSON)
       │
       └── Retry loop (max 3):
               │
               ├── time.sleep(2 ** (attempt+1))    ← exponential backoff
               ├── POST to Gemini generateContent API
               │
               ├── 429?  → sleep(15 × attempt), continue
               ├── 5xx?  → retry
               │
               ├── extract_json(raw_text)          ← 4-strategy fallback
               ├── repair_and_validate(actions)    ← normalize field names
               └── return {"actions": [...], "suggestions": [...]}
```

### Retry Schedule

| Attempt | Wait before | 429 penalty |
|:---|:---|:---|
| 1st | 2s | +15s |
| 2nd | 4s | +30s |
| 3rd | 8s | +45s |

### Vision API (`get_vision_analysis`)

Separate function for rubric image parsing — sends `inlineData` (base64) alongside a prompt to Gemini Vision. Used when user uploads a `.png`/`.jpg` as a reference document.

---

## 7. Authentication

### Firebase Token Flow

```
Client                     Flask                         Firebase
  │                           │                              │
  │── Bearer <id_token> ──►  │                              │
  │                           │── verify_id_token() ──────► │
  │                           │                   ◄── decoded_token ──│
  │                           │  request.user = decoded_token
  │                           │── route handler runs ──────►│
  │ ◄── response ─────────────│
```

### Local Development Bypass

```bash
LOCAL_DEV=true  # in .env
```

When set, `verify_token` decorator injects a fake `request.user` and skips Firebase — no credentials needed locally.

---

## 8. Deployment Architecture

### Cloud Run (Recommended)

```
Internet
    │
    ▼
Cloud Run (auto-scaling, min 0)
    │
    ├── gunicorn --workers 2 --threads 4 --worker-class gthread
    │       │
    │       ├── Worker 1: 4 gthreads
    │       │     └── ThreadPoolExecutor(max_workers=5)
    │       └── Worker 2: 4 gthreads
    │             └── ThreadPoolExecutor(max_workers=5)
    │
    ├── Google Cloud Storage (persistent documents)
    ├── Upstash Redis (job progress state)
    ├── Firebase Auth (token verification)
    └── Gemini API (LLM inference)
```

### Docker Image Layers

```dockerfile
FROM python:3.10-slim
RUN apt-get install libreoffice default-jre   # PDF export
COPY requirements.txt && pip install          # Python deps
COPY . /app
CMD gunicorn --workers 2 --threads 4 --worker-class gthread --timeout 120 app:app
```

LibreOffice is required for `.docx` → `.pdf` conversion via `pdf_gen.py`.

### Health Check

`GET /health` is called by Cloud Run load balancer every 30s:

```json
{ "status": "ok", "services": { "redis": "ok", "gemini_key": "ok" } }
```

Returns `503` if Redis is unreachable or `GEMINI_API_KEY` is missing → Cloud Run stops routing traffic to that instance.

---

## 9. Data Flow — Full Request Lifecycle

### Full Report Generation (end-to-end)

```
1.  User clicks "Generate Report"
         │
2.  Frontend: POST /doc/1722.../edit
              { "instruction": "Create a comprehensive report on AI in Healthcare" }
         │
3.  routes.py:
         ├── verify_token (Firebase)
         ├── validate instruction (len ≤ 4000, no injection)
         ├── deduct_credits(2)
         ├── detect batch keyword → is_batch = True
         ├── check pool capacity (< 5 workers)
         ├── generate job_id
         ├── executor.submit(run_async_generation, ..., job_id)
         └── return 202 { "job_id": "job_1722_abc" }
         │
4.  Frontend receives job_id → shows progress bar → starts polling every 2.5s
         │
5.  Background Thread (run_async_generation):
         │
         ├── Redis: SET { state:"processing", current:0, total:0, section:"Planning..." }
         │
         ├── orchestrator.route_request(progress_callback=on_progress)
         │       │
         │       ├── plan_outline() → Gemini → ["Abstract","Intro","Methodology"...]
         │       │
         │       ├── Section 1/12: "Abstract"
         │       │     ├── on_progress(0, 12, "Abstract") → Redis SET
         │       │     ├── handle_section() → Gemini (2s backoff)
         │       │     └── actions collected
         │       │
         │       ├── Section 2/12: "Introduction"
         │       │     ├── on_progress(1, 12, "Introduction") → Redis SET
         │       │     └── ...
         │       │
         │       └── ... repeat for all 12 sections
         │
         ├── apply_actions(all_actions) → build final document
         ├── save_revision() → GCS upload
         └── Redis: SET { state:"completed", result:{ download_url, ... } }
         │
6.  Frontend poll detects "completed"
         ├── Fill progress bar to 100%
         ├── Show "✅ Report ready!" for 2s
         └── handleEditSuccess() → render preview + download button
```

---

## 10. Production Safeguards

| Safeguard | Implementation | Protection |
|:---|:---|:---|
| **Thread pool cap** | `ThreadPoolExecutor(max_workers=5)` | Prevents OOM from concurrent generations |
| **429 guard** | Check pool queue before submit | Clean error to user instead of silent queue |
| **Stuck job detection** | `started_at` + 10-min check in `/job_status` | Surfaces server crash to user |
| **Job TTL** | 2-hour Redis expiry | No stale job state accumulation |
| **Exponential backoff** | 2s, 4s, 8s on Gemini failures | Graceful rate limit handling |
| **Input validation** | 4000-char limit, injection pattern guard | Prevents prompt abuse + cost explosion |
| **Credit deduction** | Before every AI call | Billing enforcement |
| **Health check → 503** | Redis + API key verified | Cloud Run stops sending traffic on degradation |
| **Structured logging** | `logger.info/warning/error` everywhere | Cloud Logging filter + alerting |
| **GCS storage** | Cloud-persistent, survives redeploys | No document loss on container restart |
| **Firebase auth** | Token verification on all routes | No unauthorized access |
