import json
import google.generativeai as genai
from dotenv import load_dotenv
import os
from .prompts import RECEIPT_PARSE_PROMPT

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-1.5-flash")

def parse_receipt(ocr_text: str) -> dict:
    prompt = RECEIPT_PARSE_PROMPT.format(ocr_text=ocr_text)

    response = model.generate_content(
        prompt,
        generation_config=genai.types.GenerationConfig(
            temperature=0.1,      # rendah = lebih deterministik
            max_output_tokens=2048,
        )
    )

    raw = response.text.strip()

    # bersihkan kalau ada markdown fence dari Gemini
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # fallback: coba ekstrak JSON dari dalam teks
        import re
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            data = json.loads(match.group())
        else:
            raise ValueError(f"Gemini tidak mengembalikan JSON valid: {raw}")

    # validasi field wajib
    _validate_and_fix(data)
    return data

def _validate_and_fix(data: dict):
    # pastikan total selalu ada
    if not data.get("total"):
        raise ValueError("Total tidak ditemukan di struk")

    # kalau tax null, hitung dari total - subtotal
    if data.get("tax") is None and data.get("subtotal"):
        data["tax"] = data["total"] - data["subtotal"]

    # pastikan subtotal ada
    if not data.get("subtotal") and data.get("items"):
        data["subtotal"] = sum(
            item.get("total_price", 0) for item in data["items"]
        )