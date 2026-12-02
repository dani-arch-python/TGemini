#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_PY="$APP_DIR/app.py"
BIN_DIR="${HOME}/.local/bin"
WRAPPER="$BIN_DIR/gemini"
FISH_CONFIG="${HOME}/.config/fish/config.fish"
BASH_CONFIG="${HOME}/.bashrc"

if [ ! -f "$APP_PY" ]; then
    echo "Error: app.py not found in $APP_DIR" >&2
    exit 1
fi

chmod +x "$APP_PY"

if ! command -v ollama >/dev/null 2>&1; then
    echo "Ollama not found. Installing Ollama..."
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL https://ollama.com/install.sh | sh
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- https://ollama.com/install.sh | sh
    else
        echo "Error: Neither curl nor wget is installed. Please install Ollama manually from https://ollama.com" >&2
        exit 1
    fi
fi

mkdir -p "$BIN_DIR"
cat > "$WRAPPER" << EOF_WRAP
#!/usr/bin/env bash
exec python3 "$APP_PY" "\$@"
EOF_WRAP
chmod +x "$WRAPPER"

if command -v fish >/dev/null 2>&1; then
    mkdir -p "$(dirname "$FISH_CONFIG")"
    touch "$FISH_CONFIG"
    if ! grep -q "_tgemini_log_cmd" "$FISH_CONFIG" 2>/dev/null; then
        cat >> "$FISH_CONFIG" << 'EOF_FISH'

# TGemini automatic fish_session.log hook
if status is-interactive
    function _tgemini_log_cmd --on-event fish_preexec
        string match -rq '^(gemini|tg|python3)(\s|$)' -- "$argv[1]"; and return
        set -l log_dir (dirname "$HOME/.terminal_gemini/fish_session.log")
        mkdir -p "$log_dir"
        printf '%s\n' "$argv[1]" >> "$HOME/.terminal_gemini/fish_session.log"
    end
end
EOF_FISH
        echo "Added Fish command logger hook to $FISH_CONFIG"
    fi
fi

case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *)
        if [ -f "$BASH_CONFIG" ] && ! grep -q "\.local/bin" "$BASH_CONFIG" 2>/dev/null; then
            printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$BASH_CONFIG"
            echo "Added $BIN_DIR to $BASH_CONFIG (run source ~/.bashrc or open a new terminal)."
        else
            echo "Note: Add $BIN_DIR to your PATH if gemini is not found directly."
        fi
        ;;
esac

echo "Installed global command: $WRAPPER -> $APP_PY"
