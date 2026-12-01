from dotenv import load_dotenv
load_dotenv()

import os
import traceback
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from routes import upload, query

app = FastAPI(title="RAG Demo API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"] + ([os.getenv("FRONTEND_URL")] if os.getenv("FRONTEND_URL") else []),
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
    )

os.makedirs(upload.IMAGE_DIR, exist_ok=True)
app.mount("/images", StaticFiles(directory=upload.IMAGE_DIR), name="images")

app.include_router(upload.router, prefix="/api")
app.include_router(query.router, prefix="/api")

@app.get("/")
def health():
    return {"status": "ok"}
