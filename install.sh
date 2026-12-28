#!/usr/bin/env bash
set -euo pipefail

<<<<<<< HEAD
VERSION="v1.1.0-beta"
REPO_URL="https://github.com/dani-arch-python/TGemini"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Choose data directory: legacy ~/.terminal_gemini if present, else XDG default
if [[ -d "$HOME/.terminal_gemini" ]]; then
  INSTALL_DIR="$HOME/.terminal_gemini"
else
  INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/terminal_gemini"
fi

BIN_DIR="$HOME/.local/bin"
LAUNCHER="$BIN_DIR/gemini"

echo "=== TGemini Installer (${VERSION}) ==="
echo "Repository: ${REPO_URL}"
echo ""

# 1. Check Python 3.9+
if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is not installed. Please install Python 3.9 or newer."
  exit 1
fi

if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)'; then
  echo "Error: Python 3.9 or newer is required."
  python3 --version
  exit 1
fi

echo "[OK] Python check passed ($(python3 --version))"

# 2. Check Ollama
if ! command -v ollama >/dev/null 2>&1; then
  echo "[!] Ollama is not installed."
  echo "    Install it from https://ollama.com, then run:"
  echo "      sudo systemctl enable --now ollama"
  echo "      ollama pull qwen2.5:3b"
else
  echo "[OK] Ollama binary found ($(command -v ollama))"
  if ! ollama list >/dev/null 2>&1; then
    echo "[!] Ollama does not appear to be running."
    echo "    Start it with: sudo systemctl enable --now ollama"
    echo "    (Or without systemd: ollama serve)"
  else
    MODEL_COUNT="$(ollama list | tail -n +2 | wc -l | tr -d ' ')"
    if [[ "$MODEL_COUNT" -eq 0 ]]; then
      echo "[!] No Ollama models are installed yet."
      echo "    Download the default model with: ollama pull qwen2.5:3b"
    else
      echo "[OK] Ollama is running (${MODEL_COUNT} model(s) installed)"
    fi
  fi
fi

# 3. Copy app.py to install directory
mkdir -p "$INSTALL_DIR" "$BIN_DIR"
cp "$SCRIPT_DIR/app.py" "$INSTALL_DIR/app.py"
chmod +x "$INSTALL_DIR/app.py"
echo "[OK] Installed app.py to ${INSTALL_DIR}/app.py"

# 4. Create launcher in ~/.local/bin/gemini
cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
exec python3 "${INSTALL_DIR}/app.py" "\$@"
EOF
chmod +x "$LAUNCHER"
echo "[OK] Created launcher at ${LAUNCHER}"

# 5. Configure shell integration (Bash / Fish)
echo ""
echo "Configuring shell integration..."
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
  echo "[!] ${BIN_DIR} is not currently in your PATH."
  if [[ "${SHELL:-}" == *"fish"* ]]; then
    echo "    Fish users: run this command and restart your terminal:"
    echo "      fish_add_path ~/.local/bin"
  else
    echo "    Bash users: add this line to ~/.bashrc and run 'source ~/.bashrc':"
    echo "      export PATH=\"\$HOME/.local/bin:\$PATH\""
  fi
else
  echo "[OK] ${BIN_DIR} is already in your PATH"
fi

echo ""
echo "TGemini ${VERSION} installation complete!"
echo "Launch with: gemini"
echo "Help/Issues: ${REPO_URL}/issues"
=======
VERSION="v1.1.1-beta"
UPDATED="December 28, 2026"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.terminal_gemini"
BIN_PATH="$HOME/.local/bin/gemini"

echo "Installing TGemini $VERSION ($UPDATED)..."

if [[ ! -f "$SRC_DIR/app.py" ]]; then
  echo "Error: app.py not found in $SRC_DIR" >&2
  exit 1
fi

python3 -m py_compile "$SRC_DIR/app.py"

mkdir -p "$APP_DIR" "$HOME/.local/bin"
cp -f "$SRC_DIR/app.py" "$APP_DIR/app.py"
python3 -m py_compile "$APP_DIR/app.py"

cat <<'EOF' > "$BIN_PATH"
#!/usr/bin/env bash
exec python3 "$HOME/.terminal_gemini/app.py" "$@"
EOF
chmod +x "$BIN_PATH"

echo "Installed to $APP_DIR/app.py"
echo "Launcher ready at $BIN_PATH"
if [[ ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
echo "Note: add $HOME/.local/bin to your PATH if gemini is not found."
fi
>>>>>>> 4d16326 (release: v1.1.1-beta (December 28, 2026))
