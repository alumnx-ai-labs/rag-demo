"""Run once:  python create_mongo_index.py
Creates the Atlas Vector Search index on the 'embedding' field (768 numbers, cosine)."""
import os
import time
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.operations import SearchIndexModel

load_dotenv()

DB = os.getenv("MONGODB_DB", "rag_demo")
COLL = os.getenv("MONGODB_COLLECTION", "chunks")
NAME = "vector_index"

client = MongoClient(os.getenv("MONGODB_URI"))
db = client[DB]
if COLL not in db.list_collection_names():
    db.create_collection(COLL)   # the collection must exist before the index
col = db[COLL]

if any(i["name"] == NAME for i in col.list_search_indexes()):
    print(f"Index '{NAME}' already exists. Nothing to do.")
else:
    col.create_search_index(
        SearchIndexModel(
            name=NAME,
            type="vectorSearch",
            definition={
                "fields": [
                    {"type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine"}
                ]
            },
        )
    )
    print("Index requested. Waiting until it is ready (about a minute)...")
    while True:
        idx = next((i for i in col.list_search_indexes() if i["name"] == NAME), None)
        if idx and idx.get("queryable"):
            break
        time.sleep(5)
    print("Index is ready.")
