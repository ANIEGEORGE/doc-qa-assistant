import io
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pypdf import PdfReader
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import require_api_key
from app.chunking import split_text
from app.db import engine, get_db, init_db
from app.embeddings import embed_texts
from app.models import Chunk, Document
from app.rag import answer_question, retrieve

logger = logging.getLogger("uvicorn.error")

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
INDEX_PAGE = Path(__file__).parent / "static" / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Doc QA Assistant", version="1.0.0", lifespan=lifespan)
api = APIRouter(dependencies=[Depends(require_api_key)])


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(INDEX_PAGE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/version")
def version():
    return {"version": app.version}


@app.get("/db-health")
def db_health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"database": "ok"}


@api.post("/documents", status_code=201)
def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF is larger than 10 MB")

    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [
            (number, page.extract_text() or "")
            for number, page in enumerate(reader.pages, start=1)
        ]
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read this PDF")

    pieces = [
        (page_number, piece)
        for page_number, page_text in pages
        for piece in split_text(page_text)
    ]
    if not pieces:
        raise HTTPException(
            status_code=400,
            detail="No readable text found (is this a scanned PDF?)",
        )

    try:
        vectors = embed_texts([c for _, c in pieces], "RETRIEVAL_DOCUMENT")
    except Exception as exc:
        logger.exception("embedding failed")
        raise HTTPException(
            status_code=502, detail=f"Embedding service failed: {type(exc).__name__}"
        )

    doc = Document(filename=file.filename[:255], page_count=len(pages))
    doc.chunks = [
        Chunk(page_number=p, content=c, embedding=v)
        for (p, c), v in zip(pieces, vectors, strict=True)
    ]
    db.add(doc)
    db.commit()

    return {
        "id": doc.id,
        "filename": doc.filename,
        "page_count": doc.page_count,
        "chunk_count": len(pieces),
    }


@api.get("/documents")
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(Document).order_by(Document.id).all()
    return [
        {"id": d.id, "filename": d.filename, "page_count": d.page_count}
        for d in docs
    ]


@api.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)
    db.commit()


@api.get("/documents/{document_id}/chunks")
def list_chunks(
    document_id: int,
    limit: int = Query(5, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if db.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found")
    rows = (
        db.query(Chunk)
        .filter(Chunk.document_id == document_id)
        .order_by(Chunk.id)
        .limit(limit)
        .all()
    )
    return [
        {"id": r.id, "page_number": r.page_number, "content": r.content}
        for r in rows
    ]


@api.get("/search")
def search(
    q: str = Query(..., min_length=1, max_length=500),
    k: int = Query(3, ge=1, le=10),
    db: Session = Depends(get_db),
):
    try:
        return retrieve(db, q.strip(), k)
    except Exception as exc:
        logger.exception("search failed")
        raise HTTPException(
            status_code=502, detail=f"Search failed: {type(exc).__name__}"
        )


@api.get("/ask")
def ask(
    q: str = Query(..., min_length=1, max_length=500),
    k: int = Query(3, ge=1, le=10),
    db: Session = Depends(get_db),
):
    try:
        return answer_question(db, q.strip(), k)
    except Exception as exc:
        logger.exception("ask failed")
        raise HTTPException(
            status_code=502, detail=f"Answering failed: {type(exc).__name__}"
        )


app.include_router(api)
