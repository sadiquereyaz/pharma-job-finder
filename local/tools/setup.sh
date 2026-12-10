#!/bin/bash
# Job Finder setup for Mac (Apple Silicon or Intel, macOS 14 or newer recommended).
# Run it once from Terminal:   bash <drag this file here>
# Safe to run again: it skips what is already done.

cd "$(dirname "$0")/.." || exit 1
APP="$(pwd)"
say() { printf "\n\033[1;36m%s\033[0m\n" "$*"; }
ok() { printf "   \033[32mOK\033[0m %s\n" "$*"; }
warn() { printf "   \033[33m%s\033[0m\n" "$*"; }
ask() { local a; read -r -p "   $1 " a; echo "$a"; }

clear
echo "=============================================="
echo "   Job Finder setup (about 10-15 minutes)"
echo "=============================================="
echo "   Folder: $APP"
case "$APP" in
  */Downloads/*.zip*|*/private/var/folders/*) warn "Please unzip first and run setup from the unzipped folder."; exit 1;;
esac

# Files from the internet are marked "quarantined" by macOS; clear that for this folder only.
xattr -dr com.apple.quarantine "$APP" 2>/dev/null

say "Step 1 of 5: Python (the language Job Finder is written in)"
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo "   Installing the 'uv' Python installer (small, only for your user)..."
  curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh >/dev/null || { warn "Couldn't download. Check the internet and run setup again."; exit 1; }
fi
command -v uv >/dev/null 2>&1 || { warn "uv didn't install. Check the internet and run setup again."; exit 1; }
ok "uv is ready"

say "Step 2 of 5: Job Finder and its browser"
if [ ! -x .venv/bin/python ]; then
  rm -rf .venv
  uv venv --seed --python 3.12 .venv >/dev/null || { warn "Couldn't set up Python. Run setup again."; exit 1; }
fi
uv pip install --python .venv/bin/python -q -r requirements.txt || { warn "Couldn't install the app's parts. Run setup again."; exit 1; }
[ -n "$JOBFINDER_CHROME" ] || .venv/bin/python -m playwright install chromium || { warn "Couldn't download the browser. Run setup again."; exit 1; }
.venv/bin/python -c "from jobfinder import settings; settings.load()" >/dev/null
ok "Job Finder is installed"

say "Step 3 of 5: Offline AI (Ollama) for the job fit score"
OLLAMA_APP=""
for d in /Applications "$HOME/Applications"; do [ -d "$d/Ollama.app" ] && OLLAMA_APP="$d/Ollama.app"; done
if [ -z "$OLLAMA_APP" ]; then
  echo "   Downloading Ollama (about 200 MB)..."
  if curl -L --fail -o /tmp/Ollama.dmg https://ollama.com/download/Ollama.dmg && hdiutil attach -nobrowse -quiet -mountpoint /tmp/ollama_dmg /tmp/Ollama.dmg; then
    DEST=/Applications; [ -w /Applications ] || { DEST="$HOME/Applications"; mkdir -p "$DEST"; }
    cp -R /tmp/ollama_dmg/Ollama.app "$DEST/" && OLLAMA_APP="$DEST/Ollama.app"
    hdiutil detach -quiet /tmp/ollama_dmg
    rm -f /tmp/Ollama.dmg
  fi
fi
if [ -z "$OLLAMA_APP" ]; then
  warn "Couldn't install Ollama automatically."
  echo "   A web page will open. Download Ollama, open the file, and drag Ollama into Applications."
  open https://ollama.com/download
  ask "When that's done, press Enter here." >/dev/null
  for d in /Applications "$HOME/Applications"; do [ -d "$d/Ollama.app" ] && OLLAMA_APP="$d/Ollama.app"; done
fi
if [ -n "$OLLAMA_APP" ]; then
  open -g -a "$OLLAMA_APP"
  echo "   Starting Ollama... (if a window asks about the command line tool, you can click Install or Not now)"
  for i in $(seq 1 60); do curl -s http://127.0.0.1:11434/api/version >/dev/null && break; sleep 2; done
  if curl -s http://127.0.0.1:11434/api/version >/dev/null; then
    MODEL=$(.venv/bin/python -c "from jobfinder import settings; print(settings.load()['ai'].get('ollama_model') or 'qwen3:4b')")
    echo "   Downloading the AI model $MODEL (about 2.5 GB, takes a while)..."
    "$OLLAMA_APP/Contents/Resources/ollama" pull "$MODEL" && ok "AI model ready" || warn "Model download didn't finish. Run setup again later."
  else
    warn "Ollama didn't start. Job Finder still works; run setup again later for the fit score."
  fi
else
  warn "Skipped. Job Finder still works without the fit score."
fi

say "Optional: Gemini key (free) - helps read careers sites that are hard to read"
echo "   Get one at https://aistudio.google.com/apikey (sign in, Create API key, copy)."
KEY=$(ask "Paste the key and press Enter (or just press Enter to skip):")
if [ -n "$KEY" ]; then
  JF_KEY="$KEY" .venv/bin/python -c "import os; from jobfinder import settings as s; S = s.load(); S['ai']['gemini_api_key'] = os.environ['JF_KEY'].strip(); s.save(S)"
  ok "Key saved"
fi

say "Step 4 of 5: Daily search at 10 AM, and a Job Finder icon"
PLIST="$HOME/Library/LaunchAgents/com.jobfinder.daily.plist"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.jobfinder.daily</string>
  <key>ProgramArguments</key><array>
    <string>$APP/.venv/bin/python</string><string>-m</string><string>jobfinder.collect</string><string>--daily</string>
  </array>
  <key>WorkingDirectory</key><string>$APP</string>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>10</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>$APP/data/daily.log</string>
  <key>StandardErrorPath</key><string>$APP/data/daily.log</string>
</dict></plist>
EOF
launchctl bootout "gui/$(id -u)/com.jobfinder.daily" 2>/dev/null
launchctl bootstrap "gui/$(id -u)" "$PLIST" 2>/dev/null || launchctl load "$PLIST" 2>/dev/null
ok "Daily search set for 10 AM (if the Mac is asleep then, it runs when it wakes up)"

ICON="$HOME/Desktop/Job Finder.app"
rm -rf "$ICON"
osacompile -o "$ICON" -e "do shell script \"cd \" & quoted form of \"$APP\" & \" && nohup .venv/bin/python -m jobfinder.server --open > /dev/null 2>&1 &\"" >/dev/null 2>&1 \
  && ok "Added a 'Job Finder' icon on the Desktop" || warn "Couldn't add the Desktop icon."

say "Step 5 of 5: First search"
A=$(ask "Run the first search now? It takes 10-20 minutes. [Y/n]")
case "$A" in
  n|N) echo "   OK. Double-click 'Job Finder' on the Desktop and press 'Search now' any time.";;
  *) nohup .venv/bin/python -m jobfinder.collect > /dev/null 2>&1 &
     sleep 2
     nohup .venv/bin/python -m jobfinder.server --open > /dev/null 2>&1 &
     echo "   The Job Finder page is opening in your browser. Jobs appear as the search finishes.";;
esac

echo
echo "=============================================="
echo "   All done. You can close this window."
echo "=============================================="
