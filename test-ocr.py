import json

import pytesseract
from PIL import Image
import re

# =========================
# CONFIG (WINDOWS ONLY)
# =========================
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


# =========================
# OCR FUNCTION
# =========================
def extract_text_from_image(image_path):
    """
    Fungsi untuk membaca teks dari gambar struk menggunakan OCR.
    
    Params:
        image_path (str): path ke file gambar
    
    Return:
        str: hasil teks dari OCR
    """
    image = Image.open(image_path)
    text = pytesseract.image_to_string(image)
    return text


# =========================
# CLEANING FUNCTION
# =========================
def clean_text(text):
    """
    Membersihkan teks OCR:
    - perbaiki typo umum
    - normalisasi format
    """
    text = text.lower()

    replacements = {
        "ix": "1x",
        "l x": "1x",
        "i x": "1x",
        "rp.": "rp",
        "rp ": "rp",
    }

    for k, v in replacements.items():
        text = text.replace(k, v)

    return text

# =========================
# PARSE ITEMS
# =========================
# def extract_items(text):
#     """
#     Mengambil daftar item dari teks struk.
#     Format yang dicari:
#     '2x Nama Barang 100,000'
    
#     Params:
#         text (str): cleaned OCR text
    
#     Return:
#         list: daftar item (dict)
#     """
#     lines = text.split("\n")
#     items = []

#     for line in lines:
#         # skip baris yang bukan item
#         if any(keyword in line.lower() for keyword in ["total", "subtotal", "tax"]):
#             continue

#         # regex untuk ambil qty, nama, harga
#         match = re.search(r'(\d+)x\s+(.*?)\s+(\d{1,3}(?:,\d{3})+)', line)

#         if match:
#             qty = int(match.group(1))
#             name = match.group(2).strip()
#             price = int(match.group(3).replace(",", ""))

#             items.append({
#                 "name": name,
#                 "qty": qty,
#                 "price": price
#             })

#     return items

def extract_items(text):
    """
    Parsing item dengan pendekatan fleksibel:
    - ambil harga dari belakang
    - sisanya dianggap nama
    """
    lines = text.split("\n")
    items = []

    for line in lines:
        line = line.strip()

        if not line:
            continue

        # skip non-item
        if any(k in line for k in ["total", "subtotal", "tax", "thank", "tanggal"]):
            continue

        price = extract_price(line)

        if price:
            qty = extract_qty(line)

            # hapus harga dari string
            name_part = re.sub(r'(\d{1,3}(?:[.,]\d{3})+)', '', line)

            # hapus qty
            name_part = re.sub(r'(\d+\s*x|x\s*\d+)', '', name_part)

            name = name_part.strip()

            # filter noise
            if len(name) > 2:
                items.append({
                    "name": name.title(),
                    "qty": qty,
                    "price": price
                })

    return items

# =========================
# PARSE TOTAL
# =========================
def extract_total(text):
    """
    Ambil total:
    - cari kata 'total'
    - fallback ke angka terbesar
    """
    match = re.search(r'total\s+(\d{1,3}(?:[.,]\d{3})+)', text)
    if match:
        return int(match.group(1).replace(".", "").replace(",", ""))

    # fallback
    all_prices = re.findall(r'(\d{1,3}(?:[.,]\d{3})+)', text)
    if all_prices:
        numbers = [int(x.replace(".", "").replace(",", "")) for x in all_prices]
        return max(numbers)

    return None

# =========================
# EXTRACT PRICE DARI LINE
# =========================
def extract_price(line):
    """
    Ambil angka terakhir dalam baris (biasanya harga)
    """
    matches = re.findall(r'(\d{1,3}(?:[.,]\d{3})+)', line)

    if matches:
        price_str = matches[-1]
        price = int(price_str.replace(".", "").replace(",", ""))
        return price

    return None

# =========================
# EXTRACT QTY
# =========================
def extract_qty(line):
    """
    Ambil quantity dari berbagai format:
    - 2x
    - 2 x
    - x2
    """
    match = re.search(r'(\d+)\s*x', line)
    if match:
        return int(match.group(1))

    match = re.search(r'x\s*(\d+)', line)
    if match:
        return int(match.group(1))

    return 1  # default

# =========================
# PARSE DATE
# =========================
def extract_date(text):
    """
    Support:
    - 21/02/2024
    - 2024-02-21
    """
    match = re.search(r'\d{2}/\d{2}/\d{4}', text)
    if match:
        return match.group()

    match = re.search(r'\d{4}-\d{2}-\d{2}', text)
    if match:
        return match.group()

    return None


# =========================
# PARSE STORE NAME
# =========================
def extract_store(lines):
    """
    Ambil 1-2 baris pertama yang bukan angka
    """
    candidates = []

    for line in lines[:5]:
        if not any(char.isdigit() for char in line):
            if len(line.strip()) > 3:
                candidates.append(line.strip())

    return " ".join(candidates[:2])

# =========================
# MAIN PARSER FUNCTION
# =========================
def parse_receipt(text):
    text = clean_text(text)
    lines = text.split("\n")

    return {
        "store": extract_store(lines),
        "date": extract_date(text),
        "total": extract_total(text),
        "items": extract_items(text)
    }


# =========================
# RUN PROGRAM
# =========================
if __name__ == "__main__":
    # Ganti dengan path gambar kamu
    image_path = "struk.png"

    # Step 1: OCR
    raw_text = extract_text_from_image(image_path)
    print("=== OCR RESULT ===")
    print(raw_text)

    # Step 2: Parsing
    parsed = parse_receipt(raw_text)

    print("\n=== PARSED RESULT ===")
    print(json.dumps(parsed, indent=2))