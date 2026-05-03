import os
import numpy as np
import pytesseract
from PIL import Image
from dotenv import load_dotenv
from ocr.preprocessor import preprocess_to_pil

load_dotenv()

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# tesseract_path = os.getenv("TESSERACT_CMD")
# if tesseract_path:
#     pytesseract.pytesseract.tesseract_cmd = tesseract_path

# import pytesseract
# from PIL import Image
# import numpy as np
# from ocr.preprocessor import preprocess_to_pil


# Konfigurasi Tesseract:
# --oem 3  → pakai engine LSTM (paling akurat)
# --psm 6  → asumsikan gambar adalah satu blok teks seragam (cocok untuk struk)
TESSERACT_CONFIG = "--oem 3 --psm 6"

# Bahasa: Indonesia + English karena struk sering campur keduanya
TESSERACT_LANG = "ind+eng"


def extract_text(image_input) -> dict:
    """
    Pipeline utama: preprocessing → OCR → return teks + metadata kualitas.

    Input  : path gambar (str) / PIL Image / numpy array
    Output : dict dengan field:
        - raw_text    : teks mentah dari Tesseract
        - confidence  : rata-rata confidence Tesseract (0-100)
        - word_count  : jumlah kata yang berhasil dideteksi
        - is_reliable : bool, apakah hasil OCR bisa dipercaya
    """
    # Step 1: Preprocessing
    pil_img = preprocess_to_pil(image_input)

    # Step 2: Ekstrak teks
    raw_text = pytesseract.image_to_string(pil_img, lang=TESSERACT_LANG, config=TESSERACT_CONFIG)

    # Step 3: Hitung confidence per kata
    confidence = _get_confidence(pil_img)

    # Step 4: Hitung jumlah kata
    words = [w for w in raw_text.split() if len(w) > 1]
    word_count = len(words)

    # Step 5: Tentukan apakah hasil bisa dipercaya
    is_reliable = _is_reliable(raw_text, confidence, word_count)

    return {
        "raw_text": raw_text.strip(),
        "confidence": confidence,
        "word_count": word_count,
        "is_reliable": is_reliable,
    }


def _get_confidence(pil_img) -> float:
    """
    Hitung rata-rata confidence dari Tesseract per kata.
    Tesseract kasih confidence 0-100 per kata.
    Return -1 kalau tidak ada kata sama sekali.
    """
    try:
        data = pytesseract.image_to_data(
            pil_img,
            lang=TESSERACT_LANG,
            config=TESSERACT_CONFIG,
            output_type=pytesseract.Output.DICT
        )
        # Filter hanya kata yang valid (confidence > 0 dan bukan spasi)
        confidences = [
            int(c) for c, text in zip(data["conf"], data["text"])
            if str(c).strip() not in ("-1", "") and text.strip() != ""
        ]
        if not confidences:
            return -1.0
        return round(sum(confidences) / len(confidences), 2)
    except Exception:
        return -1.0


def _is_reliable(raw_text: str, confidence: float, word_count: int) -> bool:
    """
    Tentukan apakah hasil OCR cukup bisa dipercaya untuk diproses regex.
    Kalau tidak reliable → trigger fallback ke Gemini Vision.

    Kriteria gagal (salah satu terpenuhi = tidak reliable):
    - Teks terlalu pendek (< 20 karakter)
    - Jumlah kata < 5
    - Confidence rata-rata < 50
    - Tidak ada angka sama sekali (struk pasti ada harga)
    """
    if len(raw_text.strip()) < 20:
        return False
    if word_count < 5:
        return False
    if confidence != -1 and confidence < 75:  # naikkan threshold confidence ke 75
        return False
    if not any(char.isdigit() for char in raw_text):
        return False
    return True
