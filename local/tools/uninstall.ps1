$root = Split-Path $PSScriptRoot -Parent
Unregister-ScheduledTask -TaskName "Job Finder daily search" -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item (Join-Path ([Environment]::GetFolderPath("Desktop")) "Job Finder.lnk") -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name like 'pythonw%'" | Where-Object { $_.CommandLine -match "jobfinder" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Write-Host "Daily search and desktop shortcut removed. You can now delete the folder: $root" -ForegroundColor Green
Read-Host "Press Enter to close"
