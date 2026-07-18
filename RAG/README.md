# ⚖️ Maharashtra Local Law Navigator

A decoupled web application built on **Clean Architecture** patterns. It allows users to query, search, and navigate digitized municipal guidelines, acts, penalties, and authorities for different districts in Maharashtra (e.g., Pune, Mumbai, Thane, Nagpur, etc.) in English, Hindi, and Marathi.

---

## 🏛️ System Architecture Layout

The application separates concerns across three major layers: a static Frontend Client, a REST API Backend, and a Database storage layer:

```
RAG/
├── backend/               # Python FastAPI REST Server
│   ├── core/              # Domain Layer
│   │   ├── entities.py    # Domain Entities (LawRecord, SearchResult)
│   │   └── use_cases.py   # Business Use Cases (Answering, Search, Speech)
│   ├── adapters/          # Interface Implementation Adapters
│   │   ├── llm_client.py  # Google Gemini SDK adapter
│   │   ├── vector_store.py# FAISS vector store database mapping
│   │   ├── speech_client.py# Gemini-based audio transcription
│   │   └── database.py    # SQLite database repository
│   ├── api/               # API Router Layer
│   │   └── routes.py      # REST endpoints (Query, Voice Query, Browse)
│   ├── data/              # SQLite SQL database storage & JSON raw data
│   │   ├── maharashtra_laws.db
│   │   └── maharashtra_laws.json
│   ├── indexes/           # FAISS index vector caches
│   ├── .env               # Secrets configuration
│   └── main.py            # API startup & server script
├── frontend/              # HTML/CSS/JS web dashboard
│   ├── index.html         # Main dashboard HTML structure
│   ├── css/
│   │   └── style.css      # Premium dark theme and glassmorphic styles
│   └── js/
│       └── app.js         # AJAX REST handler & browser mic recorder
├── requirements.txt       # Unified Python dependencies PINs
└── README.md              # Decoupled design documentation
```

---

## 🗄️ Relational & Vector Storage Layer

We implement a dual relational/vector storage system mirroring professional enterprise-grade setups:
1. **SQLite Database**: Relational storage that acts as the source of truth for raw law data. 
2. **FAISS Index Database**: Vector index cache containing embeddings of the laws.
3. **Execution Resolution**: When a user triggers a query, the vector index computes similarities and retrieves matched document **IDs** and distance scores. The core layer then queries the **SQLite database** to resolve the full record details by ID.

---

## 🎤 Native Client-Side Voice Recording

The frontend implements browser-side audio recording using the HTML5 **MediaRecorder API**. 
- Voice query records are saved directly in the browser.
- Audio blobs (WebM/Opus) are POSTed to the backend `/api/voice-query` endpoint.
- The backend forwards the raw audio bytes directly to the **Gemini multimodal API** for high-accuracy transcriptions without requiring local ffmpeg or PyAudio packages on the server.

---

## 🛠️ Local Installation & Launch

### 1. Prerequisites
- Python 3.10+
- A Google Gemini API Key

### 2. Setup Dependencies
```bash
# Create and activate virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install requirements
pip install -r RAG/requirements.txt
```

### 3. Environment Secrets
Create a `.env` file in the `RAG/backend/` directory:

```ini
GEMINI_API_KEY=your_gemini_api_key_here
RAG_JSON=data/maharashtra_laws.json
DB_PATH=data/maharashtra_laws.db
INDEX_DIR=indexes
```

### 4. Running the Complete App
Launch both the FastAPI backend and frontend static web server simultaneously using the orchestrator:

```bash
python run.py
```

- Open **`http://localhost:8080`** in your browser to access the dashboard.
- The backend API runs on **`http://localhost:8000`**.
