# Repora — Architecture Diagrams

## 1. High-Level System Architecture

```mermaid
graph TB
    subgraph CLIENT["🌐 Client Layer"]
        BROWSER["Browser\n(index1.html + app.js)"]
    end

    subgraph API["⚡ Flask API Layer\n(Cloud Run · 2 workers × 4 gthreads)"]
        ROUTES["routes.py\nInput Validation · Auth Guard\nRate Guard (429)"]
        HEALTH["/health\nRedis + Key Check → 503"]
        EXEC["ThreadPoolExecutor\nmax 5 workers"]
    end

    subgraph AGENTS["🤖 Agentic Workflow Engine"]
        ORCH["Orchestrator\nIntent Router\nContext Enricher"]
        SEC["Section Agent\nContent · Citations\nMermaid Diagrams"]
        FMT["Formatting Agent\nIEEE · APA · Fonts"]
        VIS["Visual Agent\nFlowcharts · Tables"]
        APPLY["Document Applyer\nAtomic Action Executor"]
    end

    subgraph LLM["🧠 LLM Layer"]
        GEMINI["Google Gemini API\nStructured JSON Output\nExp Backoff 2s→4s→8s"]
    end

    subgraph STORAGE["💾 Persistence Layer"]
        GCS["Google Cloud Storage\nDOCX · Revisions\nMetadata · Structure"]
        REDIS["Upstash Redis\nJob Progress State\n2hr TTL"]
        FIREBASE["Firebase Auth\nToken Verification"]
    end

    BROWSER -->|"POST /edit\nBearer token"| ROUTES
    BROWSER -->|"GET /job_status?job_id=..."| ROUTES
    ROUTES --> FIREBASE
    ROUTES --> EXEC
    EXEC -->|"daemon thread"| ORCH
    ORCH --> SEC
    ORCH --> FMT
    ORCH --> VIS
    SEC --> GEMINI
    FMT --> GEMINI
    VIS --> GEMINI
    GEMINI -->|"JSON actions"| APPLY
    APPLY --> GCS
    ORCH -->|"progress_callback()"| REDIS
    REDIS -->|"polling every 2.5s"| BROWSER
    ROUTES -->|"202 + job_id"| BROWSER
    EXEC -->|"429 if pool full"| BROWSER

    classDef client fill:#6C63FF,color:#fff,stroke:none
    classDef api fill:#1e1e2e,color:#cdd6f4,stroke:#6C63FF,stroke-width:2px
    classDef agents fill:#1a1a2e,color:#cdd6f4,stroke:#a78bfa,stroke-width:2px
    classDef llm fill:#0f3460,color:#e0e0ff,stroke:#4fc3f7,stroke-width:2px
    classDef storage fill:#0d1b2a,color:#cdd6f4,stroke:#22c55e,stroke-width:2px

    class BROWSER client
    class ROUTES,HEALTH,EXEC api
    class ORCH,SEC,FMT,VIS,APPLY agents
    class GEMINI llm
    class GCS,REDIS,FIREBASE storage
```

---

## 2. Agent Orchestration Flow

```mermaid
flowchart TD
    START(["👤 User Instruction"])

    ENRICH["🔧 Context Enrichment\nInject topic · tone · length\nfrom document metadata"]

    DETECT{"🧭 Intent Detection"}

    BATCH["📋 BATCH\nFull Report Request"]
    SINGLE_FMT["🎨 FORMAT\nFont · Style · IEEE/APA"]
    SINGLE_VIS["📊 VISUAL\nDiagram · Chart · Graph"]
    SINGLE_SEC["✍️ SECTION\nSingle Edit / Rewrite"]

    OUTLINE["🗺️ plan_outline()\nGemini → JSON list of titles\n['Abstract','Intro','Methods'...]"]

    LOOP["🔁 For each section title\n(up to 20 sections)"]

    PROGRESS["📡 progress_callback()\ncurrent · total · title\n→ Upstash Redis SET"]

    GEN["🤖 handle_section()\n'Write {title} section'\n→ Gemini API call\n→ JSON actions"]

    COLLECT["📦 Collect actions[]"]

    FINAL_APPLY["⚙️ Document Applyer\nApply all actions atomically"]

    GCS_SAVE["☁️ save_revision()\nGCS upload · new rev_id"]

    DONE(["✅ Completed\nRedis: state=completed\nresult: { download_url }"])

    START --> ENRICH --> DETECT

    DETECT -->|"'full report'\n'create comprehensive'"| BATCH
    DETECT -->|"'font' 'ieee' 'apa'\n'heading' 'style'"| SINGLE_FMT
    DETECT -->|"'diagram' 'mermaid'\n'flowchart' 'chart'"| SINGLE_VIS
    DETECT -->|"default"| SINGLE_SEC

    BATCH --> OUTLINE --> LOOP
    LOOP --> PROGRESS --> GEN --> COLLECT
    COLLECT -->|"next section"| LOOP
    COLLECT -->|"all sections done"| FINAL_APPLY

    SINGLE_FMT --> FINAL_APPLY
    SINGLE_VIS --> FINAL_APPLY
    SINGLE_SEC --> FINAL_APPLY

    FINAL_APPLY --> GCS_SAVE --> DONE

    style START fill:#6C63FF,color:#fff,stroke:none,rx:20
    style DONE fill:#22c55e,color:#fff,stroke:none,rx:20
    style DETECT fill:#1e1e2e,color:#a78bfa,stroke:#6C63FF,stroke-width:2px
    style BATCH fill:#7c3aed,color:#fff,stroke:none
    style OUTLINE fill:#1a1a2e,color:#c4b5fd,stroke:#7c3aed
    style LOOP fill:#1a1a2e,color:#c4b5fd,stroke:#7c3aed
    style PROGRESS fill:#dc2626,color:#fff,stroke:none
    style GCS_SAVE fill:#0ea5e9,color:#fff,stroke:none
    style FINAL_APPLY fill:#0f766e,color:#fff,stroke:none
```

