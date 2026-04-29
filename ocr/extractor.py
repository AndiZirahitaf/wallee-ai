import pytesseract
from PIL import Image
import numpy as np
import cv2
from .preprocessor import preprocess_image

def extract_text(image_bytes: bytes) -> str:
    # pre-process dulu
    processed = preprocess_image(image_bytes)

    # convert numpy array → PIL Image untuk pytesseract
    pil_image = Image.fromarray(processed)

    # config: PSM 4 = assume satu kolom teks (cocok untuk struk)
    custom_config = r'--oem 3 --psm 4 -l ind+eng'

    text = pytesseract.image_to_string(pil_image, config=custom_config)
    return text.strip()