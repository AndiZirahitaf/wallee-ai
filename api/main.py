import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ai.parser import parse_struk

app = FastAPI(
    title="Wallee AI — OCR Pipeline",
    description="Endpoint untuk scan struk: preprocessing → OCR → parsing → JSON",
    version="1.0.0"
)

# CORS — sesuaikan origin kalau sudah ada domain frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Folder sementara untuk simpan upload
TEMP_DIR = Path("temp_uploads")
TEMP_DIR.mkdir(exist_ok=True)


@app.get("/")
def root():
    return {"message": "Wallee AI OCR Pipeline is running"}


@app.post("/transaksi/scan")
async def scan_struk(file: UploadFile = File(...)):
    """
    Upload foto struk → return JSON hasil parsing.

    Alur di balik layar:
    1. Simpan file sementara
    2. Preprocessing (OpenCV)
    3. OCR (Tesseract)
    4. Parsing regex
    5. Kalau gagal → Gemini Vision fallback
    6. Return JSON

    Response:
    {
      "status": "success",
      "ocr_confidence": 87.4,
      "data": {
        "merchant": "Indomaret",
        "date": "2024-01-15",
        "items": [...],
        "total": 55000,
        "source": "tesseract" | "gemini_vision"
      }
    }
    """
    # Validasi tipe file
    allowed_types = ["image/jpeg", "image/png", "image/jpg", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Tipe file tidak didukung: {file.content_type}. Gunakan JPEG, PNG, atau WebP."
        )

    # Simpan file sementara dengan nama unik
    temp_filename = TEMP_DIR / f"{uuid.uuid4()}_{file.filename}"
    try:
        with open(temp_filename, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Jalankan pipeline
        result = parse_struk(str(temp_filename))
        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal memproses struk: {str(e)}")

    finally:
        # Selalu hapus file sementara
        if temp_filename.exists():
            temp_filename.unlink()