---

## 3. Background Job State Machine

```mermaid
stateDiagram-v2
    [*] --> Submitted : POST /edit\n(batch detected)

    Submitted --> Processing : ThreadPoolExecutor\naccepts job

    Submitted --> Rejected : Pool full\n(≥5 workers)\n→ HTTP 429

    Processing --> Processing : progress_callback()\nafter each section\n→ Redis SET

    Processing --> Completed : All sections done\nGCS saved\n→ Redis SET

    Processing --> Error : Exception raised\n→ Redis SET

    Processing --> Stuck : still Processing\nafter 10 minutes\n(detected at poll time)

    Completed --> [*] : Redis TTL 2hr
    Error --> [*] : Redis TTL 2hr
    Rejected --> [*]

    note right of Processing
        Redis key shape:
        {
          state: "processing",
          current: 4,
          total: 12,
          section: "Market Analysis",
          started_at: 1722163200
        }
    end note

    note right of Completed
        Redis key shape:
        {
          state: "completed",
          result: {
            docx_download_url: "...",
            preview_html_url: "..."
          }
        }
    end note
```

---

## 4. Full Request Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant Flask
    participant Firebase
    participant Executor as ThreadPoolExecutor
    participant Orchestrator
    participant Gemini
    participant Redis as Upstash Redis
    participant GCS

    User->>Browser: Click "Generate Report"
    Browser->>Flask: POST /doc/{id}/edit<br/>Bearer token + instruction

    Flask->>Firebase: verify_id_token()
    Firebase-->>Flask: decoded_token ✅

    Flask->>Flask: validate(instruction)<br/>len ≤ 4000, no injection
    Flask->>Flask: deduct_credits(2)
    Flask->>Flask: detect batch keywords → is_batch=True

    Flask->>Executor: submit(run_async_generation, job_id)
    Flask-->>Browser: 202 { job_id: "job_abc_xyz" }

    Browser->>Browser: Show progress bar
    loop Poll every 2.5s
        Browser->>Flask: GET /job_status?job_id=job_abc_xyz
        Flask->>Redis: GET job:job_abc_xyz
        Redis-->>Flask: { state, current, total, section }
        Flask-->>Browser: progress state
        Browser->>Browser: Update bar %
    end

    Note over Executor,GCS: Background Thread
    Executor->>Redis: SET { state:"processing", current:0, total:0 }
    Executor->>Orchestrator: route_request(progress_callback)
    Orchestrator->>Gemini: plan_outline()
    Gemini-->>Orchestrator: ["Abstract","Intro",...12 titles]

    loop For each section (12x)
        Orchestrator->>Redis: progress_callback(idx, 12, title)
        Orchestrator->>Gemini: handle_section("Write '{title}'")
        Note over Gemini: Exponential backoff<br/>2s → 4s → 8s on retry
        Gemini-->>Orchestrator: { actions: [...] }
    end

    Orchestrator->>GCS: save_revision(all_actions)
    GCS-->>Orchestrator: rev_id=3
    Orchestrator->>Redis: SET { state:"completed", result:{download_url} }

    Browser->>Flask: GET /job_status (next poll)
    Flask->>Redis: GET job:job_abc_xyz
    Redis-->>Flask: { state:"completed", result:{...} }
    Flask-->>Browser: completed ✅
    Browser->>Browser: Fill bar 100%<br/>Show download button
