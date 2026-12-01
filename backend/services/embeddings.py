import math
import os
from google import genai
from google.genai import types

_client = None

EMBEDDING_MODEL = "gemini-embedding-2"  # one model for text AND images
EMBEDDING_DIM = 768  # must match the Pinecone index dimension

def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    return _client

def _normalize(vec: list[float]) -> list[float]:
    # Shorter-than-full vectors should be scaled to length 1 so cosine scores stay fair.
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]

def get_embedding(text: str) -> list[float]:
    """Text -> vector."""
    response = _get_client().models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM),
    )
    return _normalize(response.embeddings[0].values)

def get_image_embedding(image_bytes: bytes, mime_type: str) -> list[float]:
    """Image -> vector. Same model, same space as text, so a text question can find an image."""
    response = _get_client().models.embed_content(
        model=EMBEDDING_MODEL,
        contents=types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
        config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM),
    )
    return _normalize(response.embeddings[0].values)
