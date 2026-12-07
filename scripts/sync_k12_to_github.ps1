param(
    [switch]$IncludeStatic
)

$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $PSScriptRoot
Set-Location $RepoDir

$K12Drive = "D:\K12 DRIVE"
$ModulesDir = Join-Path $RepoDir "modules"
New-Item -ItemType Directory -Force -Path $ModulesDir | Out-Null

# 1. Salin modul AKTIF harian dari K12 Drive
$ActiveCopies = @(
    @{ Src = "$K12Drive\K12 Health Sync\health_tracker.html"; Dst = "$ModulesDir\health_tracker.html" },
    @{ Src = "$K12Drive\Smart Home - TT45\smart_home_tt45.html"; Dst = "$ModulesDir\smart_home_tt45.html" },
    @{ Src = "$K12Drive\Peluang Penghasilan\paviliun-kasih-monetisasi-terpadu-final-70-referensi-v3.html"; Dst = "$ModulesDir\paviliun-kasih-monetisasi-terpadu-final-70-referensi-v3.html" }
)

foreach ($item in $ActiveCopies) {
    if (Test-Path $item.Src) {
        Copy-Item -Path $item.Src -Destination $item.Dst -Force
    }
}

# 2. Salin modul STATIS jika -IncludeStatic dipakai
if ($IncludeStatic) {
    $PerpusSrc = "$K12Drive\Perpustakaan Digital\index.html"
    if (Test-Path $PerpusSrc) {
        New-Item -ItemType Directory -Force -Path "$ModulesDir\perpustakaan-digital" | Out-Null
        Copy-Item -Path $PerpusSrc -Destination "$ModulesDir\perpustakaan-digital\index.html" -Force
    }
    $SongSrc = "$K12Drive\SongList\songlist-hits-2020-2026.html"
    if (Test-Path $SongSrc) {
        Copy-Item -Path $SongSrc -Destination "$ModulesDir\songlist-hits-2020-2026.html" -Force
    }
}

# 3. Jalankan generator konteks Markdown (.md) + pembaruan daily-feed.json
if (Test-Path ".\scripts\generate_merlinda_md_contexts.py") {
    python .\scripts\generate_merlinda_md_contexts.py
}

# 4. Bersihkan file README sementara jika ada agar repo rapi
if (Test-Path ".\README_UPDATE_7_JABATAN.txt") {
    Remove-Item ".\README_UPDATE_7_JABATAN.txt" -Force
}

# 5. Stage dan push perubahan ke GitHub Pages
git add index.html data/daily-feed.json context/ modules/ scripts/ DEPLOY_MERLINDA_PORTAL.ps1
$status = git status --porcelain
if ($status) {
    $ts = Get-Date -Format "yyyy-MM-dd HH.mm"
    git commit -m "Sync MERLINDA_DESK & portal Merlinda ($ts WIB)"
    git pull --rebase origin main
    git push origin main
    Write-Host "[OK] Sinkronisasi MERLINDA_DESK & portal berhasil dipush ke GitHub Pages."
} else {
    Write-Host "[INFO] Tidak ada perubahan baru untuk dipush."
}
