#!/usr/bin/python3
# Tes cepat fungsi inti scrape (tanpa jaringan). Jalankan: /usr/bin/python3 ~/.local/share/scrape/test_scrape.py
import importlib.machinery, importlib.util, os, sys, types, tempfile

SCRIPT = os.environ.get("SCRAPE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "scrape")
loader = importlib.machinery.SourceFileLoader("scrape_mod", SCRIPT)
spec = importlib.util.spec_from_loader("scrape_mod", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

HTML = """<html><head><title>Judul Tes</title></head><body>
<nav><a href="/nav">Nav</a></nav>
<article><h1>Halo</h1><p>Paragraf pertama yang cukup panjang untuk tes ekstraksi teks utama.</p>
<p>Paragraf kedua juga ada di sini.</p></article>
<table><tr><th>Nama</th><th>Harga</th></tr><tr><td>Kopi</td><td>15000</td></tr></table>
<div class="produk">Produk A</div><div class="produk">Produk B</div>
<a href="/relatif">relatif</a><a href="javascript:void(0)">js</a>
</body></html>"""

meta = m.extract_meta(HTML, "https://contoh.com/hal")
assert meta["title"] in ("Judul Tes", "Halo"), meta
assert "https://contoh.com/relatif" in meta["links"], meta["links"]
assert not any(l.startswith("javascript:") for l in meta["links"])

assert m.extract_selector(HTML, "div.produk", "https://contoh.com") == "Produk A\n\nProduk B"
tables = m.extract_tables(HTML)
assert tables == [[["Nama", "Harga"], ["Kopi", "15000"]]], tables
assert m.slug("https://contoh.com/a/b?x=1") == "contoh.com_a_b"
assert m.extract_markdown(HTML, "https://contoh.com/hal").strip()

# diff cache
m.CACHE = tempfile.mkdtemp()
m.save_cache("https://x", "isi awal")
assert m.load_cache("https://x")["text"] == "isi awal"
m.save_cache("https://x", "isi baru")
assert m.load_cache("https://x")["text"] == "isi baru"

print("SEMUA TES LULUS")
