import os
# pyrefly: ignore [missing-import]
from fastapi import APIRouter, Request, UploadFile, File, Form, HTTPException, Depends, Header
# pyrefly: ignore [missing-import]
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter()

async def verify_admin(x_admin_token: Optional[str] = Header(None)):
    expected_token = os.getenv("ADMIN_TOKEN", "admin123")
    if not x_admin_token or x_admin_token != expected_token:
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid admin token")

@router.post("/admin/verify")
async def handle_verify_admin(x_admin_token: Optional[str] = Header(None)):
    expected_token = os.getenv("ADMIN_TOKEN", "admin123")
    if not x_admin_token or x_admin_token != expected_token:
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid admin token")
    return {"status": "success", "message": "Admin token verified"}


class QueryRequest(BaseModel):
    query: str
    k: int = 4
    lang: str = "en"
    jurisdiction: str = "All"


@router.post("/query")
async def handle_query(req: QueryRequest, request: Request):
    try:
        answer_use_case = request.app.state.generate_legal_answer_use_case
        res = answer_use_case.execute(
            query=req.query,
            k=req.k,
            user_lang=req.lang,
            jurisdiction_filter=req.jurisdiction
        )

        serialized_results = []
        for s_res in res.get("search_results", []):
            serialized_results.append({
                "record": {
                    "id": s_res.record.id,
                    "category": s_res.record.category,
                    "title": s_res.record.title,
                    "description": s_res.record.description,
                    "applicable_act": s_res.record.applicable_act,
                    "penalty": s_res.record.penalty,
                    "authority": s_res.record.authority,
                    "jurisdiction": s_res.record.jurisdiction
                },
                "score": s_res.score
            })

        return {
            "answer": res.get("answer"),
            "context": res.get("context"),
            "search_results": serialized_results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/voice-query")
async def handle_voice_query(
    request: Request,
    audio: UploadFile = File(...),
    language_code: str = Form("en-IN"),
    jurisdiction: str = Form("All"),
    k: int = Form(4)
):
    try:
        audio_bytes = await audio.read()
        mime_type = audio.content_type or "audio/webm"
        # Split off any codec extensions (e.g. audio/webm;codecs=opus -> audio/webm)
        mime_type = mime_type.split(";")[0].strip()

        voice_use_case = request.app.state.transcribe_voice_use_case
        
        out = voice_use_case.execute(
            audio_bytes=audio_bytes,
            language_code=language_code,
            k=k,
            jurisdiction_filter=jurisdiction,
            mime_type=mime_type
        )

        # Serialize results inside dict
        res = out.get("result", {})
        serialized_results = []
        for s_res in res.get("search_results", []):
            serialized_results.append({
                "record": {
                    "id": s_res.record.id,
                    "category": s_res.record.category,
                    "title": s_res.record.title,
                    "description": s_res.record.description,
                    "applicable_act": s_res.record.applicable_act,
                    "penalty": s_res.record.penalty,
                    "authority": s_res.record.authority,
                    "jurisdiction": s_res.record.jurisdiction
                },
                "score": s_res.score
            })

        return {
            "transcript": out.get("transcript"),
            "result": {
                "answer": res.get("answer"),
                "context": res.get("context"),
                "search_results": serialized_results
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/laws")
async def handle_get_laws(
    request: Request,
    category: str = "All Categories",
    jurisdiction: str = "All Jurisdictions",
    search: str = ""
):
    try:
        db_repo = request.app.state.law_repository
        records = db_repo.get_all()

        filtered = []
        for r in records:
            if category != "All Categories" and r.category != category:
                continue
            if jurisdiction != "All Jurisdictions":
                rec_juris = r.jurisdiction.lower()
                target_juris = jurisdiction.lower()
                # Check if it matches specifically, or is state-wide ("maharashtra"), or national ("india", "all")
                if target_juris not in rec_juris and "maharashtra" not in rec_juris and "india" not in rec_juris and "all" not in rec_juris:
                    continue
            if search.strip():
                term = search.lower()
                if term not in r.title.lower() and term not in r.description.lower() and term not in r.penalty.lower():
                    continue

            filtered.append({
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "description": r.description,
                "applicable_act": r.applicable_act,
                "penalty": r.penalty,
                "authority": r.authority,
                "jurisdiction": r.jurisdiction
            })

        return {"records": filtered}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/rebuild-index", dependencies=[Depends(verify_admin)])
async def handle_rebuild_index(request: Request):
    try:
        db_repo = request.app.state.law_repository
        vector_store = request.app.state.vector_store
        seed_path = request.app.state.seed_json_path

        # Clear and recreate SQLite tables and seed data
        db_repo.initialize_db(seed_json_path=seed_path)
        records = db_repo.get_all()

        # Rebuild FAISS indexes
        vector_store.build_or_load(records, rebuild=True)

        return {
            "status": "success",
            "message": "SQLite database and FAISS index rebuilt and reloaded successfully!"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/diagnostics", dependencies=[Depends(verify_admin)])
async def handle_diagnostics(request: Request):
    try:
        db_repo = request.app.state.law_repository
        vector_store = request.app.state.vector_store
        
        gemini_key_configured = bool(os.getenv("GEMINI_API_KEY"))
        db_file_exists = os.path.exists(db_repo.db_path)
        db_file_size = os.path.getsize(db_repo.db_path) if db_file_exists else 0
        
        index_files_configured = (
            os.path.exists(vector_store.index_file) and 
            os.path.exists(vector_store.meta_file)
        )
        
        records_count = len(db_repo.get_all()) if db_file_exists else 0

        return {
            "gemini_key_configured": gemini_key_configured,
            "db_file_exists": db_file_exists,
            "db_file_size": db_file_size,
            "index_files_configured": index_files_configured,
            "records_count": records_count
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class LawRecordCreate(BaseModel):
    category: str
    title: str
    description: str
    applicable_act: str
    penalty: str
    authority: str
    jurisdiction: str

@router.post("/laws", dependencies=[Depends(verify_admin)])
async def handle_create_law(req: LawRecordCreate, request: Request):
    try:
        db_repo = request.app.state.law_repository
        vector_store = request.app.state.vector_store

        # Add to database
        new_record = db_repo.add(
            category=req.category,
            title=req.title,
            description=req.description,
            applicable_act=req.applicable_act,
            penalty=req.penalty,
            authority=req.authority,
            jurisdiction=req.jurisdiction
        )

        # Rebuild FAISS index
        records = db_repo.get_all()
        vector_store.build_or_load(records, rebuild=True)

        return {
            "status": "success",
            "message": "Record added and index updated",
            "record": {
                "id": new_record.id,
                "category": new_record.category,
                "title": new_record.title,
                "description": new_record.description,
                "applicable_act": new_record.applicable_act,
                "penalty": new_record.penalty,
                "authority": new_record.authority,
                "jurisdiction": new_record.jurisdiction
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/laws/{record_id}", dependencies=[Depends(verify_admin)])
async def handle_update_law(record_id: int, req: LawRecordCreate, request: Request):
    try:
        db_repo = request.app.state.law_repository
        vector_store = request.app.state.vector_store

        # Update in database
        updated = db_repo.update(
            record_id=record_id,
            category=req.category,
            title=req.title,
            description=req.description,
            applicable_act=req.applicable_act,
            penalty=req.penalty,
            authority=req.authority,
            jurisdiction=req.jurisdiction
        )

        if not updated:
            raise HTTPException(status_code=404, detail="Record not found")

        # Rebuild FAISS index
        records = db_repo.get_all()
        vector_store.build_or_load(records, rebuild=True)

        return {
            "status": "success",
            "message": "Record updated successfully and index rebuilt"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/laws/{record_id}", dependencies=[Depends(verify_admin)])
async def handle_delete_law(record_id: int, request: Request):
    try:
        db_repo = request.app.state.law_repository
        vector_store = request.app.state.vector_store

        # Delete from database
        deleted = db_repo.delete(record_id=record_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Record not found")

        # Rebuild FAISS index
        records = db_repo.get_all()
        vector_store.build_or_load(records, rebuild=True)

        return {
            "status": "success",
            "message": "Record deleted successfully and index rebuilt"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

