import os
import sys
# pyrefly: ignore [missing-import]
from fastapi import FastAPI
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# Prioritize local package importing
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from core.use_cases import SearchLawsUseCase, GenerateLegalAnswerUseCase, TranscribeVoiceQueryUseCase
from adapters.llm_client import GeminiLLMClient
from adapters.vector_store import FAISSVectorStore
from adapters.speech_client import GeminiSpeechRecognizer
from adapters.database import SQLiteLawRepository
from api.routes import router

# Load configurations
load_dotenv(os.path.join(current_dir, ".env"))

def resolve_path(relative_path: str) -> str:
    """Resolves relative paths from environment relative to the backend directory."""
    if os.path.isabs(relative_path):
        return relative_path
    return os.path.abspath(os.path.join(current_dir, relative_path))

RAG_JSON = resolve_path(os.getenv("RAG_JSON", "data/maharashtra_laws.json"))
DB_PATH = resolve_path(os.getenv("DB_PATH", "data/maharashtra_laws.db"))
INDEX_DIR = resolve_path(os.getenv("INDEX_DIR", "indexes"))

# Initialize FastAPI App
app = FastAPI(title="Maharashtra Local Law Navigator API", version="2.0.0")

# Enable CORS for frontend HTTP REST communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Serves all domains for local developer environments
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Application startup injection setup
@app.on_event("startup")
def startup_event():
    print("[startup] Initializing database and clean architecture use cases...")
    
    # 1. Initialize SQLite Database Repo & Seed
    law_repository = SQLiteLawRepository(db_path=DB_PATH)
    law_repository.initialize_db(seed_json_path=RAG_JSON)
    records = law_repository.get_all()
    print(f"[startup] Database loaded: {len(records)} records.")

    # 2. Initialize FAISS Vector Index
    vector_store = FAISSVectorStore(index_dir=INDEX_DIR)
    vector_store.build_or_load(records=records, rebuild=False)
    print(f"[startup] Vector store initialized.")

    # 3. Initialize Domain Clients
    llm_client = GeminiLLMClient()
    speech_client = GeminiSpeechRecognizer(llm_client)

    # 4. Inject Dependencies into Use Cases
    search_laws_use_case = SearchLawsUseCase(vector_store, law_repository)
    generate_legal_answer_use_case = GenerateLegalAnswerUseCase(llm_client, search_laws_use_case)
    transcribe_voice_use_case = TranscribeVoiceQueryUseCase(speech_client, generate_legal_answer_use_case)

    # 5. Bind instances to app state
    app.state.law_repository = law_repository
    app.state.vector_store = vector_store
    app.state.generate_legal_answer_use_case = generate_legal_answer_use_case
    app.state.transcribe_voice_use_case = transcribe_voice_use_case
    app.state.seed_json_path = RAG_JSON
    
    print("[startup] Decoupled backend initialization completed.")

# Include routes
app.include_router(router, prefix="/api")

# Serve static frontend folder (Presentation Layer)
frontend_dir = resolve_path("../frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
    print(f"[startup] Frontend static folder mounted from: {frontend_dir}")

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    reload_mode = True if host == "127.0.0.1" else False
    print(f"[startup] Starting server on http://{host}:{port} (Reload: {reload_mode})")
    uvicorn.run("main:app", host=host, port=port, reload=reload_mode)
