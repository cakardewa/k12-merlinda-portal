# watch_7_jabatan_realtime.ps1
# Memantau folder Dropbox/MERLINDA_DESK/06_DAILY_REPORTS secara realtime.
# Setiap ada file .md baru masuk dari 7 jabatan, langsung kompilasi JSON dan push ke GitHub Pages.

$ErrorActionPreference = "Stop"
$RepoDir = Split-Path -Parent $PSScriptRoot
$WatchFolder = "D:\K12 DRIVE\Laporan Sekretaris\MERLINDA_DESK\06_DAILY_REPORTS"

if (-not (Test-Path $WatchFolder)) {
    Write-Error "Folder tidak ditemukan: $WatchFolder"
}

$Watcher = New-Object System.IO.FileSystemWatcher
$Watcher.Path = $WatchFolder
$Watcher.Filter = "*.md"
$Watcher.IncludeSubdirectories = $false
$Watcher.EnableRaisingEvents = $true

Write-Host "[WATCHER AKTIF] Memantau laporan 7 jabatan di $WatchFolder ..."

$Action = {
    $name = $Event.SourceEventArgs.Name
    Write-Host "[DETEKSI BARU] File laporan masuk: $name ($(Get-Date -Format 'HH:mm:ss'))"
    Start-Sleep -Seconds 3
    Set-Location $using:RepoDir
    python .\scripts\parse_7_jabatan_feed.py
    git add data/7-jabatan-feed.json context/13-laporan-7-jabatan.md
    $hasChanges = git status --porcelain
    if ($hasChanges) {
        $ts = Get-Date -Format "yyyy-MM-dd HH:mm"
        git commit -m "Realtime sync 7 jabatan: $name ($ts WIB)"
        git push origin main
        Write-Host "[PUSH SUKSES] Halaman Ruang Pemilik terbarui secara realtime."
    }
}

Register-ObjectEvent $Watcher "Created" -Action $Action | Out-Null
Register-ObjectEvent $Watcher "Changed" -Action $Action | Out-Null

while ($true) {
    Start-Sleep -Seconds 10
}
