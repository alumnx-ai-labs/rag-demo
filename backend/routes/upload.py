import os
from fastapi import APIRouter, UploadFile, File, HTTPException
from services.document_processor import process_document
from services.vector_store import upsert_chunks, upsert_image, list_documents

router = APIRouter()

TEXT_TYPES = {"application/pdf", "text/plain"}
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
IMAGE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "images")

@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    content = await file.read()

    if file.content_type in IMAGE_TYPES:
        os.makedirs(IMAGE_DIR, exist_ok=True)
        name = os.path.basename(file.filename)
        with open(os.path.join(IMAGE_DIR, name), "wb") as f:
            f.write(content)
        upsert_image(content, file.content_type, name)
        return {"message": f"Uploaded image '{name}'", "chunks": 1}

    if file.content_type not in TEXT_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF, TXT, PNG, JPG or WEBP files are supported.")

    chunks = process_document(content, file.filename, file.content_type)
    if not chunks:
        raise HTTPException(status_code=400, detail="Could not extract text from the document.")

    upsert_chunks(chunks, file.filename)
    return {"message": f"Uploaded '{file.filename}'", "chunks": len(chunks)}


@router.get("/documents")
async def get_documents():
    """Everything already indexed, so the sidebar can show it after a refresh."""
    return {"documents": list_documents()}
