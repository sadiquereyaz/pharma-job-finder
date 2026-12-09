# Job Finder setup for Windows. Run through "1 - Setup (run once).bat".
$ErrorActionPreference = "Continue"  # native tools write progress to stderr; exit codes are checked instead
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
function Say($t, $c = "Cyan") { Write-Host ""; Write-Host $t -ForegroundColor $c }
function Fail($t) { Write-Host ""; Write-Host $t -ForegroundColor Red; Read-Host "Press Enter to close"; exit 1 }

Say "Job Finder setup. This takes about 5-10 minutes. Keep this window open."

# ---------------------------------------------------------------- 1. Python
Say "Step 1 of 5: checking for Python..."
$py = $null
# Only accept Python 3.10 or newer (other programs sometimes bundle an old Python 2).
$check = "import sys; assert sys.version_info >= (3, 10); print(sys.executable)"
function Try-Py([string]$exe, [string[]]$pre) {
    try {
        $out = & $exe @pre -c $check 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) {
            $p = ("" + $out).Trim()
            if ((Test-Path $p) -and ($p -notmatch "WindowsApps")) { return $p }
        }
    } catch {}
    return $null
}
function Find-Python {
    foreach ($v in @("-3.13", "-3.12", "-3.11", "-3.10", "-3")) { $r = Try-Py "py" @($v); if ($r) { return $r } }
    foreach ($n in @("python3", "python")) { $r = Try-Py $n @(); if ($r) { return $r } }
    $dirs = @((Join-Path $env:LOCALAPPDATA "Programs\Python"), $env:ProgramFiles)
    foreach ($d in $dirs) {
        if (-not (Test-Path $d)) { continue }
        foreach ($f in (Get-ChildItem $d -Directory -Filter "Python3*" -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
            $r = Try-Py (Join-Path $f.FullName "python.exe") @(); if ($r) { return $r }
        }
    }
    return $null
}
$py = Find-Python
if (-not $py) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Say "Python 3 not found. Installing Python 3.12 (free, from python.org)..."
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        $py = Find-Python
    }
    if (-not $py) {
        Start-Process "https://www.python.org/downloads/windows/"
        Fail "Python 3 is needed. Install it from the page that just opened (big yellow 'Download Python' button). On the first installer screen, tick 'Add python.exe to PATH'. Then run setup again."
    }
}
Write-Host "Using Python: $py"

# ---------------------------------------------------------------- 2. App + browser
Say "Step 2 of 5: installing the job finder and its browser (about 200 MB)..."
if ((Test-Path ".venv") -and -not (Test-Path ".venv\Scripts\python.exe")) { Remove-Item ".venv" -Recurse -Force }  # half-made by an earlier try
if (-not (Test-Path ".venv\Scripts\python.exe")) { & $py -m venv .venv; if ($LASTEXITCODE) { Fail "Could not create the app folder (.venv) with $py" } }
$vpy = Join-Path $root ".venv\Scripts\python.exe"
$vpyw = Join-Path $root ".venv\Scripts\pythonw.exe"
& $vpy -m pip install --upgrade pip --quiet --disable-pip-version-check
& $vpy -m pip install -r requirements.txt --quiet --disable-pip-version-check
if ($LASTEXITCODE) { Fail "Installing failed. Check the internet connection and run setup again." }
& $vpy -m playwright install chromium
if ($LASTEXITCODE) { Fail "Downloading the browser failed. Check the internet connection and run setup again." }
& $vpy -c "from jobfinder import settings; settings.load()" | Out-Null

# ---------------------------------------------------------------- 3. AI (optional)
Say "Step 3 of 5: free AI (optional)"
Write-Host "Gemini helps read difficult careers pages. (The job fit score uses Ollama on this laptop only.)"
Write-Host "Get a free key at https://aistudio.google.com/apikey (sign in with Google, click 'Create API key')."
$key = Read-Host "Paste the Gemini key here, or just press Enter to skip (you can add it later in Settings)"
if ($key.Trim()) {
    $env:JF_KEY = $key.Trim()
    & $vpy -c "import os; from jobfinder import settings as s; S = s.load(); S['ai']['gemini_api_key'] = os.environ['JF_KEY']; s.save(S)"
    Remove-Item Env:JF_KEY
    Write-Host "Gemini key saved." -ForegroundColor Green
}

$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $ollama) {
    $ans = Read-Host "Install Ollama, the offline AI that scores how well each job fits her? Downloads about 3.5 GB. (Y/N)"
    if ($ans -match "^[Yy]") {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements
            $env:Path += ";" + (Join-Path $env:LOCALAPPDATA "Programs\Ollama")
            $ollama = Get-Command ollama -ErrorAction SilentlyContinue
        } else {
            Start-Process "https://ollama.com/download/windows"
            Write-Host "Install Ollama from the page that opened, then run setup again to add the AI model." -ForegroundColor Yellow
        }
    }
}
if ($ollama) {
    $model = "qwen3:4b"  # ~2.5 GB, runs on 8 GB RAM; used for the fit check
    & $vpy -c "from jobfinder import settings as s; S = s.load(); S['ai']['ollama_model'] = 'qwen3:4b'; s.save(S)"
    Write-Host "Downloading the AI model $model (about 2.5 GB, once)..."
    try { Invoke-WebRequest "http://127.0.0.1:11434/api/tags" -UseBasicParsing -TimeoutSec 3 | Out-Null }
    catch { Start-Process "ollama" -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep 5 }
    & ollama pull $model
    if ($LASTEXITCODE) { Write-Host "Model download failed. It can be retried later with: ollama pull $model" -ForegroundColor Yellow }
}

# ---------------------------------------------------------------- 4. Daily search + shortcut
Say "Step 4 of 5: daily search at 10 AM and a desktop shortcut..."
$action = New-ScheduledTaskAction -Execute $vpyw -Argument "-m jobfinder.collect --daily" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At "10:00"
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3)
try {
    Register-ScheduledTask -TaskName "Job Finder daily search" -Action $action -Trigger $trigger -Settings $set `
        -Description "Checks careers sites for new pharma jobs. If the laptop is off or asleep at 10 AM, it runs when it wakes up." -Force -ErrorAction Stop | Out-Null
} catch { Write-Host "Could not add the daily search: $($_.Exception.Message)" -ForegroundColor Yellow
          Write-Host "The app still works; use 'Search now' on the page." -ForegroundColor Yellow }

$desktop = [Environment]::GetFolderPath("Desktop")
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path $desktop "Job Finder.lnk"))
$lnk.TargetPath = $vpyw
$lnk.Arguments = "-m jobfinder.server --open"
$lnk.WorkingDirectory = $root
$lnk.IconLocation = "$env:SystemRoot\System32\shell32.dll,22"
$lnk.Description = "Open Job Finder"
$lnk.Save()
Write-Host "Done: 'Job Finder' is on the desktop; the search runs every day at 10 AM." -ForegroundColor Green

# ---------------------------------------------------------------- 5. First search
Say "Step 5 of 5: first search"
$ans = Read-Host "Run the first search now? It takes 10-20 minutes. (Y/N)"
Start-Process $vpyw -ArgumentList "-m jobfinder.server --open" -WorkingDirectory $root
if ($ans -match "^[Yy]") {
    Write-Host "Searching... the page will fill in when it's done. You can keep using the laptop."
    & $vpy -m jobfinder.collect
}
Say "All set! Open 'Job Finder' from the desktop any time." "Green"
Read-Host "Press Enter to close"
