#!/bin/bash
# Creates "MOOSE Writer.app" in ~/Applications. It runs app/main.py from this folder, so keep the folder where it is.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
VENV="$HOME/.moose-writer/venv"
PY="$(command -v python3 || true)"
[ -n "$PY" ] || { echo "python3 not found. Install it (for example: brew install python) and run this again."; exit 1; }
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { echo "Python 3.9 or newer is needed."; exit 1; }

echo "Creating the app's Python environment in $VENV"
"$PY" -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet pywebview

APP="$HOME/Applications/MOOSE Writer.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/MOOSE Writer" <<LAUNCH
#!/bin/bash
cd "$REPO"
exec "$VENV/bin/python3" "$REPO/app/main.py" >> "\$HOME/.moose-writer/app.log" 2>&1
LAUNCH
chmod +x "$APP/Contents/MacOS/MOOSE Writer"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>MOOSE Writer</string>
  <key>CFBundleDisplayName</key><string>MOOSE Writer</string>
  <key>CFBundleIdentifier</key><string>io.github.moose-writer</string>
  <key>CFBundleExecutable</key><string>MOOSE Writer</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
[ -f "$REPO/app/icon.icns" ] && cp "$REPO/app/icon.icns" "$APP/Contents/Resources/icon.icns"
mkdir -p "$HOME/.moose-writer"
touch "$APP"
echo "Done. Open MOOSE Writer from ~/Applications or Launchpad."
command -v ollama >/dev/null || echo "Note: Ollama is not installed. Get it from https://ollama.com"
