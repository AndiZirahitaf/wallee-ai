import re
import json
import os
from PIL import Image
from google import genai
from dotenv import load_dotenv

from ocr.extractor import extract_text
from ai.prompts import (
    GEMINI_CLASSIFY_PROMPT,
    GEMINI_STRUK_FISIK_PROMPT,
    GEMINI_STRUK_DIGITAL_PROMPT,
    GEMINI_BUKTI_BANKING_PROMPT,
)

load_dotenv()


# ─────────────────────────────────────────────
# HELPER: load gambar
# ─────────────────────────────────────────────

def _load_pil(image_input) -> Image.Image:
    if isinstance(image_input, str):
        return Image.open(image_input)
    elif isinstance(image_input, Image.Image):
        return image_input
    else:
        raise TypeError("image_input harus path string atau PIL Image")


def _gemini_client():
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


# ─────────────────────────────────────────────
# STEP 1: IMAGE CLASSIFIER
# ─────────────────────────────────────────────

def _classify_image(image_input) -> str:
    """
    Deteksi jenis gambar sebelum parsing.

    Return:
        'struk_fisik'   → struk cetak toko/restoran
        'struk_digital' → struk kasir digital/tablet POS
        'bukti_banking' → bukti transaksi mobile banking
        'unknown'       → tidak dikenali
    """
    client = _gemini_client()
    pil_img = _load_pil(image_input)

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=[GEMINI_CLASSIFY_PROMPT, pil_img]
    )

    result = response.text.strip().lower()
    valid = ["struk_fisik", "struk_digital", "bukti_banking", "unknown"]

    if result not in valid:
        print(f"[classifier] Hasil tidak dikenali: '{result}', fallback ke unknown")
        return "unknown"

    return result


# ─────────────────────────────────────────────
# STEP 2A: REGEX PARSER (untuk struk fisik)
# ─────────────────────────────────────────────

def _parse_with_regex(raw_text: str) -> dict:
    lines = [l.strip() for l in raw_text.splitlines() if l.strip()]

    return {
        "merchant": _extract_merchant(lines),
        "date": _extract_date(raw_text),
        "time": _extract_time(raw_text),
        "items": _extract_items(lines),
        "subtotal": _extract_subtotal(raw_text),
        "tax": _extract_tax(raw_text),
        "discount": _extract_discount(raw_text),
        "total": _extract_total(raw_text),
        "payment_method": _extract_payment(raw_text),
        "source": "tesseract"
    }


def _extract_merchant(lines: list) -> str | None:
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
    skip_keywords = [
        'total', 'subtotal', 'pajak', 'tax', 'diskon', 'discount',
        'tunai', 'cash', 'kembalian', 'change', 'ppn', 'service',
        'thank', 'meja', 'tanggal', 'table', 'harga jual', 'kembali',
        'anda hemat', 'member', 'poin', 'npwp', 'alamat', 'telp',
        'kasir', 'operator', 'void', 'vc ', 'dpp', 'ppn'
    ]

    for line in lines:
        line_lower = line.lower()
        if any(kw in line_lower for kw in skip_keywords):
            continue

        match = price_pattern.match(line)
        if not match:
            continue

        raw_name = match.group(1).strip().lower()
        price_str = match.group(2).replace('.', '').replace(',', '')

        # Ekstrak qty dari nama (2x, 1x, ix → 1x)
        qty = 1
        qty_match = re.match(r'^([il1-9]\d*)\s*x\s+', raw_name, re.IGNORECASE)
        if qty_match:
            qty_raw = qty_match.group(1).replace('i', '1').replace('l', '1')
            try:
                qty = int(qty_raw)
            except ValueError:
                qty = 1
            raw_name = raw_name[qty_match.end():]

        # Filter nama yang terlalu pendek atau noise
        clean_name = raw_name.strip()
        if len(clean_name) < 3:
            continue

        try:
            price = int(price_str)
            if price < 100:
                continue
            items.append({
                "name": clean_name,
                "qty": qty,
                "price": price // qty if qty > 1 else price,
                "subtotal": price
            })
        except ValueError:
            continue

    return items


