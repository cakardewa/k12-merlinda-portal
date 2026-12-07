$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "=== 1. Mendaftarkan Jadwal Windows Task Scheduler (08:05, 12:05, 16:05, 20:05 WIB) ===" -ForegroundColor Cyan
if (Test-Path ".\scripts\setup_jadwal_k12.ps1") {
    & ".\scripts\setup_jadwal_k12.ps1"
}

Write-Host "`n=== 2. Menjalankan Sinkronisasi Portal, Konteks 7 Jabatan & Push ke GitHub Pages ===" -ForegroundColor Cyan
if (Test-Path ".\scripts\sync_k12_to_github.ps1") {
    & ".\scripts\sync_k12_to_github.ps1" -IncludeStatic
}

Write-Host "`n=== SELESAI! Portal https://cakardewa.github.io/k12-merlinda-portal/ telah diperbarui ===" -ForegroundColor Green
