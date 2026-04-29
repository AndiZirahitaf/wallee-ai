from pydantic import BaseModel
from typing import List, Optional

class Item(BaseModel):
    name: str
    qty: int
    unit_price: int
    total_price: int
    category: Optional[str] = None
    category_confidence: Optional[float] = None

class CategorySummary(BaseModel):
    label: str
    amount: int
    percentage: float

class ReceiptResponse(BaseModel):
    store_name: str
    date: Optional[str]
    items: List[Item]
    subtotal: int
    tax: Optional[int]
    total: int                      # ini yang ubah saldo
    currency: str
    dominant_category: str
    is_multi_category: bool
    categories: List[CategorySummary]