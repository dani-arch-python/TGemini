#!/usr/bin/env bash
set -euo pipefail

VERSION="v1.1.2-beta"
UPDATED="December 29, 2026"
REPO_URL="https://github.com/dani-arch-python/TGemini"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.terminal_gemini"
BIN_DIR="$HOME/.local/bin"
LAUNCHER="$BIN_DIR/gemini"

echo "=== TGemini Installer (${VERSION}) ==="
echo "Updated: ${UPDATED}"
echo "Repository: ${REPO_URL}"

if [[ ! -f "$SRC_DIR/app.py" ]]; then
  echo "Error: app.py not found in $SRC_DIR" >&2
  exit 1
fi

python3 -m py_compile "$SRC_DIR/app.py"

mkdir -p "$APP_DIR" "$BIN_DIR"
cp -f "$SRC_DIR/app.py" "$APP_DIR/app.py"
python3 -m py_compile "$APP_DIR/app.py"

cat <<'EOF' > "$LAUNCHER"
#!/usr/bin/env bash
exec python3 "$HOME/.terminal_gemini/app.py" "$@"
EOF
chmod +x "$LAUNCHER"

echo "[OK] Installed app.py to ${APP_DIR}/app.py"
echo "[OK] Launcher ready at ${LAUNCHER}"
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
echo "[!] Add $BIN_DIR to your PATH (Fish: fish_add_path ~/.local/bin)"
fi
