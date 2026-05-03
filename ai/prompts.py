GEMINI_OCR_PROMPT = """
Kamu adalah sistem ekstraksi data struk belanja yang presisi.

Tugasmu: ekstrak semua informasi dari gambar struk ini dan kembalikan dalam format JSON.

Aturan:
- Return HANYA JSON, tidak ada teks lain, tidak ada markdown, tidak ada kode blok
- Semua harga dalam bentuk integer (angka bulat, tanpa titik/koma)
- Jika informasi tidak ditemukan, isi dengan null
- name setiap item harus dalam huruf kecil semua
- Jangan tebak informasi yang tidak ada di struk

Format output yang diharapkan:
{
  "merchant": "nama toko atau restoran",
  "date": "tanggal transaksi (format: YYYY-MM-DD jika bisa, atau string asli dari struk)",
  "time": "jam transaksi (HH:MM jika ada, null jika tidak ada)",
  "items": [
    {
      "name": "nama item dalam huruf kecil",
      "qty": 1,
      "price": 15000,
      "subtotal": 15000
    }
  ],
  "subtotal": 50000,
  "tax": 5000,
  "discount": 0,
  "total": 55000,
  "payment_method": "cash / debit / kredit / qris / null"
}
"""

GEMINI_CLASSIFY_PROMPT = """
Lihat gambar ini dan tentukan jenisnya.

Pilih SATU dari kategori berikut:
- "struk_fisik"   : struk cetak dari toko atau restoran fisik (Indomaret, alfamart, rumah makan, dll)
- "struk_digital" : struk dari kasir digital atau tablet POS (layout aplikasi, bukan kertas thermal)
- "bukti_banking" : screenshot bukti transaksi dari aplikasi mobile banking
                    (transfer berhasil, pembayaran QRIS berhasil, halaman detail mutasi, dll)
- "unknown"       : bukan salah satu di atas

Return HANYA satu kata dari pilihan di atas, tidak ada teks lain sama sekali.
"""


GEMINI_STRUK_FISIK_PROMPT = """
Kamu adalah sistem ekstraksi data struk belanja fisik dari toko atau restoran.

Ekstrak semua informasi dari gambar struk ini.
Return HANYA JSON dengan format berikut, tidak ada teks lain, tidak ada markdown:

{
  "merchant": "nama toko atau restoran",
  "date": "tanggal transaksi format YYYY-MM-DD, atau string asli dari struk jika tidak bisa dikonversi",
  "time": "jam transaksi format HH:MM, atau null jika tidak ada",
  "items": [
    {
      "name": "nama item dalam huruf kecil semua",
      "qty": 1,
      "price": 15000,
      "subtotal": 15000
    }
  ],
  "subtotal": 50000,
  "tax": 5000,
  "discount": 0,
  "total": 55000,
  "payment_method": "cash atau debit atau kredit atau qris atau null"
}

Aturan:
- Semua harga dalam integer (tanpa titik, koma, atau simbol Rp)
- qty dan price adalah harga per satuan, subtotal adalah qty x price
- Jika informasi tidak ada di struk, isi dengan null
- Jangan menebak informasi yang tidak terlihat jelas di gambar
- Skip baris yang bukan item (header, footer, nomor meja, kasir, dll)
"""


GEMINI_STRUK_DIGITAL_PROMPT = """
Kamu adalah sistem ekstraksi data struk dari aplikasi kasir digital atau tablet POS.

Struk digital biasanya punya layout yang lebih rapi dari struk kertas,
seringkali ada logo, nama kasir, nomor meja, dan format yang lebih modern.

Ekstrak semua informasi dari gambar ini.
Return HANYA JSON dengan format berikut, tidak ada teks lain, tidak ada markdown:

{
  "merchant": "nama toko atau restoran",
  "date": "tanggal transaksi format YYYY-MM-DD, atau string asli jika tidak bisa dikonversi",
  "time": "jam transaksi format HH:MM, atau null jika tidak ada",
  "items": [
    {
      "name": "nama item dalam huruf kecil semua",
      "qty": 1,
      "price": 15000,
      "subtotal": 15000
    }
  ],
  "subtotal": 50000,
  "tax": null,
  "discount": null,
  "total": 55000,
  "payment_method": "cash atau debit atau kredit atau qris atau null"
}

Aturan:
- Semua harga dalam integer (tanpa titik, koma, atau simbol Rp)
- qty dan price adalah harga per satuan, subtotal adalah qty x price
- Jika informasi tidak ada, isi dengan null
- Jangan menebak informasi yang tidak terlihat
"""


GEMINI_BUKTI_BANKING_PROMPT = """
Kamu adalah sistem ekstraksi data bukti transaksi dari aplikasi mobile banking.

Bukti transaksi mobile banking bisa berupa:
- Halaman "Transfer Berhasil" antar rekening
- Halaman "Pembayaran QRIS Berhasil"
- Halaman detail mutasi atau riwayat transaksi
- Screenshot dari aplikasi BCA, BRI, Mandiri, BNI, GoPay, OVO, Dana, dll

Ekstrak semua informasi yang tersedia dari gambar ini.
Return HANYA JSON dengan format berikut, tidak ada teks lain, tidak ada markdown:

{
  "merchant": "nama penerima, merchant, atau toko tujuan transaksi",
  "date": "tanggal transaksi format YYYY-MM-DD, atau string asli jika tidak bisa dikonversi",
  "time": "jam transaksi format HH:MM, atau null jika tidak ada",
  "items": [],
  "subtotal": null,
  "tax": null,
  "discount": null,
  "total": 150000,
  "payment_method": "transfer atau qris atau debit atau null",
  "bank_pengirim": "nama bank atau e-wallet pengirim, misal BCA atau GoPay",
  "bank_penerima": "nama bank atau e-wallet penerima jika ada, atau null",
  "no_referensi": "nomor referensi, RRN, atau kode transaksi jika ada, atau null",
  "keterangan": "berita transfer atau keterangan tambahan jika ada, atau null"
}

Aturan:
- Total dalam integer (tanpa titik, koma, atau simbol Rp)
- items selalu array kosong [] karena bukti banking tidak punya detail item
- Jika informasi tidak ada, isi dengan null
- Jangan menebak informasi yang tidak terlihat jelas
"""