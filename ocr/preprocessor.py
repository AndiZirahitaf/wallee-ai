import cv2
import numpy as np
from PIL import Image


def load_image(image_input):
    """
    Terima path string atau PIL Image, return numpy array (BGR).
    """
    if isinstance(image_input, str):
        img = cv2.imread(image_input)
        if img is None:
            raise ValueError(f"Gambar tidak ditemukan: {image_input}")
        return img
    elif isinstance(image_input, Image.Image):
        return cv2.cvtColor(np.array(image_input), cv2.COLOR_RGB2BGR)
    elif isinstance(image_input, np.ndarray):
        return image_input
    else:
        raise TypeError("Input harus path string, PIL Image, atau numpy array")


def to_grayscale(img):
    """Konversi ke grayscale."""
    if len(img.shape) == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def denoise(img):
    """
    Hilangkan noise dari gambar.
    Pakai fastNlMeansDenoising karena cocok untuk gambar dokumen.
    """
    return cv2.fastNlMeansDenoising(img, h=10, templateWindowSize=7, searchWindowSize=21)


def fix_contrast(img):
    """
    Perbaiki kontras dengan CLAHE (Contrast Limited Adaptive Histogram Equalization).
    Lebih baik dari equalizeHist biasa karena adaptif per region.
    """
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(img)


def binarize(img):
    """
    Ubah jadi hitam-putih (binarisasi) pakai Otsu thresholding.
    Otsu otomatis cari threshold optimal, cocok untuk struk dengan
    latar bervariasi.
    """
    _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binary


def deskew(img):
    """
    Luruskan gambar yang miring.
    Deteksi sudut kemiringan lewat momen gambar, lalu rotasi.
    """
    # Invert dulu agar teks jadi putih (momen lebih akurat)
    coords = np.column_stack(np.where(img > 0))
    if len(coords) < 10:
        return img  # terlalu sedikit piksel, skip

    angle = cv2.minAreaRect(coords)[-1]

    # Normalkan sudut ke rentang yang masuk akal
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle

    # Kalau kemiringan sangat kecil, skip rotasi
    if abs(angle) < 0.5:
        return img

    (h, w) = img.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(
        img, M, (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE
    )
    return rotated


def remove_borders(img):
    """
    Hapus border hitam di tepi gambar yang kadang muncul setelah rotasi
    atau dari foto yang tidak pas.
    """
    # Cari bounding box konten yang tidak hitam
    coords = cv2.findNonZero(img)
    if coords is None:
        return img
    x, y, w, h = cv2.boundingRect(coords)
    # Tambah sedikit padding
    pad = 5
    x = max(0, x - pad)
    y = max(0, y - pad)
    w = min(img.shape[1] - x, w + pad * 2)
    h = min(img.shape[0] - y, h + pad * 2)
    return img[y:y+h, x:x+w]


def upscale_if_small(img, min_width=1000):
    """
    Kalau gambar terlalu kecil, perbesar dulu.
    Tesseract bekerja lebih baik pada gambar yang cukup besar.
    """
    h, w = img.shape[:2]
    if w < min_width:
        scale = min_width / w
        new_w = int(w * scale)
        new_h = int(h * scale)
        img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
    return img


def preprocess(image_input) -> np.ndarray:
    """
    Pipeline preprocessing lengkap.
    Input  : path gambar (str) / PIL Image / numpy array
    Output : gambar numpy array siap masuk Tesseract
    
    Urutan:
    1. Load gambar
    2. Grayscale
    3. Upscale jika terlalu kecil
    4. Denoise
    5. Fix kontras (CLAHE)
    6. Binarisasi (Otsu)
    7. Deskew
    8. Remove border
    """
    img = load_image(image_input)
    img = to_grayscale(img)
    img = upscale_if_small(img)
    img = denoise(img)
    img = fix_contrast(img)
    img = binarize(img)
    img = deskew(img)
    img = remove_borders(img)
    return img


def preprocess_to_pil(image_input) -> Image.Image:
    """
    Sama seperti preprocess(), tapi return PIL Image.
    Dipakai langsung oleh Tesseract (pytesseract.image_to_string).
    """
    processed = preprocess(image_input)
    return Image.fromarray(processed)