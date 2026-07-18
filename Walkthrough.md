# Walkthrough - Decoupled Frontend-Backend-Database Web Architecture

The Maharashtra Local Law Navigator application has been successfully restructured into a production-grade, fully decoupled web application featuring a modern Frontend (HTML/CSS/JS), a REST API Backend (FastAPI), and a dual Relational/Vector Database storage layer (SQLite + FAISS).

---

## 🏛️ Project Directory Structure

```
RAG/
├── backend/               # Python FastAPI REST Server
│   ├── core/              # Domain Layer
│   │   ├── entities.py    # LawRecord & SearchResult domain models
│   │   └── use_cases.py   # Search, generation, transcription business logic
│   ├── adapters/          # Interface implementations
│   │   ├── llm_client.py  # Gemini SDK adapter
│   │   ├── vector_store.py# FAISS vector store database mapping
│   │   ├── speech_client.py# Gemini-based audio transcription
│   │   └── database.py    # SQLite database repository
│   ├── api/               # API router layer
│   │   └── routes.py      # HTTP endpoints
│   ├── data/              # SQLite SQL database storage & JSON raw data
│   │   ├── maharashtra_laws.db
│   │   └── maharashtra_laws.json
│   ├── indexes/           # FAISS index vector caches
│   ├── .env               # Secrets config
│   └── main.py            # API server script
├── frontend/              # HTML/CSS/JS static web assets
│   ├── index.html         # Main dashboard HTML structure
│   ├── css/
│   │   └── style.css      # Premium dark theme and glassmorphic styles
│   └── js/
│       └── app.js         # Browser AJAX handler & browser mic recorder
├── requirements.txt       # Unified Python dependencies PINs
└── README.md              # Decoupled design documentation
```

---

## 🛠️ Summary of Refactored Architectural Layers

### 1. Unified Relational & Vector Databases (Storage Layer)
- **SQLite Database** ([database.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/adapters/database.py)): Operates as the primary relational database storing structured guidelines, acts, penalties, and jurisdiction metadata in a SQL table.
- **FAISS Database** ([vector_store.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/adapters/vector_store.py)): Operates as the semantic vector cache indexing records by ID.
- **ID Resolution Match**: When searching, FAISS matches the query and returns matching integer IDs and scores. The core use case then fetches the complete law details from **SQLite by ID**.

### 2. Frontend Client (Presentation Layer)
- **Dashboard UI** ([index.html](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/frontend/index.html) & [style.css](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/frontend/css/style.css)): A premium, glassmorphic Single Page Application featuring a dark theme, grid filters, category selects, slider inputs, and dynamic result rendering.
- **Browser MediaRecorder** ([app.js](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/frontend/js/app.js)): Uses standard HTML5 APIs to capture client speech as a WebM audio blob, POSTing it in a multipart request to the backend.

### 3. Decoupled Backend REST API (Framework Layer)
- **FastAPI Core Router** ([routes.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/api/routes.py)): Exposes REST endpoints (`POST /api/query`, `POST /api/voice-query`, `GET /api/laws`, `POST /api/rebuild-index`, `GET /api/diagnostics`).
- **Gemini Transcription** ([speech_client.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/adapters/speech_client.py)): Audio blobs from browsers are sent directly to the Gemini multimodal API for transcription. This completely avoids PyAudio, soundcard, or ffmpeg installation requirements on the hosting server.

### 4. Orchestrator Launcher
- **Run Script** ([run.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/run.py)): Multi-process orchestrator that starts both the backend API server (port 8000) and the static frontend web server (port 8080) with a single command. Handles keyboard interrupts cleanly.

---

## 🔬 Validation Testing Outcomes

