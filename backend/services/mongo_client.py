import os
from pymongo import MongoClient

# Same three functions as pinecone_client.py, so the rest of the app does not change.
from services.embeddings import get_embedding, get_image_embedding

_client = None
INDEX_NAME = "vector_index"   # created by create_mongo_index.py
VECTOR_FIELD = "embedding"

def _collection():
    global _client
    if _client is None:
        _client = MongoClient(os.getenv("MONGODB_URI"))
    db = _client[os.getenv("MONGODB_DB", "rag_demo")]
    return db[os.getenv("MONGODB_COLLECTION", "chunks")]

def upsert_chunks(chunks: list[dict], filename: str):
    col = _collection()
    for chunk in chunks:
        doc_id = f"{filename}__{chunk['index']}"
        col.replace_one(
            {"_id": doc_id},
            {
                "_id": doc_id,
                "type": "text",
                "text": chunk["text"],
                "source": filename,
                VECTOR_FIELD: get_embedding(chunk["text"]),
            },
            upsert=True,
        )

def upsert_image(image_bytes: bytes, mime_type: str, filename: str):
    doc_id = f"image__{filename}"
    _collection().replace_one(
        {"_id": doc_id},
        {
            "_id": doc_id,
            "type": "image",
            "source": filename,
            "image_url": f"/images/{filename}",
            VECTOR_FIELD: get_image_embedding(image_bytes, mime_type),
        },
        upsert=True,
    )

def search_chunks(embedding: list[float], top_k: int = 10) -> list[dict]:
    pipeline = [
        {
            "$vectorSearch": {
                "index": INDEX_NAME,
                "path": VECTOR_FIELD,
                "queryVector": embedding,
                "numCandidates": max(100, top_k * 10),
                "limit": top_k,
            }
        },
        {
            "$project": {
                "_id": 0,
                "type": 1,
                "text": 1,
                "source": 1,
                "image_url": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]
    return [
        {
            "type": d.get("type", "text"),
            "text": d.get("text", ""),
            "image_url": d.get("image_url"),
            "source": d["source"],
            "score": round(d["score"], 4),
        }
        for d in _collection().aggregate(pipeline)
    ]


def list_documents() -> list[dict]:
    """Every indexed file once (not once per chunk): name, type and, for images, the URL."""
    pipeline = [
        {"$group": {
            "_id": {"source": "$source", "type": "$type"},
            "image_url": {"$first": "$image_url"},
        }},
        {"$sort": {"_id.source": 1}},
    ]
    return [
        {"name": d["_id"]["source"], "type": d["_id"].get("type") or "text", "image_url": d.get("image_url")}
        for d in _collection().aggregate(pipeline)
        if d["_id"].get("source")
    ]
