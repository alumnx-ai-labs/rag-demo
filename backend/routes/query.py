import mimetypes
import os
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from google.genai import types

from routes.upload import IMAGE_DIR, IMAGE_TYPES
from services.embeddings import get_embedding, get_image_embedding, _get_client
from services.vector_store import search_chunks

router = APIRouter()

CHAT_MODEL = "gemini-3.5-flash-lite"

TOP_K = 20                  # fetch plenty so several matching images can all show up
IMAGE_MIN_SCORE = 0.68      # images scoring below this are never shown
IMAGE_SCORE_MARGIN = 0.04   # ...nor are images this far below the best image match
MAX_IMAGES_TO_MODEL = 6     # how many matched images Gemini gets to look at

# Image-to-image similarity runs much higher than text-to-image (unrelated pictures
# still score ~0.77), so searching by an attached image uses its own thresholds.
IMG_QUERY_MIN_SCORE = 0.75
IMG_QUERY_MARGIN = 0.06
DUPLICATE_SCORE = 0.98      # the attached image itself, if it is already indexed

SYSTEM_INSTRUCTION = (
    "You are a helpful assistant for a library of uploaded documents and images. "
    "You are given retrieved text passages and/or retrieved images. Retrieval is approximate, "
    "so some passages may be unrelated to the question: ignore anything irrelevant. "
    "Use the relevant text to answer fully. When images are provided, they are the matches "
    "that will be shown to the user: briefly say what they show and how they relate to the "
    "question. If the user attached their own image, they want results related to it. "
    "Never claim there is no information when relevant images or text were provided. "
    "Only say you don't know if nothing provided is relevant to the question."
)


def _keep_matching_images(results: list[dict], by_image: bool = False) -> list[dict]:
    """Search always returns the top-k nearest vectors, relevant or not. Keep only images
    that clearly match: above a floor AND close to the best-matching image."""
    if by_image:
        min_score, margin = IMG_QUERY_MIN_SCORE, IMG_QUERY_MARGIN
        # Judge "close to the best" against the best *other* image, not the identical copy.
        ref = [r["score"] for r in results if r["type"] == "image" and r["score"] < DUPLICATE_SCORE]
    else:
        min_score, margin = IMAGE_MIN_SCORE, IMAGE_SCORE_MARGIN
        ref = [r["score"] for r in results if r["type"] == "image"]
    best_image = max(ref, default=0)
    return [
        r for r in results
        if r["type"] != "image"
        or (by_image and r["score"] >= DUPLICATE_SCORE)
        or (r["score"] >= min_score and r["score"] >= best_image - margin)
    ]


def _load_stored_image(image_url: str) -> Optional[types.Part]:
    """Read a stored image back from disk so Gemini can look at it."""
    name = os.path.basename(image_url or "")
    path = os.path.join(IMAGE_DIR, name)
    if not name or not os.path.isfile(path):
        return None
    mime = mimetypes.guess_type(name)[0] or "image/jpeg"
    with open(path, "rb") as f:
        return types.Part.from_bytes(data=f.read(), mime_type=mime)


def _answer(question: str, results: list[dict], query_image: Optional[types.Part] = None) -> dict:
    results = _keep_matching_images(results, by_image=query_image is not None)
    text_results = [r for r in results if r["type"] == "text"]
    image_results = [r for r in results if r["type"] == "image"]

    contents: list = []
    if text_results:
        context = "\n\n---\n\n".join(r["text"] for r in text_results)
        contents.append(f"Retrieved text passages:\n\n{context}")
    if query_image is not None:
        contents.append("The user attached this image:")
        contents.append(query_image)
    loaded = [(r, _load_stored_image(r["image_url"])) for r in image_results[:MAX_IMAGES_TO_MODEL]]
    for r, part in loaded:
        if part is not None:
            contents.append(f"Retrieved image (file: {r['source']}):")
            contents.append(part)
    contents.append(f"Question: {question}")

    response = _get_client().models.generate_content(
        model=CHAT_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            max_output_tokens=1024,
        ),
    )
    return {"answer": response.text, "sources": results}


class QueryRequest(BaseModel):
    question: str


@router.post("/query")
async def query_documents(req: QueryRequest):
    results = search_chunks(get_embedding(req.question), top_k=TOP_K)
    if not results:
        return {
            "answer": "No relevant documents found. Please upload some documents first.",
            "sources": [],
        }
    return _answer(req.question, results)


@router.post("/query-with-image")
async def query_with_image(
    image: UploadFile = File(...),
    question: str = Form(""),
):
    """Search by an image the user attaches in chat (optionally with a question)."""
    if image.content_type not in IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Attach a PNG, JPG or WEBP image.")
    data = await image.read()

    results = search_chunks(get_image_embedding(data, image.content_type), top_k=TOP_K)
    if not results:
        return {
            "answer": "No images or documents are indexed yet. Please upload some first.",
            "sources": [],
        }
    question = question.strip() or "Show me images related to the one I attached."
    return _answer(
        question,
        results,
        query_image=types.Part.from_bytes(data=data, mime_type=image.content_type),
    )