A custom validation test script ([test_decoupled_api.py](file:///C:/Users/Anil%20Kolawale/.gemini/antigravity-ide/scratch/test_decoupled_api.py)) was executed:

### 1. Relational Database Seeding
- SQLite successfully initializes tables and seeds all 75 law records from JSON.
  ```text
  --- 1. Initializing SQLite database ---
  [SUCCESS] Relational database populated. Loaded 75 records.
  ```

### 2. FAISS Indexing
- FAISS indexes record IDs successfully.
  ```text
  --- 2. Initializing FAISS Vector Store ---
  [SUCCESS] Vector store built.
  ```

### 3. Decoupled Search Resolution
- Querying matches FAISS IDs and resolves full records from SQLite:
  ```text
  --- 3. Testing Relational Search (Jurisdiction: Pune) ---
  [SUCCESS] Found 2 matches for Pune:
    - [Pune City and Pimpri-Chinchwad] Title: Helmet Compulsory for Two-Wheeler Riders (Score: 1.2178)
      Penalty: Rs. 1000 fine for first offense...
  ```

### 4. Multilingual LLM Generating with Strict Referencing
- Querying in Hindi yields correct RAG context mapping, respects strict context-only grounding, and directly returns a detailed answer with an explicit references list detailing applicable government acts, authority, and penalty sections:
  ```text
  --- 4. Testing LLM Legal Generation (Hindi query) ---
  [SUCCESS] Answer generated (Hindi):
  पुणे में शराब या ड्रग्स के प्रभाव में गाड़ी चलाना मोटर वाहन अधिनियम की धारा 185 के तहत एक गंभीर अपराध है...
  
  **References / संदर्भ**
  *   **लागू अधिनियम / धारा:** मोटर वाहन अधिनियम 1988, धारा 185
  *   **अधिकारिता / प्राधिकरण:** पुणे शहर पुलिस, पुणे यातायात पुलिस
  *   **जुर्माना:**
      *   पहला अपराध: 10,000 रुपये जुर्माना और/या 6 महीने कारावास।
  ```

---

## ⚙️ CRUD & Admin Access Authentication Operations

To secure administrative operations and allow managing laws dynamically:

### 1. Relational Database CRUD Implementation
- Added parameter-safe `add`, `update`, and `delete` query methods to `SQLiteLawRepository` inside [database.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/adapters/database.py).
- Linked these signatures to the abstract base interface in [use_cases.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/core/use_cases.py).

### 2. Admin REST API Protection
- Appended `POST /api/laws`, `PUT /api/laws/{record_id}`, `DELETE /api/laws/{record_id}`, `GET /api/diagnostics`, and `POST /api/rebuild-index` endpoints in [routes.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/api/routes.py).
- Exposed token verification endpoint `/api/admin/verify`.
- Protected all write routes with a header check dependency verifying `X-Admin-Token` value against `ADMIN_TOKEN=admin123` from `.env`.

### 3. Glassmorphic User Interface
- Restructured `tab-admin` inside [index.html](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/frontend/index.html) to separate general users from admins.
- Added `#admin-login-card` authentication panel with a security passkey token text field.
- Placed diagnostics badges and the database records editor grid inside `#admin-content-wrapper` (hidden until successfully authenticated).
- Integrated CSS styles for forms, select dropdowns, tables, and edit/delete icons in [style.css](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/frontend/css/style.css).
- Added session controllers (`handleAdminLogin`, `handleAdminLogout`, `checkAdminAuthState`) in [app.js](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/frontend/js/app.js) to manage authentication states in browser `sessionStorage` and include headers in CRUD operations.

---

## 🐳 Docker Container Deployment

The application has been fully optimized to compile, build, and deploy inside a single self-contained Docker container.

### 1. Unified Web Architecture serving Static Files
- Mounted the `StaticFiles` middleware in [main.py](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/backend/main.py) to serve the static frontend assets directly from uvicorn at root `/`.
- Enabled dynamic API addressing in [app.js](file:///c:/Users/Anil%20Kolawale/OneDrive/Desktop/RAG%20Zip%20-%202/RAG/frontend/js/app.js) to bind requests to the container's hosting origin.

### 2. Docker CLI Commands
Build and run the container:
```bash
# 1. Build the Docker image
docker build -t maharashtra-law-navigator .

# 2. Run the container binding host port 8000 to uvicorn port 8000
docker run -p 8000:8000 maharashtra-law-navigator
```
Access the application dashboard directly at **`http://localhost:8000`**.
