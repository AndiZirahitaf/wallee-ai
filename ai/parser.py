import re
import json
import base64
import os
from pathlib import Path
from PIL import Image
# import google.generativeai as genai
from google import genai
from dotenv import load_dotenv


from ocr.extractor import extract_text
from ai.prompts import GEMINI_OCR_PROMPT

load_dotenv()
# genai.configure(api_key=os.getenv("GEMINI_API_KEY"))


# ─────────────────────────────────────────────
# REGEX PARSER
# ─────────────────────────────────────────────

def _parse_with_regex(raw_text: str) -> dict:
    """
    Coba ekstrak data dari teks mentah Tesseract pakai regex.
    Ini Plan A — cepat, tidak butuh API.
    """
    lines = [l.strip() for l in raw_text.splitlines() if l.strip()]

    merchant = _extract_merchant(lines)
    date = _extract_date(raw_text)
    time_ = _extract_time(raw_text)
    items = _extract_items(lines)
    total = _extract_total(raw_text)
    tax = _extract_tax(raw_text)
    discount = _extract_discount(raw_text)
    payment = _extract_payment(raw_text)

    return {
        "merchant": merchant,
        "date": date,
        "time": time_,
        "items": items,
        "subtotal": total - (tax or 0) + (discount or 0) if total else None,
        "tax": tax,
        "discount": discount,
        "total": total,
        "payment_method": payment,
        "source": "tesseract"
    }


def _extract_merchant(lines: list) -> str | None:
    """Baris pertama yang punya huruf biasanya nama merchant."""
    for line in lines[:5]:
        if re.search(r'[a-zA-Z]{3,}', line):
            return line
    return None


def _extract_date(text: str) -> str | None:
    patterns = [
        r'\b(\d{2}[-/]\d{2}[-/]\d{4})\b',
        r'\b(\d{4}[-/]\d{2}[-/]\d{2})\b',
        r'\b(\d{2}\s+\w{3,}\s+\d{4})\b',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def _extract_time(text: str) -> str | None:
    match = re.search(r'\b(\d{2}:\d{2}(?::\d{2})?)\b', text)
    return match.group(1) if match else None


def _extract_items(lines: list) -> list:
    items = []
    price_pattern = re.compile(r'^(.+?)\s+(\d[\d.,]+)\s*$')
    skip_keywords = ['total', 'subtotal', 'pajak', 'tax', 'diskon', 'discount',
                     'tunai', 'cash', 'kembalian', 'change', 'ppn', 'service',
                     'thank', 'meja', 'tanggal', 'table']

    for line in lines:
        line_lower = line.lower()
        if any(kw in line_lower for kw in skip_keywords):
            continue

        match = price_pattern.match(line)
        if match:
            raw_name = match.group(1).strip().lower()
            price_str = match.group(2).replace('.', '').replace(',', '')

            # Ekstrak qty dari nama (pola: 2x, 1x, ix → 1x)
            qty = 1
            qty_match = re.match(r'^([il1-9]\d*)\s*x\s+', raw_name, re.IGNORECASE)
            if qty_match:
                qty_raw = qty_match.group(1).replace('i', '1').replace('l', '1')
                try:
                    qty = int(qty_raw)
                except ValueError:
                    qty = 1
                # Hapus bagian qty dari nama
                raw_name = raw_name[qty_match.end():]

            try:
                price = int(price_str)
                if price > 100:
                    items.append({
                        "name": raw_name.strip(),
                        "qty": qty,
                        "price": price // qty if qty > 1 else price,
                        "subtotal": price
                    })
            except ValueError:
                continue
    return items


def _extract_total(text: str) -> int | None:
    patterns = [
        r'(?:grand\s*total)\s*[:\s]*(?:rp\.?\s*)?(\d[\d.,]+)',
        r'^total\s*[:\s]*(?:rp\.?\s*)?(\d[\d.,]+)',
        r'(?:total)\s*[:\s]*(?:rp\.?\s*)?(\d[\d.,]+)',
    ]
    candidates = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE):
            val = match.group(1).replace('.', '').replace(',', '')
            try:
                candidates.append(int(val))
            except ValueError:
                continue
    # Ambil yang terbesar (total selalu lebih besar dari subtotal)
    return max(candidates) if candidates else None


