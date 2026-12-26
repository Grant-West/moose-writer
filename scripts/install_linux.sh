#!/bin/bash
# Adds MOOSE Writer to the applications menu (Linux, including WSL 2 on Windows 11).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
VENV="$HOME/.moose-writer/venv"
PY="$(command -v python3 || true)"
[ -n "$PY" ] || { echo "python3 not found. Install it (for example: sudo apt install python3 python3-venv) and run this again."; exit 1; }
"$PY" -m venv "$VENV" || { echo "Could not create a virtual environment. On Ubuntu: sudo apt install python3-venv"; exit 1; }
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet "pywebview[qt]" || echo "Could not install the Qt window; the app will open in your browser instead."

mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.moose-writer"
cat > "$HOME/.local/bin/moose-writer" <<LAUNCH
#!/bin/bash
cd "$REPO"
exec "$VENV/bin/python3" "$REPO/app/main.py" "\$@"
LAUNCH
chmod +x "$HOME/.local/bin/moose-writer"
cat > "$HOME/.local/share/applications/moose-writer.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=MOOSE Writer
Comment=Plain English to MOOSE input files with a local model
Exec=$HOME/.local/bin/moose-writer
Icon=$REPO/app/icon.png
Terminal=false
Categories=Science;Engineering;
DESK
echo "Done. Start MOOSE Writer from your applications menu, or run: moose-writer   (add --browser to use your web browser)"
command -v ollama >/dev/null || echo "Note: Ollama is not installed. Get it from https://ollama.com"
