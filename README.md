# scrape

CLI kecil buat ambil isi halaman web jadi teks bersih. Cukup kasih link.

- HTTP dulu (`httpx`, UA Chrome). Kalau hasil kosong atau gagal → otomatis buka Chromium headless (`--dump-dom`), jadi halaman ber-JS tetap kebaca.
- Ekstraksi pakai `trafilatura`: nav, iklan, script kebuang, keluar markdown rapi.
- Tanpa argumen → mode interaktif (tempel link, lalu perintah `/json /csv /links /diff /sel /out /header /cookie /timeout /help /q`).

## Pasang

Butuh Linux, Python 3, dan Chromium/Chrome headless (dicari di `~/.hermes/tools/chromium-*/chrome-linux64/chrome`; bisa dioverride lewat env `SCRAPE_CHROME`).

```bash
pip install --user trafilatura httpx cssselect   # atau --break-system-packages
install -m755 scrape ~/bin/scrape                # ~/bin harus ada di PATH
scrape --help
```

## Pakai

```bash
scrape https://contoh.com/artikel          # markdown ke layar
scrape https://contoh.com --json           # {url,title,tanggal,situs,penulis,links,teks,via}
scrape https://contoh.com --sel ".produk"  # ambil elemen CSS tertentu saja
scrape https://contoh.com --csv            # semua <table> jadi CSV
scrape https://contoh.com --links          # daftar link absolut unik
scrape https://contoh.com --diff           # simpan baseline, lalu cetak unified diff kalau berubah
scrape https://contoh.com -o hasil.md      # simpan ke file
scrape https://contoh.com -o hasil/        # -o folder -> nama file otomatis (hasil/contoh.com.md)
scrape https://contoh.com --header "Authorization: Bearer x" --header "X-Api: 1"
scrape https://contoh.com --cookie "session=abc; user=1"
scrape https://contoh.com --timeout 30     # batas waktu per request (detik), default 15
scrape -f urls.txt -o out/                 # batch: satu file per URL + out/ringkasan.json
scrape -f urls.txt -o out/ --delay 0       # batch tanpa jeda (default 0.5 detik antar URL)
scrape                                     # mode interaktif
```

`via` di output `--json` menunjukkan jalur yang dipakai: `http` atau `browser`.
Cache `--diff` disimpan di `~/.cache/scrape/<sha1(url)>.json` (bisa dipindah lewat env `SCRAPE_CACHE`). Kalau file cache rusak, dianggap belum ada baseline.

Kalau server balas PDF/gambar/zip (`content-type` bukan halaman), langsung dilaporkan `bukan halaman web (content-type: ...)` tanpa buka Chromium. Skema URL huruf besar (`HTTPS://`) dinormalkan; URL tanpa skema otomatis diberi `https://`.

Halaman dibaca sebagai bytes lalu charset dideteksi dari HTML (jadi situs latin-1/Shift-JIS tidak jadi mojibake walau header tidak menyebut charset). Batch: URL dengan slug sama (beda query) dapat akhiran `-2`, `-3`; exit code 1 kalau ada URL yang gagal.

Kalau dapat 429/502/503/504, request diulang sekali setelah 1,5 detik. Hanya URL `http://` dan `https://` yang didukung; selector CSS dicek dulu sebelum fetch.

`--header` / `--cookie` hanya dikirim di jalur HTTP. Kalau halaman akhirnya dibuka lewat Chromium, muncul peringatan di stderr karena `--dump-dom` tidak membawa header custom. `--timeout` berlaku untuk request HTTP dan proses Chromium (minimal 5 detik untuk Chromium).

`-o` boleh menunjuk folder (path yang sudah ada atau diakhiri `/`) — file disimpan dengan nama otomatis di dalamnya. Gagal simpan / file daftar URL tidak ada dilaporkan rapi dengan exit 1, bukan traceback. Nama header kosong, nilai header berisi baris baru, dan cookie berisi baris baru ditolak (header injection).

Nama header tidak peka huruf besar-kecil: `--header "user-agent: ..."` menimpa User-Agent bawaan, dan `COOKIE:` + `--cookie` tidak menghasilkan dua header Cookie. `--timeout` harus angka positif wajar (nan/inf/0 ditolak). `--delay` harus angka >= 0 (nan/inf/negatif ditolak) dan hanya berlaku di mode `-f`; URL tunggal dan mode interaktif tidak pernah dijeda. Spasi dan huruf non-ASCII di path/query URL di-encode otomatis. File daftar URL boleh ada BOM UTF-8 dan komentar dengan spasi di depan; `-f` tidak bisa digabung dengan URL posisional. Cache `--diff` dipisah per selector. `-o` yang diberikan di mode interaktif ikut dipakai.

## Tes

```bash
python3 test_scrape.py     # tanpa jaringan; harus cetak SEMUA TES LULUS
```

## Batas yang diketahui

- Situs dengan proteksi bot berat (Cloudflare, CAPTCHA) tidak ditangani; tidak ada rotasi proxy/CAPTCHA solver. Halaman ber-login bisa lewat `--cookie`/`--header` selama isinya bisa diambil dengan HTTP biasa.
- `--diff` membandingkan teks markdown hasil ekstraksi; kalau halaman berubah karena iklan/acak, diff bisa ikut masuk.
- Chromium headless butuh `--no-sandbox` di sebagian mesin; skrip sudah memasangnya.
