import os
import json
import pickle
import numpy as np
import tensorflow as tf
from tensorflow.keras.preprocessing.sequence import pad_sequences


# ─────────────────────────────────────────────
# Custom Layer — harus didefinisikan ulang
# supaya model bisa di-load
# ─────────────────────────────────────────────

class L2NormalizationLayer(tf.keras.layers.Layer):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def call(self, inputs):
        return tf.math.l2_normalize(inputs, axis=-1)

    def get_config(self):
        return super().get_config()


def weighted_categorical_crossentropy(y_true, y_pred):
    num_classes = 7
    weights = tf.constant([1.2, 1.5, 0.8, 2.0, 1.0, 1.5, 1.2], dtype=tf.float32)
    y_true_one_hot = tf.one_hot(tf.cast(y_true, tf.int32), depth=num_classes)
    loss = tf.keras.losses.categorical_crossentropy(y_true_one_hot, y_pred)
    weight_per_sample = tf.reduce_sum(y_true_one_hot * weights, axis=-1)
    return tf.reduce_mean(loss * weight_per_sample)


# ─────────────────────────────────────────────
# Load model & tools (lazy load — load sekali)
# ─────────────────────────────────────────────

_model = None
_tokenizer = None
_label_encoder = None
_config = None

BASE_DIR = os.path.dirname(__file__)


def _load_assets():
    global _model, _tokenizer, _label_encoder, _config

    if _model is not None:
        return  # udah di-load sebelumnya, skip

    model_path = os.path.join(BASE_DIR, "model_kategorisasi.keras")
    tokenizer_path = os.path.join(BASE_DIR, "tokenizer.pkl")
    encoder_path = os.path.join(BASE_DIR, "label_encoder.pkl")
    config_path = os.path.join(BASE_DIR, "model_config.json")

    _model = tf.keras.models.load_model(
        model_path,
        custom_objects={
            "L2NormalizationLayer": L2NormalizationLayer,
            "weighted_categorical_crossentropy": weighted_categorical_crossentropy
        }
    )

    with open(tokenizer_path, "rb") as f:
        _tokenizer = pickle.load(f)

    with open(encoder_path, "rb") as f:
        _label_encoder = pickle.load(f)

    with open(config_path, "r") as f:
        _config = json.load(f)

    print("[categorizer] Model loaded!")


# ─────────────────────────────────────────────
# Fungsi utama: predict_category
# ─────────────────────────────────────────────

def predict_category(deskripsi: str, threshold: float = 0.5) -> dict:
    """
    Prediksi kategori dari nama item transaksi.

    Input  : string nama item (misal: "t-bone 500gr")
    Output : dict {kategori, confidence, reliable}

    reliable = False kalau confidence di bawah threshold
    → artinya model tidak yakin, bisa ditampilkan sebagai
      "kategori tidak diketahui" di frontend
    """
    _load_assets()

    teks = deskripsi.lower().strip()
    seq = _tokenizer.texts_to_sequences([teks])
    padded = pad_sequences(seq, maxlen=_config["max_len"], padding='post')

    pred = _model.predict(padded, verbose=0)
    confidence = float(pred.max())
    kategori = _label_encoder.inverse_transform([pred.argmax()])[0]

    return {
        "kategori": kategori,
        "confidence": round(confidence, 4),
        "reliable": confidence >= threshold
    }


def predict_items(items: list, threshold: float = 0.5) -> list:
    """
    Prediksi kategori untuk list of items sekaligus.
    Dipakai setelah OCR parsing — tiap item dapat field 'kategori'.

    Input  : list of dict dari hasil parsing
             [{"name": "t-bone 500gr", "qty": 2, "price": 500000, ...}]
    Output : list yang sama tapi tiap item ada tambahan field 'kategori'
    """
    _load_assets()

    result = []
    for item in items:
        name = item.get("name", "")
        if not name:
            item["kategori"] = None
            result.append(item)
            continue

        pred_result = predict_category(name, threshold)

        # Kalau tidak reliable, set kategori null
        # → frontend tampilkan dropdown kosong, user pilih sendiri
        item["kategori"] = pred_result["kategori"] if pred_result["reliable"] else None
        item["kategori_confidence"] = pred_result["confidence"]
        result.append(item)

    return result