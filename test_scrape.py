#!/usr/bin/python3
# Tes cepat fungsi inti scrape (tanpa jaringan). Jalankan: /usr/bin/python3 ~/.local/share/scrape/test_scrape.py
import importlib.machinery, importlib.util, os, sys, types, tempfile

SCRIPT = os.environ.get("SCRAPE") or next(
    (p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "scrape"),
                  os.path.expanduser("~/bin/scrape")) if os.path.exists(p)), "scrape")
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
# selector berbeda tidak boleh saling timpa cache
m.save_cache("https://x", "khusus A", sel="div.a")
assert m.load_cache("https://x", sel="div.a")["text"] == "khusus A"
assert m.load_cache("https://x")["text"] == "isi baru"
assert m.load_cache("https://x", sel="div.b") is None

# regresi: XHTML dengan deklarasi encoding XML tidak boleh bikin lxml meledak
XHTML = ('<?xml version="1.0" encoding="utf-8"?>\n<html xmlns="http://www.w3.org/1999/xhtml">'
         '<head><title>X</title></head><body><p>Halo dunia paragraf panjang.</p>'
         '<a href="/lain">lain</a></body></html>')
assert m.extract_selector(XHTML, "p", "https://a.com") == "Halo dunia paragraf panjang."
assert "https://a.com/lain" in m.extract_meta(XHTML, "https://a.com")["links"]
assert m.extract_tables(XHTML) == []

# regresi: dokumen kosong -> error jelas, bukan traceback
try:
    m.extract_meta("", "https://a.com")
    raise AssertionError("harusnya gagal")
except RuntimeError as e:
    assert "kosong" in str(e)

# regresi: selector CSS salah -> pesan jelas, skema non-http ditolak, tabel bertingkat tidak dobel
assert m.validate_selector("div.produk") is None
assert "tidak valid" in (m.validate_selector("div[[[") or "")
NS = types.SimpleNamespace(sel="div[[[", json=False, csv=False, links=False, diff=False)
out, err = m.scrape_one("https://contoh.com", NS)
assert err and "selector CSS tidak valid" in out, out
out, err = m.scrape_one("ftp://contoh.com/x", types.SimpleNamespace(sel=None, json=False, csv=False, links=False, diff=False))
assert err and "hanya mendukung http/https" in out, out
# skema huruf besar dinormalkan, tanpa skema -> https, skema lain ditolak
assert m.normalize_url("HTTPS://contoh.com/A") == ("https://contoh.com/A", None), m.normalize_url("HTTPS://contoh.com/A")
assert m.normalize_url("contoh.com/a") == ("https://contoh.com/a", None)
assert m.normalize_url("ftp://contoh.com")[1] is not None
assert m.slug(m.normalize_url("HTTPS://contoh.com/A")[0]) == "contoh.com_A", \
    m.slug(m.normalize_url("HTTPS://contoh.com/A")[0])
NESTED = ("<table><tr><td>luar1</td></tr><tr><td><table><tr><td>dalam</td></tr></table></td></tr>"
          "<tr><td>luar2</td></tr></table>")
assert m.extract_tables(NESTED) == [[["luar1"], ["dalam"], ["luar2"]],
                                    [["dalam"]]], m.extract_tables(NESTED)
tmp_out = os.path.join(tempfile.mkdtemp(), "u.md")
m.write_out("Caf\u00e9 \u4e2d\u6587", tmp_out)
assert open(tmp_out, encoding="utf-8").read() == "Caf\u00e9 \u4e2d\u6587\n"

# regresi: halaman latin-1 (header tanpa charset, charset cuma di <meta>) tidak boleh mojibake
import http.server, threading, subprocess, json, time
PAGE = ('<html><head><meta charset="iso-8859-1"><title>Caf\xe9</title></head><body><article><p>'
        + ("Halaman lama berbahasa Indonesia dengan huruf khusus caf\u00e9 dan \u00e8. " * 12)
        + "</p></article></body></html>").encode("latin-1")
HITS = {"n": 0}
LAST = {}


