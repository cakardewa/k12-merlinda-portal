$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $PSScriptRoot
$SyncScript = Join-Path $RepoDir "scripts\sync_k12_to_github.ps1"

Get-ChildItem -Path (Join-Path $RepoDir "scripts") -Filter "*.ps1" -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

$TaskName = "K12_Merlinda_Portal_Sync"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$SyncScript`""

$Times = @("08:05", "12:05", "16:05", "20:05")
$Triggers = foreach ($t in $Times) {
    New-ScheduledTaskTrigger -Daily -At $t
}

$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Triggers -Settings $Settings -Description "Sinkronisasi portal Merlinda dan file konteks .md ke GitHub Pages pada 08:05, 12:05, 16:05, dan 20:05 WIB" -Force

Write-Host "[OK] Jadwal $TaskName terdaftar pada 08:05, 12:05, 16:05, dan 20:05 WIB."
