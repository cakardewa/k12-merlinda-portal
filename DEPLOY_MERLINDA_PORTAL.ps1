$ErrorActionPreference = "Continue"
$SourceDir = $PSScriptRoot
$TargetRepo = "D:\K12 DRIVE\Laporan Sekretaris\k12-merlinda-portal"
$RepoUrl = "https://github.com/cakardewa/k12-merlinda-portal.git"

Write-Host "=== DEPLOY & PUBLISH PORTAL MERLINDA (MERLINDA_DESK MIRRORED) ===" -ForegroundColor Cyan

if (-not (Test-Path $TargetRepo)) {
    New-Item -ItemType Directory -Force -Path $TargetRepo | Out-Null
}

# Salin pembaruan jika dijalankan dari folder ekstrak terpisah
if ($SourceDir -ne $TargetRepo) {
    Copy-Item -Path "$SourceDir\index.html" -Destination "$TargetRepo\index.html" -Force
    Copy-Item -Path "$SourceDir\README.md" -Destination "$TargetRepo\README.md" -Force
    Copy-Item -Path "$SourceDir\DEPLOY_MERLINDA_PORTAL.ps1" -Destination "$TargetRepo\DEPLOY_MERLINDA_PORTAL.ps1" -Force
    New-Item -ItemType Directory -Force -Path "$TargetRepo\data", "$TargetRepo\context", "$TargetRepo\scripts" | Out-Null
    Copy-Item -Path "$SourceDir\data\*" -Destination "$TargetRepo\data\" -Recurse -Force
    Copy-Item -Path "$SourceDir\context\*" -Destination "$TargetRepo\context\" -Recurse -Force
    Copy-Item -Path "$SourceDir\scripts\*" -Destination "$TargetRepo\scripts\" -Recurse -Force
}

Set-Location $TargetRepo

if (-not (Test-Path ".git")) {
    git init
    git branch -M main
    git remote add origin $RepoUrl
}

# Tarik kondisi terbaru dari GitHub terlebih dahulu
git fetch origin main
if ($LASTEXITCODE -eq 0) {
    git pull --rebase origin main
}

# Jalankan sinkronisasi penuh (termasuk modul statis + MERLINDA_DESK + push ke GitHub Pages)
& "$TargetRepo\scripts\sync_k12_to_github.ps1" -IncludeStatic

# Pastikan jadwal harian 08:05, 12:05, 16:05, 20:05 WIB terdaftar
& "$TargetRepo\scripts\setup_jadwal_k12.ps1"

Write-Host "[SELESAI] Portal Merlinda sudah dipublish ke https://cakardewa.github.io/k12-merlinda-portal/" -ForegroundColor Green

