from transformers import pipeline
from typing import List, Dict

# load sekali saat startup, bukan tiap request
_classifier = None

CATEGORIES = [
    "food and beverages",
    "shopping and retail",
    "transportation",
    "education",
    "health and medical",
    "utilities and bills",
    "housing and furniture",
    "entertainment",
]

# mapping ke label yang dipakai di DB Wallee
CATEGORY_MAP = {
    "food and beverages": "food",
    "shopping and retail": "shopping",
    "transportation": "transport",
    "education": "education",
    "health and medical": "health",
    "utilities and bills": "utilities",
    "housing and furniture": "housing",
    "entertainment": "entertainment",
}

def get_classifier():
    global _classifier
    if _classifier is None:
        # model ringan, bagus untuk zero-shot
        _classifier = pipeline(
            "zero-shot-classification",
            model="facebook/bart-large-mnli",
            device=-1  # CPU; ganti ke 0 kalau ada GPU
        )
    return _classifier

def categorize_items(items: List[dict], store_name: str) -> Dict:
    classifier = get_classifier()
    category_totals = {}

    for item in items:
        # gabungkan nama item + nama toko untuk konteks lebih baik
        text = f"{item['name']} dari {store_name}"
        result = classifier(text, CATEGORIES, multi_label=False)

        top_label = result["labels"][0]
        top_score = result["scores"][0]
        category = CATEGORY_MAP[top_label]

        # akumulasi nominal per kategori
        item_total = item.get("total_price", 0)
        if category not in category_totals:
            category_totals[category] = 0
        category_totals[category] += item_total

        # simpan kategori di item juga
        item["category"] = category
        item["category_confidence"] = round(top_score, 3)

    # bangun summary kategori
    total_amount = sum(category_totals.values())
    categories_summary = [
        {
            "label": cat,
            "amount": amount,
            "percentage": round(amount / total_amount * 100, 1) if total_amount else 0
        }
        for cat, amount in category_totals.items()
    ]
    categories_summary.sort(key=lambda x: x["amount"], reverse=True)

    # kategori dominan = yang terbesar
    dominant = categories_summary[0]["label"] if categories_summary else "shopping"
    is_multi_category = len(categories_summary) > 1

    return {
        "dominant_category": dominant,
        "is_multi_category": is_multi_category,
        "categories": categories_summary,
    }