# K12-Agent Hub — Portal Harian Merlinda (`MERLINDA_DESK` Mirrored)

Portal web statis, feed JSON (`data/daily-feed.json`), dan 13 file konteks Markdown (`context/*.md`) yang menghubungkan **FOLDER KERJA Merlinda Sekretaris Pribadi**:
- **Utama:** `D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK`
- **Mirror Dropbox:** `C:\Users\Wicaksono Arie D\Dropbox\MERLINDA_DESK`

## Cara Deploy / Publish ke GitHub Pages (1 Perintah PowerShell)

1. Ekstrak arsip ini ke `D:\K12 DRIVE\Laporan Sekretaris\k12-merlinda-portal` (menimpa file lama).
2. Buka PowerShell di folder tersebut lalu jalankan:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\DEPLOY_MERLINDA_PORTAL.ps1
   ```
3. Skrip otomatis menarik pembaruan dari `MERLINDA_DESK`, membangun ulang `context/*.md` & `data/daily-feed.json`, mendaftarkan jadwal otomatis harian (`08:05`, `12:05`, `16:05`, `20:05` WIB), dan melakukan `git push origin main` ke `https://cakardewa.github.io/k12-merlinda-portal/`.
