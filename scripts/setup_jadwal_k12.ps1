<#
.SYNOPSIS
  Mendaftarkan jadwal otomatis harian di Windows Task Scheduler (08:00, 12:00, 16:00, 20:00 WIB)
  agar selaras dengan SASI WhatsApp Feed.
#>
$RepoRoot = Split-Path -Parent $PSScriptRoot
$SyncScript = "$RepoRoot\scripts\sync_k12_to_github.ps1"
$TaskName = "K12_Merlinda_GitHub_Sync"

$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$SyncScript`""

$Triggers = @(
    (New-ScheduledTaskTrigger -Daily -At "08:05AM"),
    (New-ScheduledTaskTrigger -Daily -At "12:05PM"),
    (New-ScheduledTaskTrigger -Daily -At "04:05PM"),
    (New-ScheduledTaskTrigger -Daily -At "08:05PM")
)

$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Triggers -Settings $Settings -Description "Auto-publish K12-Agent Dashboard data ke GitHub Pages untuk Merlinda" -Force

Write-Host "[OK] Task '$TaskName' terjadwal setiap hari pukul 08:05, 12:05, 16:05, dan 20:05." -ForegroundColor Green
