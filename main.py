from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import auth, scan, skin
from fastapi.staticfiles import StaticFiles
import os

app = FastAPI(title="SHINE API", version="1.0.0")

@app.get("/")
def read_root():
    return {"status": "success", "message": "SHINE AI Microservice працює"}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from pydantic import BaseModel

class TestOcr(BaseModel):
    image_base64: str

@app.post("/test-ocr")
def test_ocr(body: TestOcr):
    return {
        "received":        True,
        "base64_length":   len(body.image_base64),
        "first_10_chars":  body.image_base64[:10],
    }

# Створюємо папку, якщо її ще немає
os.makedirs("uploads/avatars", exist_ok=True)
# Відкриваємо доступ до папки uploads через URL /uploads
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

app.include_router(auth.router)
app.include_router(scan.router)
app.include_router(skin.router)

@app.get("/health")
def health():
    return {"status": "ok"}