def _extract_tax(text: str) -> int | None:
    # Cari nominal dulu (Tax 11% 312,950)
    match = re.search(
        r'(?:pajak|ppn|tax|pb1)[^0-9]*\d+%[^0-9]*(\d[\d.,]+)',
        text, re.IGNORECASE
    )
    if match:
        val = match.group(1).replace('.', '').replace(',', '')
        try:
            return int(val)
        except ValueError:
            pass

    # Fallback: cari nominal langsung
    match = re.search(
        r'(?:pajak|ppn|tax|pb1)\s*[:\s]*(?:rp\.?\s*)?(\d[\d.,]+)',
        text, re.IGNORECASE
    )
    if match:
        val = match.group(1).replace('.', '').replace(',', '')
        try:
            v = int(val)
            # Skip kalau nilainya kecil banget (kemungkinan persentase)
            return v if v > 100 else None
        except ValueError:
            pass
    return None


def _extract_discount(text: str) -> int | None:
    match = re.search(
        r'(?:diskon|discount|potongan)\s*[:\s]*(?:rp\.?\s*)?(\d[\d.,]+)',
        text, re.IGNORECASE
    )
    if match:
        val = match.group(1).replace('.', '').replace(',', '')
        try:
            return int(val)
        except ValueError:
            pass
    return None


def _extract_payment(text: str) -> str | None:
    text_lower = text.lower()
    if 'qris' in text_lower:
        return 'qris'
    if 'debit' in text_lower:
        return 'debit'
    if any(w in text_lower for w in ['kredit', 'credit', 'visa', 'mastercard']):
        return 'kredit'
    if any(w in text_lower for w in ['tunai', 'cash']):
        return 'cash'
    return None


def _validate_regex_result(result: dict) -> bool:
    """
    Cek apakah hasil regex cukup lengkap untuk diteruskan.
    Kalau total tidak ada dan items kosong → fallback ke Gemini.
    """
    has_total = result.get("total") is not None
    has_items = len(result.get("items", [])) > 0
    return has_total or has_items


# ─────────────────────────────────────────────
# GEMINI VISION FALLBACK
# ─────────────────────────────────────────────

def _parse_with_gemini(image_input) -> dict:
    client = genai.Client(api_key=os.getenv("AIzaSyAIC74LxQ_84aNoAiPgT7wuTlrQmMWAsxs"))

    if isinstance(image_input, str):
        pil_img = Image.open(image_input)
    elif isinstance(image_input, Image.Image):
        pil_img = image_input
    else:
        raise TypeError("image_input harus path string atau PIL Image")

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=[GEMINI_OCR_PROMPT, pil_img]
    )

    raw_json = response.text.strip()
    raw_json = re.sub(r'^```(?:json)?\s*', '', raw_json)
    raw_json = re.sub(r'\s*```$', '', raw_json)

    result = json.loads(raw_json)
    result["source"] = "gemini_vision"
    return result


# ─────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────

def parse_struk(image_input) -> dict:
    """
    Pipeline utama OCR + parsing struk.

    Alur:
    1. Tesseract OCR (sudah include preprocessing di extractor.py)
    2. Kalau OCR reliable → coba regex parsing
    3. Kalau regex hasil lengkap → return
    4. Kalau OCR tidak reliable atau regex kurang → fallback Gemini Vision
    5. Return JSON final

    Input  : path gambar (str) atau PIL Image
    Output : dict siap dikirim ke FastAPI
    """
    # Step 1: OCR
    ocr_result = extract_text(image_input)

    # Step 2: Coba regex kalau OCR reliable
    if ocr_result["is_reliable"]:
        regex_result = _parse_with_regex(ocr_result["raw_text"])

        # Step 3: Kalau regex cukup lengkap, langsung return
        if _validate_regex_result(regex_result):
            return {
                "status": "success",
                "ocr_confidence": ocr_result["confidence"],
                "data": regex_result
            }

    # Step 4: Fallback ke Gemini Vision
    print(f"[parser] OCR kurang reliable (confidence: {ocr_result['confidence']}), pakai Gemini Vision...")
    gemini_result = _parse_with_gemini(image_input)

    return {
        "status": "success",
        "ocr_confidence": ocr_result["confidence"],
        "data": gemini_result
    }