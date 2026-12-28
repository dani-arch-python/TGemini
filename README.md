# TGemini (Terminal Gemini)

A private, open-source AI assistant for your Linux terminal — powered by local [Ollama](https://ollama.com) models with zero third-party Python dependencies.

<<<<<<< HEAD
- **Version:** `v1.1.0-beta`
- **Repository:** https://github.com/dani-arch-python/TGemini
- **Issues & Feature Requests:** https://github.com/dani-arch-python/TGemini/issues
- **License:** MIT License © Daniel Altwal

> TGemini is an independent open-source project. It is not affiliated with, endorsed by, or sponsored by Google. "Gemini" is a trademark of Google LLC.

---

## What's New in `v1.1.0-beta`

- **Dynamic TUI resize & fullscreen fixes:** Added `_sync_curses_size()` using live terminal dimensions and `curses.resizeterm()` so menus stay centered and stop falling back to plain text when resizing.
- **Smarter memory & DB cleanup:** Added `compact_memories()` to prune stale low-confidence entries and run `VACUUM` on `memory.db` on exit.
- **New Settings:** Added `top_p` (word variety), `history_limit` (recent messages sent to Ollama), and `auto_compact` (auto-compact database on exit).
- **Bug fixes:** Fixed a Settings menu `KeyError` for newly added settings and updated repository metadata to `dani-arch-python/TGemini`.

---

## Features

- 100% local & private chats via Ollama (no cloud API keys required)
- Zero external Python packages (pure Python 3.9+ standard library)
- Full-screen `curses` TUI with themes (`Aurora`, `Ocean`, `Sunset`, `Forest`, `Mono`)
- Streaming Markdown & readable Unicode math rendering
- Optional DuckDuckGo web search (`/search` or automatic mode)
- Multi-language UI and response support with local translation caching
- Shell command explanation (`/explain`) and confirmed execution (`/run`)
- Built-in chat history, learned memories, and RAM unloading on exit

---

## Screenshots

Add screenshots of your terminal interface in a `screenshots/` folder:

- `screenshots/main-menu.png` — Main Menu TUI
- `screenshots/chat-stream.png` — Live streaming chat
- `screenshots/settings.png` — Settings menu

---

## Quick Install

See [`HowtoInstall.txt`](HowtoInstall.txt) for full details.

```bash
# 1. Start Ollama (must be running before downloading models)
sudo systemctl enable --now ollama

# 2. Download a local model
ollama pull qwen2.5:3b

# 3. Clone and run the installer
git clone [https://github.com/dani-arch-python/TGemini.git](https://github.com/dani-arch-python/TGemini.git) ~/tgemini-release
cd ~/tgemini-release
chmod +x install.sh
./install.sh
=======
- Version: v1.1.1-beta
- Repo: https://github.com/dani-arch-python/TGemini
- 3ecurity: owner_key.txt and owner.sha256 are ignored from Git.
>>>>>>> 4d16326 (release: v1.1.1-beta (December 28, 2026))
