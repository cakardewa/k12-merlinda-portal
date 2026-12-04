# K12-Agent Hub — Portal Harian Merlinda

Portal web statis + feed JSON terstruktur (`data/daily-feed.json`) yang menyatukan modul **AKTIF** (update terjadwal harian) dan **STATIS** dari K12-Agent Dashboard GMKtec NucBox K12 agar mudah diakses oleh **Merlinda** (Gemini Live, ChatGPT, Grok, dan Claude melalui Voice Chat) di GitHub Pages dan folder kerja **`D:\K12 DRIVE\Laporan Sekretaris`**.

## Langkah Setup di GMKtec NucBox K12 (Windows 11 / PowerShell 5.1)

1. Ekstrak folder ini ke dalam folder kerja Merlinda saat ini:
   **`D:\K12 DRIVE\Laporan Sekretaris\k12-merlinda-portal`**
2. Hubungkan ke repository GitHub Anda (jalankan di PowerShell pada folder tersebut):
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   cd "D:\K12 DRIVE\Laporan Sekretaris\k12-merlinda-portal"
   git init
   git branch -M main
   git remote add origin https://github.com/cakardewa/k12-merlinda-portal.git
   ```
3. Jalankan sinkronisasi perdana (termasuk file **STATIS**):
   ```powershell
   .\scripts\sync_k12_to_github.ps1 -IncludeStatic
   ```
4. Aktifkan **GitHub Pages** di Settings repository -> Pages -> Source: **GitHub Actions**.
5. Daftarkan jadwal update otomatis harian (08:05, 12:05, 16:05, 20:05 WIB):
   ```powershell
   .\scripts\setup_jadwal_k12.ps1
   ```
