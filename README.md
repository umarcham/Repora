# Repora — AI-Powered Document & Report Generator

<div align="center">

![Repora Banner](https://img.shields.io/badge/Repora-Agentic%20AI-6C63FF?style=for-the-badge&logo=google&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=for-the-badge&logo=flask&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-API-4285F4?style=for-the-badge&logo=google&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)

**An agentic AI system that autonomously plans, writes, formats, and exports full professional reports — not a chatbot, but a workflow engine.**

[🚀 Live Demo](#) · [📖 Architecture](#-architecture) · [⚙️ Setup](#%EF%B8%8F-setup) · [🤝 Contributing](#-contributing)

</div>

---

## ✨ What is Repora?

Repora is a **multi-agent document generation system** powered by Google Gemini. Unlike a chatbot that hands you raw text, Repora operates as an autonomous workflow:

1. 🧠 **Plans** a full report outline from your single instruction
2. 📝 **Writes** each section independently with deep context awareness
3. 🎨 **Formats** content to academic standards (IEEE, APA) with correct font sizes, headings, and styles
4. 📊 **Generates** Mermaid diagrams, markdown tables, and visual anchors automatically
5. 📄 **Exports** a fully structured, styled Word document or PDF

> **Tell it:** *"Generate a comprehensive market report on Quantum Computing"*
> **It delivers:** A structured, 10–50 page report — complete with Abstract, Introduction, Methodology, Findings, Diagrams, References, and Appendices.

---

## 🏗️ Architecture

Repora follows a **modular agentic architecture** — not a chatbot, but a production-grade document workflow engine.

```
User Instruction
      │
      ▼
┌─────────────────────────────────────────────┐
│              Orchestrator                   │
│  • Routes to the correct specialized agent  │
│  • Plans the full outline                   │
│  • Loops section-by-section for batch gen   │
└───────┬─────────────┬───────────────┬───────┘
        │             │               │
        ▼             ▼               ▼
 ┌────────────┐ ┌───────────┐ ┌─────────────┐
 │  Section   │ │Formatting │ │   Visual    │
 │   Agent    │ │   Agent   │ │   Agent     │
 │ (Content)  │ │(IEEE/APA) │ │ (Diagrams)  │
 └──────┬─────┘ └─────┬─────┘ └──────┬──────┘
        │             │               │
        └──────────────┴───────────────┘
                       │
                       ▼
             ┌──────────────────┐
             │  Google Gemini   │  ← Returns structured JSON Actions
             └──────────────────┘
                       │
                       ▼
             ┌──────────────────┐
             │ Document Applyer │  ← Executes actions on document model
             └──────────────────┘
                       │
                       ▼
             ┌──────────────────┐
             │  Session Storage │  ← Feeds updated state to next agent
             └──────────────────┘
                       │
                       ▼
              📄 Final Report (PDF / DOCX)
```

### Core Agents

| Agent | File | Responsibility |
|:---|:---|:---|
| **Orchestrator** | `doc_editor/agents/orchestrator.py` | Central brain — routes requests, manages batch generation loops |
| **Section Agent** | `doc_editor/agents/section_agent.py` | Deep content generation with style cloning, tables, Mermaid diagrams |
| **Formatting Agent** | `doc_editor/agents/formatting_agent.py` | IEEE/APA font compliance, heading structure, paragraph styling |
| **Visual Agent** | `doc_editor/agents/visual_agent.py` | Diagram generation, flowcharts, and structural visuals |
| **Document Applyer** | `doc_editor/applyer.py` | Deterministic action executor — applies JSON actions to document state |

### Action Schema (Structured LLM Output)

Repora does **not** use raw LLM text. Every agent instructs Gemini to return structured JSON:

```json
{
  "actions": [
    {
      "action": "update_style_font",
      "style_name": "Heading 1",
      "size_pt": 16,
      "bold": true,
      "font_name": "Times New Roman"
    },
    {
      "action": "insert_paragraph",
      "section_id": "intro",
      "new_text": "Quantum computing represents a paradigm shift...",
      "style_type": "text"
    },
    {
      "action": "replace_text_globally",
      "old_text": "[DATE]",
      "new_text": "July 2026"
    }
  ],
  "suggestions": [
    "Add a literature review section",
    "Include a SWOT analysis"
  ]
}
```

---

## 🚀 Features

| Feature | Description |
|:---|:---|
| 🤖 **True Agentic Workflow** | Multi-step orchestration, not single-prompt generation |
| 📋 **Intelligent Outline Planning** | Gemini plans a full table of contents before writing a single word |
| 🔁 **Section-by-Section Generation** | Prevents hallucination and token limit issues |
| 🎓 **Academic Standard Compliance** | Auto-enforces IEEE formatting (Times New Roman, 12pt body, 16pt headings) |
| 🖼️ **Vision LLM Support** | Upload an image of instructions/rubric; Repora parses it automatically |
| 📊 **Auto Visuals** | Generates Mermaid diagrams and markdown tables within the document body |
| 🌐 **Reference Style Cloning** | Upload a reference document; Repora clones its tone and depth |
| ☁️ **Cloud-Ready** | Dockerfile + Procfile included for Google Cloud Run / Heroku |
| 🔐 **Firebase Auth** | User authentication with Firebase Admin SDK |
| 📦 **Export** | Fully formatted PDF / DOCX output, ready to submit |

---

## ⚙️ Setup

### Prerequisites

- Python 3.10+
- A [Google Gemini API Key](https://makersuite.google.com/app/apikey)
- Firebase project *(optional, for authentication)*
- Google Cloud Storage bucket *(optional, for file storage)*

### 1. Clone the Repository

```bash
git clone https://github.com/SufyanChamadia/Repora.git
cd Repora
```

### 2. Create a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

```bash
cp .env.example .env
```

Open `.env` and fill in your credentials:

```env
GEMINI_API_KEY=your_gemini_api_key_here
FIREBASE_CREDENTIALS=path/to/your/firebase-adminsdk.json
GCS_BUCKET_NAME=your_gcs_bucket_name
SECRET_KEY=your_flask_secret_key
```

### 5. Run the Development Server

```bash
python wsgi.py
```

The app will be available at **http://localhost:5000**.

---

## 🐳 Docker Deployment

```bash
# Build the image
docker build -t repora .

# Run the container
docker run -p 5000:5000 --env-file .env repora
```

---

## ☁️ Google Cloud Run Deployment

```bash
gcloud run deploy repora \
  --source . \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated
```

---

## 📂 Project Structure

```
Repora/
├── app.py                      # Flask app factory
├── wsgi.py                     # WSGI entry point
├── requirements.txt            # Python dependencies
├── Dockerfile                  # Docker configuration
├── Procfile                    # Heroku/Cloud Run process file
│
├── doc_editor/                 # ★ Core agentic engine
│   ├── agents/
│   │   ├── orchestrator.py     # Central workflow orchestrator
│   │   ├── section_agent.py    # Content generation specialist
│   │   ├── formatting_agent.py # Layout & style compliance
│   │   └── visual_agent.py     # Diagram & visual generator
│   │
│   ├── applyer.py              # Document action executor
│   ├── llm.py                  # Gemini API integration & structured output
│   ├── parsers.py              # Document parsing utilities
│   ├── storage.py              # Session & document storage
│   ├── pdf_gen.py              # PDF export
│   ├── models.py               # Pydantic data models
│   ├── routes.py               # Flask API routes
│   └── templates/              # HTML templates
│
├── static/                     # Frontend assets (CSS, JS)
├── data/                       # Data directory
└── tests/                      # Test suite
```

---

## 🔌 API Reference

### `POST /edit_document`

Main endpoint for document editing and generation.

**Request Body:**
```json
{
  "doc_id": "your_document_id",
  "instruction": "Generate a full report on renewable energy",
  "context_pid": null
}
```

**Response:**
```json
{
  "actions": [
    { "action": "insert_paragraph", "new_text": "...", "style_type": "h1" }
  ],
  "suggestions": ["Consider adding a SWOT analysis"]
}
```

For full examples with `curl`, see [`curl_examples.md`](curl_examples.md).

---

## 🧪 Testing

```bash
# Run the full test suite
pytest tests/

# Test report generation end-to-end
python test_generation.py

# Test server connectivity
python test_server.py
```

---

## 🗺️ Roadmap

- [ ] Real-time collaborative editing
- [ ] Multi-format export (LaTeX, Markdown, HTML)
- [ ] Extensible agent plugin registry
- [ ] LangGraph integration option
- [ ] Citation database integration (CrossRef, Semantic Scholar)
- [ ] Live document preview in browser

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. **Fork** the repository
2. Create your feature branch: `git checkout -b feature/AmazingFeature`
3. Commit your changes: `git commit -m 'Add some AmazingFeature'`
4. Push to the branch: `git push origin feature/AmazingFeature`
5. Open a **Pull Request**

---

## 📜 License

This project is licensed under the **MIT License**. See [`LICENSE`](LICENSE) for details.

---

## 👤 Author

**Sufyan Chamadia**

[![GitHub](https://img.shields.io/badge/GitHub-SufyanChamadia-181717?style=flat&logo=github)](https://github.com/SufyanChamadia)

---

<div align="center">

**Built with ❤️ using Google Gemini · Flask · Python**

*Repora — Because writing reports shouldn't feel like writing a report.*

</div>
