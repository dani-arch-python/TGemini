TGemini (Terminal Gemini) — v1.1.0-beta
=======================================

A private, open-source AI assistant for your Linux terminal.
Powered by local Ollama models with zero third-party Python dependencies.

GitHub Repository : https://github.com/dani-arch-python/TGemini
Bug Reports/Ideas : https://github.com/dani-arch-python/TGemini/issues
License           : MIT License (c) Daniel Altwal

TGemini is an independent open-source project. It is not affiliated with,
endorsed by, or sponsored by Google. "Gemini" is a trademark of Google LLC.

1. What's New in v1.1.0-beta
----------------------------
- Dynamic TUI resize & fullscreen fixes (`_sync_curses_size` using live terminal
dimensions and `curses.resizeterm()` so menus stay centered and stop falling
back to plain text when resizing).
- Smarter memory & database cleanup: added `compact_memories()` to prune stale
low-confidence entries and run `VACUUM` on `memory.db` on exit.
- New Settings: added `top_p` (word variety), `history_limit` (recent messages
sent to Ollama), and `auto_compact` (auto-compact database on exit).
- Fixed Settings menu crash (`KeyError`) for newly added settings.
- Updated repository metadata URL to `dani-arch-python/TGemini`.

2. Features
-----------
- 100% local & private chats via Ollama (no cloud API keys required).
- Zero external Python packages (pure Python 3.9+ standard library).
- Full-screen curses TUI with themes (Aurora, Ocean, Sunset, Forest, Mono).
- Streaming Markdown & readable math symbol rendering (fractions, exponents, symbols).
- Optional DuckDuckGo web search (`/search` or automatic mode).
- Multi-language UI and response support (with local translation caching).
- Shell command explanation (`/explain`) and confirmed execution (`/run`).
- Built-in chat history, learned memories, and RAM unloading on exit.

3. Screenshots
--------------
Add screenshots of your terminal interface in a `screenshots/` folder and link
them here (or in README.md):
- screenshots/main-menu.png   (Main Menu TUI)
- screenshots/chat-stream.png (Live streaming chat)
- screenshots/settings.png    (Settings menu)

4. Commands
-----------
Type `/` on its own to open the searchable command palette, or use Tab to complete:

/menu                Open the main menu
/new                 Start a new chat
/history             Browse, reopen, or delete saved chats
/settings            Open settings
/language            Change the UI and response language
/model               Choose or download a local Ollama model
/memory              Show learned facts and frequent commands
/name                Change your display name
/search <query>      Search the web and answer with sources
/run <command>       Run a shell command (with optional confirmation)
/explain <command>   Explain a shell command and its risks
/export              Save the current chat as a Markdown file
/clear               Clear the screen
/owner               Scan for your owner key
/forget              Forget learned memories and command patterns
/kill                Unload the Ollama model and free RAM
/about               Show version, creator, and license info
/help                Show commands and keyboard shortcuts
/exit                Quit and free model memory

Shortcuts: Ctrl+N stops an answer mid-stream | Ctrl+C quits and frees RAM.

5. Settings
-----------
All changes save automatically in SQLite (`memory.db`):

General
- Language         UI and AI response language
- Display name     Name TGemini uses when talking to you
- Model            Active local Ollama model (or Automatic)
- Color theme      Aurora, Ocean, Sunset, Forest, or Mono

Chat & AI
- Answer style     Concise, Balanced, or Detailed
- Creativity       Temperature (0.0 to 1.0)
- Word variety     top_p nucleus sampling (0.5 to 1.0)
- Memory window    num_ctx (2048, 4096, 8192, or 16384)
- Recent messages  history_limit sent per turn (8, 12, 20, or 32)
- Keep loaded      Ollama keep_alive (5m, 15m, 30m, 1h, or 24h)
- Web search       Automatic, Manual only, or Off
- Search results   3, 5, or 8 results
- Learn from chats Remember useful facts automatically

Interface
- Math symbols     Convert LaTeX to Unicode symbols
- Rich text        Styled Markdown headings, bold, lists, code blocks
- Status line      Show model, token count, and response time
- Animations       Thinking spinner during responses

Privacy & Data
- Confirm shell commands  Ask before `/run` executes anything
- Save chat history       Disable for private, unsaved sessions
- Auto-compact DB         Prune stale memories and VACUUM on exit
- Owner key               Scan for local owner verification
- Clear learned memories  Forget facts/patterns while keeping chats

6. Conversation History & Learned Memories
------------------------------------------
TGemini stores everything locally in SQLite (`memory.db`):
- Conversation history (`chats` and `messages` tables): saved when
"Save chat history" is enabled. Browse or delete chats via `/history`.
- Learned memories (`memories` and `command_patterns` tables): stores simple
heuristics (tools you use, projects, preferences, display name, language)
and frequent command counts. View via `/memory` or wipe via `/forget`.
- When "Auto-compact DB" is on, TGemini trims stale low-confidence entries
(keeping your profile, language, and top facts) and runs `VACUUM` on exit.

7. Switching & Downloading Models
---------------------------------
- Inside TGemini: run `/model` (or Menu -> Model) to switch between installed
Ollama models or download a new one.
- From your terminal:
ollama list                 # List installed models
ollama pull qwen2.5:3b      # Download a new model
ollama pull gemma4:e2b      # Example alternative

8. Data Directories (`~/.terminal_gemini` vs `~/.local/share/terminal_gemini`)
------------------------------------------------------------------------------
- `~/.terminal_gemini`: Legacy data directory. If this folder exists on your
system, TGemini uses it for `memory.db`, `i18n/`, `prompt_history`, and
optional owner files.
- `~/.local/share/terminal_gemini`: Default XDG data directory (or
`$XDG_DATA_HOME/terminal_gemini`) used on fresh installs when
`~/.terminal_gemini` does not exist.

9. Updating TGemini
-------------------
If you installed via git:
cd ~/tgemini-release
git pull origin main
cp app.py ~/.terminal_gemini/app.py   # if running from ~/.terminal_gemini

Or download the latest release from:
https://github.com/dani-arch-python/TGemini/releases

10. Troubleshooting
-------------------
- Ollama unreachable: run `sudo systemctl enable --now ollama` (or `ollama serve`).
- `gemini` not found in Fish: run `fish_add_path ~/.local/bin`.
- Menu looks clipped or plain text: enlarge your terminal above 40x12 and make
sure you are on v1.1.0-beta or newer.
- High RAM usage: run `/kill` to unload Ollama models immediately, or lower
`Memory window (num_ctx)` in `/settings`.
- Reset everything cleanly: `python3 app.py --reset`.

11. Credits & Acknowledgements
------------------------------
- Created and maintained by Daniel Altwal (`dani-arch-python`).
- Local model runtime powered by Ollama (https://ollama.com).
- Web search powered by DuckDuckGo HTML results.
- Built with Python standard library (`curses`, `sqlite3`, `urllib`).

12. Changelog
-------------
v1.1.0-beta (December 27, 2026)
- Fixed curses TUI resizing and centering issues (`_sync_curses_size`).
- Added `compact_memories()` with SQLite `VACUUM` for smarter cleanup.
- Added `top_p`, `history_limit`, and `auto_compact` settings.
- Fixed Settings menu `KeyError` and updated repository URL.

v1.0 Alpha (November 29, 2026)
- First public open-source alpha release under the MIT License.
- Local Ollama streaming chat, curses TUI, multi-language support, web search,
chat history, learned memories, and shell integration (Bash/Fish).