class _H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        LAST["headers"] = {k.lower(): v for k, v in self.headers.items()}
        if self.path == "/blip":
            HITS["n"] += 1
            if HITS["n"] == 1:
                self.send_response(503)
                self.end_headers()
                return
        if self.path == "/pdf":
            body = b"%PDF-1.4\n%binary\n"
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/anubis":
            # Anubis (proof-of-work) balas HTTP 200 berisi halaman challenge:
            # dulu ini lolos dan dilaporkan sebagai konten sah
            body = (b'<html><head><title>Making sure you\'re not a bot!</title></head><body>'
                    b'<script id="anubis_challenge" type="application/json">{"rules":{}}</script>'
                    b'<p>' + b'Please wait while we verify you. ' * 10 + b'</p></body></html>')
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/jsonly":
            # halaman cuma bilang "nyalakan JavaScript" (x.com, tokopedia): bukan isi
            body = (b'<html><head><title>Toko</title></head><body><noscript>'
                    b'Website ini memerlukan javascript untuk dapat ditampilkan.</noscript>'
                    b'<p>memerlukan javascript</p></body></html>')
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/404":
            # 404 tapi body tetap HTML berisi teks: dulu ini dilaporkan OK
            self.send_response(404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(PAGE)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), _H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    base = f"http://127.0.0.1:{port}"
    assert "caf\u00e9" in m.extract_markdown(m.fetch_http(base + "/"), base + "/")
    assert not m.extract_meta(m.fetch_http(base + "/"), base + "/")["links"]
    # 503 sekali -> diulang sekali dan berhasil
    assert "caf\u00e9" in m.extract_markdown(m.fetch_http(base + "/blip"), base + "/blip")
    assert HITS["n"] == 2, HITS
    # content-type bukan halaman web -> pesan jelas, bukan 'tidak berisi teks'
    ppdf = subprocess.run([sys.executable, SCRIPT, base + "/pdf", "--timeout", "5"],
                           capture_output=True, text=True)
    assert ppdf.returncode == 1 and "bukan halaman web" in ppdf.stderr, ppdf.stdout + ppdf.stderr

    # 404 dengan body HTML berisi teks -> harus GAGAL, bukan OK (dulu dilaporkan OK)
    p404 = subprocess.run([sys.executable, SCRIPT, base + "/404", "--timeout", "5"],
                          capture_output=True, text=True)
    assert p404.returncode == 1, (p404.returncode, p404.stdout, p404.stderr)
    assert "HTTP 404" in p404.stderr, p404.stderr
    # 404 tidak boleh buang waktu buka Chromium
    t404 = time.time()
    subprocess.run([sys.executable, SCRIPT, base + "/404", "--timeout", "5"], capture_output=True)
    assert time.time() - t404 < 3.5, "404 seharusnya tidak mencoba browser"

    # Anubis/proof-of-work: HTTP 200 tapi isinya halaman challenge -> harus GAGAL jelas,
    # bukan dilaporkan sebagai konten sah (lore.kernel.org begini)
    panu = subprocess.run([sys.executable, SCRIPT, base + "/anubis", "--timeout", "5"],
                          capture_output=True, text=True)
    assert panu.returncode == 1, (panu.returncode, panu.stdout, panu.stderr)
    assert "bot-check" in panu.stderr, panu.stderr

    # halaman "butuh JavaScript" juga bukan konten sah (x.com, tokopedia)
    pjs = subprocess.run([sys.executable, SCRIPT, base + "/jsonly", "--timeout", "5"],
                         capture_output=True, text=True)
    assert pjs.returncode == 1, (pjs.returncode, pjs.stdout, pjs.stderr)
    assert "butuh JavaScript" in pjs.stderr, pjs.stderr

    # header & cookie custom ikut terkirim, UA default tetap
    hdr = m.build_headers(["X-Uji: halo", "Authorization: Bearer abc"], "a=1; b=2")
    assert "caf\u00e9" in m.extract_markdown(m.fetch_http(base + "/", hdr, 5), base + "/")
    assert LAST["headers"].get("x-uji") == "halo", LAST
    assert LAST["headers"].get("authorization") == "Bearer abc", LAST
    assert LAST["headers"].get("cookie") == "a=1; b=2", LAST
    assert LAST["headers"].get("user-agent", "").startswith("Mozilla"), LAST
    try:
        m.build_headers(["bukan-header"])
        raise AssertionError("harusnya gagal")
    except ValueError:
        pass
    for bad_h in ([": x"], ["Na ma: x"], ["X: a\nb"]):
        try:
            m.build_headers(bad_h)
            raise AssertionError("harusnya gagal: " + repr(bad_h))
        except ValueError:
            pass
    try:
        m.build_headers(None, "a=1\r\nX-Evil: 1")
        raise AssertionError("harusnya gagal")
    except ValueError:
        pass

    # selector valid tapi tidak cocok -> pesan jelas, bukan 'halaman tidak berisi teks'
    ps = subprocess.run([sys.executable, SCRIPT, base + "/", "--sel", "td", "--timeout", "5"],
                         capture_output=True, text=True)
    assert ps.returncode == 1 and "tidak ada elemen yang cocok" in ps.stderr, ps.stdout + ps.stderr
    pbad2 = subprocess.run([sys.executable, SCRIPT, base + "/", "--header", ": x"],
                            capture_output=True, text=True)
    assert pbad2.returncode == 2 and "nama header tidak valid" in pbad2.stderr, pbad2.stderr

    # -o folder (dengan / atau folder yang sudah ada) -> file disusun di dalamnya
    d = tempfile.mkdtemp()
    pdir = subprocess.run([sys.executable, SCRIPT, base + "/", "-o", d + "/", "--json"],
                           capture_output=True, text=True)
    assert pdir.returncode == 0 and any(x.startswith("127.0.0.1") and x.endswith(".json")
                                        for x in os.listdir(d)), os.listdir(d)
    pdir2 = subprocess.run([sys.executable, SCRIPT, base + "/", "-o", d], capture_output=True, text=True)
    assert pdir2.returncode == 0 and any(x.startswith("127.0.0.1") and x.endswith(".md")
                                         for x in os.listdir(d)), os.listdir(d)
    # -o ke path yang tidak bisa ditulis -> pesan rapi, exit 1 (bukan traceback)
    pno = subprocess.run([sys.executable, SCRIPT, base + "/", "-o", "/proc/x/y.md"],
                          capture_output=True, text=True)
    assert pno.returncode == 1 and "GAGAL simpan" in pno.stderr, pno.stdout + pno.stderr
    assert "Traceback" not in pno.stderr, pno.stderr
    # file URL tidak ada -> pesan rapi, exit 1
    pmiss = subprocess.run([sys.executable, SCRIPT, "-f", os.path.join(d, "tidakada.txt")],
                            capture_output=True, text=True)
    assert pmiss.returncode == 1 and "GAGAL buka" in pmiss.stderr, pmiss.stdout + pmiss.stderr
    # kombinasi flag yang tidak masuk akal ditolak argparse
    pcomb = subprocess.run([sys.executable, SCRIPT, base + "/", "--links", "--sel", "a"],
                            capture_output=True, text=True)
    assert pcomb.returncode == 2 and "--sel tidak dipakai" in pcomb.stderr, pcomb.stderr
    # batch ke folder yang tidak bisa dibuat -> exit 1, tanpa traceback
    pbfail = subprocess.run([sys.executable, SCRIPT, "-f", os.path.join(tempfile.mkdtemp(), "u.txt")],
                             capture_output=True, text=True)
    assert pbfail.returncode == 1 and "Traceback" not in pbfail.stderr, pbfail.stderr

    # cache --diff rusak / folder cache tak bisa ditulis -> pesan rapi, bukan traceback
    import shutil as _sh
    cdir = tempfile.mkdtemp()
    env2 = {**os.environ, "SCRAPE_CACHE": cdir}
    pcache = subprocess.run([sys.executable, SCRIPT, base + "/", "--diff"], capture_output=True, text=True,
                             env=env2)
    assert pcache.returncode == 0, pcache.stderr
    broken = os.path.join(cdir, os.listdir(cdir)[0])
    with open(broken, "w") as f:
        f.write("{rusak")
    pcache2 = subprocess.run([sys.executable, SCRIPT, base + "/", "--diff"], capture_output=True, text=True,
                              env=env2)
    assert pcache2.returncode == 0 and "baseline" in pcache2.stdout, pcache2.stdout + pcache2.stderr
    # JSON valid tapi strukturnya salah (tanpa 'hash') -> jangan KeyError
    with open(broken, "w") as f:
        f.write('{"a": 1}')
    pcache3 = subprocess.run([sys.executable, SCRIPT, base + "/", "--diff"], capture_output=True, text=True,
                              env=env2)
    assert pcache3.returncode == 0 and "baseline" in pcache3.stdout, pcache3.stdout + pcache3.stderr
    assert "Traceback" not in pcache3.stderr, pcache3.stderr
    _sh.rmtree(cdir, ignore_errors=True)

    # header case-insensitive: user-agent kecil menimpa UA default, COOKIE + --cookie tidak dobel
    hdr_ci = m.build_headers(["user-agent: kecil", "COOKIE: x=1"], "y=2")
    assert list(hdr_ci) == ["user-agent", "Cookie"], hdr_ci
    merged = m._merge_headers({"User-Agent": "default", "Accept-Language": "id"}, hdr_ci)
    assert merged["user-agent"] == "kecil" and "User-Agent" not in merged, merged
    assert merged["Cookie"] == "y=2" and "COOKIE" not in merged, merged

    # timeout nan/inf/negatif ditolak; timeout valid diterima
    for bad_t in ("nan", "inf", "-1", "abc", "0"):
        pbt = subprocess.run([sys.executable, SCRIPT, base + "/", "--timeout", bad_t],
                              capture_output=True, text=True)
        assert pbt.returncode == 2, (bad_t, pbt.returncode, pbt.stderr)
    # URL dengan spasi/unicode di-encode; host IDN jadi punycode
    nu, ne = m.normalize_url("https://contoh.com/halaman dengan spasi?q=a b")
    assert ne is None and nu == "https://contoh.com/halaman%20dengan%20spasi?q=a%20b", nu
    nu2, _ = m.normalize_url("https://id.wikipedia.org/wiki/Kucing")
    assert nu2 == "https://id.wikipedia.org/wiki/Kucing", nu2
    nu3, _ = m.normalize_url("https://contoh.com/caf\u00e9")
    assert "%C3%A9" in nu3, nu3

    # -f + URL barengan ditolak; BOM dan komentar berspasi di daftar URL ditangani
    pboth = subprocess.run([sys.executable, SCRIPT, base + "/", "-f", os.path.join(cdir or tempfile.mkdtemp(), "x.txt")],
                            capture_output=True, text=True)
    assert pboth.returncode == 2 and "pilih salah satu" in pboth.stderr, pboth.stderr
    tmpb = tempfile.mkdtemp()
    urls_bom = os.path.join(tmpb, "urls.txt")
    with open(urls_bom, "w", encoding="utf-8-sig") as f:
        f.write("  # komentar pakai spasi\n" + base + "/\n")
    p_bom = subprocess.run([sys.executable, SCRIPT, "-f", urls_bom, "-o", os.path.join(tmpb, "out")],
                            capture_output=True, text=True)
    assert p_bom.returncode == 0, p_bom.stderr
    assert "GAGAL" not in p_bom.stderr, p_bom.stderr
    assert any(x.endswith(".md") for x in os.listdir(os.path.join(tmpb, "out"))), os.listdir(os.path.join(tmpb, "out"))
    # batch ringkasan.json memuat pesan error, bukan boolean true
    bad2 = os.path.join(tmpb, "bad.txt")
    with open(bad2, "w") as f:
        f.write("http://127.0.0.1:1/mati\n")
    p_bad = subprocess.run([sys.executable, SCRIPT, "-f", bad2, "-o", os.path.join(tmpb, "out2")],
                            capture_output=True, text=True)
    assert p_bad.returncode == 1, p_bad.returncode
    ring = json.load(open(os.path.join(tmpb, "out2", "ringkasan.json")))
    assert isinstance(ring[0]["error"], str) and "GAGAL" in ring[0]["error"], ring
    # mode interaktif membawa -o dari CLI dan menolak timeout nan
    pint_out = subprocess.run([sys.executable, SCRIPT, "-o", os.path.join(tmpb, "iout.md")],
                               input=base + "/\n/timeout nan\n/q\n", capture_output=True, text=True)
    assert "timeout tidak valid: nan" in pint_out.stdout, pint_out.stdout
    assert os.path.isfile(os.path.join(tmpb, "iout.md")), os.listdir(tmpb)
    # interaktif: /sel ditolak saat mode --links aktif, /links mematikan --sel
    pint2 = subprocess.run([sys.executable, SCRIPT],
                            input="/sel div.produk\n/links\n/sel a\n/q\n", capture_output=True, text=True)
    assert "--sel tidak dipakai bersama --links/--csv" in pint2.stdout, pint2.stdout
    assert "ok: /links" in pint2.stdout, pint2.stdout

    # --delay: nilai tidak valid ditolak, dan jeda benar-benar dipakai
    for bad_d in ("-1", "nan", "inf", "abc"):
        pbd = subprocess.run([sys.executable, SCRIPT, base + "/", "--delay", bad_d],
                              capture_output=True, text=True)
        assert pbd.returncode == 2 and "--delay" in pbd.stderr, (bad_d, pbd.returncode, pbd.stderr)
    tmpd = tempfile.mkdtemp()
    dlist = os.path.join(tmpd, "u.txt")
    with open(dlist, "w") as f:
        f.write(f"{base}/\n{base}/x\n{base}/y\n")
    t0 = time.time()
    p_fast = subprocess.run([sys.executable, SCRIPT, "-f", dlist, "-o", os.path.join(tmpd, "a"), "--delay", "0"],
                             capture_output=True, text=True)
    fast = time.time() - t0
    assert p_fast.returncode == 0, p_fast.stderr
    t0 = time.time()
    p_slow = subprocess.run([sys.executable, SCRIPT, "-f", dlist, "-o", os.path.join(tmpd, "b"), "--delay", "0.7"],
                             capture_output=True, text=True)
    slow = time.time() - t0
    assert p_slow.returncode == 0, p_slow.stderr
    assert slow - fast >= 1.2, (fast, slow)  # 2 jeda x 0.7s
    # satu URL: --delay tidak memperlambat apa pun
    t0 = time.time()
    subprocess.run([sys.executable, SCRIPT, base + "/", "--delay", "2"], capture_output=True)
    assert time.time() - t0 < 2, "delay tidak boleh berlaku untuk URL tunggal"

    # Ctrl-C saat menunggu -> pesan rapi, bukan traceback
    import signal as _sig, socket as _sock
    hang = _sock.socket()
    hang.bind(("127.0.0.1", 0))
    hang.listen(1)
    hport = hang.getsockname()[1]
    slow = subprocess.Popen([sys.executable, SCRIPT, f"http://127.0.0.1:{hport}/", "--timeout", "30"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    conn, _ = hang.accept()          # import selesai & sudah menunggu balasan
    conn.close()
    slow.send_signal(_sig.SIGINT)
    _, serr = slow.communicate(timeout=20)
    hang.close()
    assert slow.returncode == 130 and "dibatalkan" in serr and "Traceback" not in serr, (slow.returncode, serr)

    # 429 dites di luar (butuh server), 403 harus memuat petunjuk login/cookie
    assert "403" in m._short_err(RuntimeError("HTTP 403")) and "cookie" in m._short_err(RuntimeError("HTTP 403"))
    assert m._short_err(RuntimeError("Temporary failure in name resolution")) == "domain tidak ditemukan"
    pbad = subprocess.run([sys.executable, SCRIPT, base + "/", "--header", "bukan-header"],
                           capture_output=True, text=True)
    assert pbad.returncode == 2 and "Nama: Nilai" in pbad.stderr, pbad.stderr
    pt = subprocess.run([sys.executable, SCRIPT, base + "/", "--timeout", "0"],
                         capture_output=True, text=True)
    assert pt.returncode == 2 and "timeout" in pt.stderr, pt.stderr
    pv = subprocess.run([sys.executable, SCRIPT, "--version"], capture_output=True, text=True)
    assert pv.stdout.strip() == "scrape 1.2.8", pv.stdout
    pok = subprocess.run([sys.executable, SCRIPT, base + "/", "--header", "X-Uji: cli",
                           "--timeout", "5", "--json"], capture_output=True, text=True)
    assert pok.returncode == 0 and json.loads(pok.stdout)["title"] == "Caf\u00e9", pok.stdout + pok.stderr
    assert LAST["headers"].get("x-uji") == "cli", LAST

    # mode interaktif: /header /cookie /timeout /help
    pint = subprocess.run([sys.executable, SCRIPT], input="/header X-Uji: interaktif\n/cookie a=1\n"
                          "/timeout 5\n/help\n/q\n", capture_output=True, text=True)
    assert "header diset" in pint.stdout and "cookie diset" in pint.stdout, pint.stdout
    assert "timeout: 5.0 detik" in pint.stdout, pint.stdout

    # batch: dua URL beda query berslug sama tidak boleh saling timpa, error -> exit 1
    tmp = tempfile.mkdtemp()
    urls = os.path.join(tmp, "urls.txt")
    with open(urls, "w") as f:
        f.write(f"{base}/x?a=1\n{base}/x?a=2\n")
    outdir = os.path.join(tmp, "out")
    p = subprocess.run([sys.executable, SCRIPT, "-f", urls, "-o", outdir], capture_output=True, text=True)
    files = sorted(x for x in os.listdir(outdir) if x.endswith(".md") or x.endswith(".json"))
    assert p.returncode == 0, p.stderr
    assert len([x for x in files if x != "ringkasan.json"]) == 2, files

    bad = os.path.join(tmp, "bad.txt")
    with open(bad, "w") as f:
        f.write("http://127.0.0.1:1/mati\n")
    p2 = subprocess.run([sys.executable, SCRIPT, "-f", bad, "-o", os.path.join(tmp, "out2")],
                        capture_output=True, text=True)
    assert p2.returncode == 1, p2.returncode
finally:
    srv.shutdown()

print("SEMUA TES LULUS")
