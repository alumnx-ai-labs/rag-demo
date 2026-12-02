import os

# Pick the database with VECTOR_DB in .env:  pinecone (default) or mongodb
if os.getenv("VECTOR_DB", "pinecone").lower() == "mongodb":
    from services.mongo_client import upsert_chunks, upsert_image, search_chunks, list_documents
else:
    from services.pinecone_client import upsert_chunks, upsert_image, search_chunks, list_documents