```

---

## 5. Storage Provider Architecture

```mermaid
graph LR
    subgraph ABSTRACT["StorageProvider (ABC)"]
        direction TB
        M1["create_document()"]
        M2["get_structure()"]
        M3["save_revision()"]
        M4["list_documents()"]
        M5["get_metadata()"]
        M6["deduct_credits()"]
    end

    subgraph LOCAL["LocalStorageProvider\n(Development)"]
        LD["data/{doc_id}/\n├── original.docx\n├── structure.json\n├── metadata.json\n└── revisions/\n    ├── 0.docx\n    └── 1.docx"]
    end

    subgraph GCS_PROV["GCSStorageProvider\n(Production ✅)"]
        direction TB
        SYNC["sync_to_gcs()\nsync_from_gcs()"]
        BUCKET["gs://your-bucket/\n{doc_id}/\n├── original.docx\n├── structure.json\n├── metadata.json\n└── revisions/"]
        SYNC --> BUCKET
    end

    subgraph FIRE["FirestoreStorageProvider\n(Enterprise)"]
        FS["Firestore\n+ GCS blobs"]
    end

    subgraph SELECTOR["get_provider()"]
        ENV{"GCS_BUCKET_NAME\nset in env?"}
        ENV_FS{"USE_FIRESTORE\n= true?"}
        ENV -->|No| LOCAL
        ENV -->|Yes| ENV_FS
        ENV_FS -->|No| GCS_PROV
        ENV_FS -->|Yes| FIRE
    end

    ABSTRACT -.->|extends| LOCAL
    LOCAL -.->|extends| GCS_PROV
    LOCAL -.->|extends| FIRE

    style ABSTRACT fill:#1e1e2e,color:#cdd6f4,stroke:#6C63FF,stroke-width:2px
    style LOCAL fill:#374151,color:#fff,stroke:#6b7280
    style GCS_PROV fill:#0c4a6e,color:#e0f2fe,stroke:#0ea5e9,stroke-width:2px
    style FIRE fill:#1a1a2e,color:#c4b5fd,stroke:#7c3aed
    style SELECTOR fill:#111827,color:#cdd6f4,stroke:#374151
```

---

## 6. LLM Retry & Resilience

```mermaid
flowchart TD
    CALL["📤 Gemini API Call\nPOST generateContent"]

    WAIT1["⏳ sleep(2s)\nAttempt 1"]
    WAIT2["⏳ sleep(4s)\nAttempt 2"]
    WAIT3["⏳ sleep(8s)\nAttempt 3"]

    R1{"HTTP\nResponse?"}
    R2{"HTTP\nResponse?"}
    R3{"HTTP\nResponse?"}

    P429_1["🔴 429\nsleep(15s)"]
    P429_2["🔴 429\nsleep(30s)"]
    P429_3["🔴 429\nsleep(45s)"]

    PARSE["🔍 extract_json()\n4-strategy fallback parser"]

    VALID{"Valid\nactions?"}
    NOOP["🔕 noop action\n'AI parsing failed'"]
    SUCCESS["✅ Return\n{ actions, suggestions }"]

    WAIT1 --> CALL --> R1
    R1 -->|"429"| P429_1 --> WAIT2
    R1 -->|"5xx / timeout"| WAIT2
    R1 -->|"200"| PARSE

    WAIT2 --> CALL --> R2
    R2 -->|"429"| P429_2 --> WAIT3
    R2 -->|"5xx / timeout"| WAIT3
    R2 -->|"200"| PARSE

    WAIT3 --> CALL --> R3
    R3 -->|"429"| P429_3 --> NOOP
    R3 -->|"5xx / timeout"| NOOP
    R3 -->|"200"| PARSE

    PARSE --> VALID
    VALID -->|"Yes"| SUCCESS
    VALID -->|"No (0 valid actions)"| WAIT2

    style SUCCESS fill:#22c55e,color:#fff,stroke:none
    style NOOP fill:#dc2626,color:#fff,stroke:none
    style CALL fill:#0f3460,color:#e0e0ff,stroke:#4fc3f7
    style PARSE fill:#1a1a2e,color:#c4b5fd,stroke:#7c3aed
    style P429_1 fill:#7f1d1d,color:#fca5a5,stroke:none
    style P429_2 fill:#7f1d1d,color:#fca5a5,stroke:none
    style P429_3 fill:#7f1d1d,color:#fca5a5,stroke:none
