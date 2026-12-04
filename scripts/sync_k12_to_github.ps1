<#
.SYNOPSIS
  Sinkronisasi modul AKTIF & STATIS dari K12 Drive dan K12-Agent Dashboard ke GitHub Pages.
  Kompatibel dengan Windows 11 PowerShell 5.1 pada GMKtec NucBox K12.
#>
param(
    [switch]$IncludeStatic = $false,
    [string]$CommitMessage = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== K12-Agent -> GitHub Portal Sync ===" -ForegroundColor Cyan

# 1. Salin modul AKTIF lokal dari D:\K12 DRIVE
$ActiveCopies = @(
    @{ Src = "D:\K12 DRIVE\K12 Health Sync\health_tracker.html"; Dst = "$RepoRoot\modules\health_tracker.html" },
    @{ Src = "D:\K12 DRIVE\Smart Home - TT45\smart_home_tt45.html"; Dst = "$RepoRoot\modules\smart_home_tt45.html" }
)

foreach ($item in $ActiveCopies) {
    if (Test-Path $item.Src) {
        $dstDir = Split-Path -Parent $item.Dst
        if (-not (Test-Path $dstDir)) { New-Item -ItemType Directory -Path $dstDir -Force | Out-Null }
        Copy-Item -Path $item.Src -Destination $item.Dst -Force
        Write-Host "[AKTIF] Disalin: $($item.Src)" -ForegroundColor Green
    } else {
        Write-Warning "[SKIP] File sumber tidak ditemukan: $($item.Src)"
    }
}

# 2. Salin modul STATIS jika diminta (-IncludeStatic) atau jika belum ada
$StaticCopies = @(
    @{ Src = "D:\K12 DRIVE\Perpustakaan Digital\index.html"; Dst = "$RepoRoot\modules\perpustakaan-digital\index.html" },
    @{ Src = "D:\K12 DRIVE\SongList\songlist-hits-2020-2026.html"; Dst = "$RepoRoot\modules\songlist-hits-2020-2026.html" }
)

foreach ($item in $StaticCopies) {
    if ($IncludeStatic -or -not (Test-Path $item.Dst)) {
        if (Test-Path $item.Src) {
            $dstDir = Split-Path -Parent $item.Dst
            if (-not (Test-Path $dstDir)) { New-Item -ItemType Directory -Path $dstDir -Force | Out-Null }
            Copy-Item -Path $item.Src -Destination $item.Dst -Force
            Write-Host "[STATIS] Disalin: $($item.Src)" -ForegroundColor Yellow
        } else {
            Write-Warning "[SKIP] File statis tidak ditemukan: $($item.Src)"
        }
    }
}

# 3. Perbarui data/daily-feed.json menggunakan Python
python "$RepoRoot\scripts\build_daily_feed.py"

# 4. Commit & Push ke GitHub jika ada perubahan
$status = git status --porcelain
if ([string]::IsNullOrWhiteSpace($status)) {
    Write-Host "Tidak ada perubahan baru untuk di-push." -ForegroundColor Gray
    exit 0
}

if ([string]::IsNullOrWhiteSpace($CommitMessage)) {
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm"
    $CommitMessage = "chore(k12-sync): auto update portal Merlinda ($timestamp WIB)"
}

git add .
git commit -m $CommitMessage
git push origin main

Write-Host "[SUKSES] Portal GitHub berhasil diperbarui untuk Merlinda!" -ForegroundColor Green