def _extract_subtotal(text: str) -> int | None:
    match = re.search(
        r'(?:subtotal|sub\s*total)\s*[:\s]*(?:rp\.?\s*)?(\d[\d.,]+)',
        text, re.IGNORECASE
    )
    if match:
        val = match.group(1).replace('.', '').replace(',', '')
        try:
            return int(val)
        except ValueError:
            pass
    return None


def _extract_tax(text: str) -> int | None:
    # Cari nominal (Tax 11% 312,950)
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

    # Fallback nominal langsung
    match = re.search(
        r'(?:pajak|ppn|tax|pb1)\s*[:\s]*(?:rp\.?\s*)?(\d[\d.,]+)',
        text, re.IGNORECASE
    )
    if match:
        val = match.group(1).replace('.', '').replace(',', '')
        try:
            v = int(val)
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
    return max(candidates) if candidates else None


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
    has_total = result.get("total") is not None
    has_items = len(result.get("items", [])) > 0
    return has_total or has_items


# ─────────────────────────────────────────────
# STEP 2B: GEMINI PARSER (universal)
# ─────────────────────────────────────────────

def _parse_with_gemini(image_input, prompt: str) -> dict:
    """
    Generic Gemini parser.
    Masing-masing tipe gambar pakai prompt yang berbeda.
    """
    client = _gemini_client()
    pil_img = _load_pil(image_input)

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=[prompt, pil_img]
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
    Pipeline utama dengan image classification + routing.

    Alur:
    1. Classify jenis gambar via Gemini
    2. struk_fisik   → Tesseract + regex dulu, fallback Gemini
    3. struk_digital → langsung Gemini (layout app lebih kompleks)
    4. bukti_banking → langsung Gemini (struktur banking berbeda)
    5. unknown       → return error informatif ke user
    """

    # ── Step 1: Classify ──
    image_type = _classify_image(image_input)
    print(f"[parser] Jenis gambar: {image_type}")

    # ── Step 2: Route ──

    if image_type == "struk_fisik":
        ocr_result = extract_text(image_input)

        if ocr_result["is_reliable"]:
            regex_result = _parse_with_regex(ocr_result["raw_text"])
            if _validate_regex_result(regex_result):
                return {
                    "status": "success",
                    "image_type": image_type,
                    "ocr_confidence": ocr_result["confidence"],
                    "data": regex_result
                }

        # Fallback Gemini
        print(f"[parser] Tesseract kurang reliable (confidence: {ocr_result['confidence']}), pakai Gemini...")
        gemini_result = _parse_with_gemini(image_input, GEMINI_STRUK_FISIK_PROMPT)
        return {
            "status": "success",
            "image_type": image_type,
            "ocr_confidence": ocr_result["confidence"],
            "data": gemini_result
        }

    elif image_type == "struk_digital":
        # Layout kasir digital terlalu bervariasi untuk regex
        # Langsung Gemini lebih reliable
        gemini_result = _parse_with_gemini(image_input, GEMINI_STRUK_DIGITAL_PROMPT)
        return {
            "status": "success",
            "image_type": image_type,
            "ocr_confidence": None,
            "data": gemini_result
        }

    elif image_type == "bukti_banking":
        # Bukti banking punya field khusus (bank_pengirim, no_referensi, dll)
        # Langsung Gemini karena format tiap bank berbeda-beda
        gemini_result = _parse_with_gemini(image_input, GEMINI_BUKTI_BANKING_PROMPT)
        return {
            "status": "success",
            "image_type": image_type,
            "ocr_confidence": None,
            "data": gemini_result
        }

    else:
        # Unknown — beri tahu user dengan pesan yang jelas
        return {
            "status": "error",
            "image_type": "unknown",
            "ocr_confidence": None,
            "message": "Gambar tidak dikenali sebagai struk atau bukti transaksi. Pastikan gambar jelas dan merupakan struk belanja atau bukti pembayaran."
        }