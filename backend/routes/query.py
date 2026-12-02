from fastapi import APIRouter
from pydantic import BaseModel
from google.genai import types
from services.embeddings import get_embedding
from services.vector_store import search_chunks

router = APIRouter()

CHAT_MODEL = "gemini-3.5-flash-lite"

IMAGE_MIN_SCORE = 0.68      # images scoring below this are never shown
IMAGE_SCORE_MARGIN = 0.04   # ...nor are images this far below the best image match

class QueryRequest(BaseModel):
    question: str

@router.post("/query")
async def query_documents(req: QueryRequest):
    from services.embeddings import _get_client  # reuse the same Gemini client

    embedding = get_embedding(req.question)
    results = search_chunks(embedding)

    if not results:
        return {
            "answer": "No relevant documents found. Please upload some documents first.",
            "sources": [],
        }

    # Search always returns the top-k nearest vectors, relevant or not. Keep only images
    # that clearly match: above a floor AND close to the best-matching image.
    image_scores = [r["score"] for r in results if r["type"] == "image"]
    best_image = max(image_scores, default=0)
    results = [
        r for r in results
        if r["type"] != "image"
        or (r["score"] >= IMAGE_MIN_SCORE and r["score"] >= best_image - IMAGE_SCORE_MARGIN)
    ]

    text_results = [r for r in results if r["type"] == "text"]
    context = "\n\n---\n\n".join(r["text"] for r in text_results)

    response = _get_client().models.generate_content(
        model=CHAT_MODEL,
        contents=(
            f"Here is the relevant content retrieved from the document:\n\n"
            f"{context}\n\n"
            f"Question: {req.question}\n\n"
            f"Please answer based on the document content above."
        ),
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are a helpful assistant that answers questions about uploaded documents. "
                "Use the provided context to answer as fully and helpfully as possible. "
                "If the context contains relevant information, use it to give a detailed answer. "
                "Only say you don't know if the context is completely unrelated to the question."
            ),
            max_output_tokens=1024,
        ),
    )

    return {
        "answer": response.text,
        "sources": results,
    }
