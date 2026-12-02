TGemini (Terminal Gemini)
=========================
Version: v1.0 Alpha
Creator: Daniel Altwal (Solo Project)
Created: November 29, 2026
License: MIT License

TGemini is a private, terminal-based AI assistant for Linux that runs locally
using Ollama. Your conversations stay on your machine, and the core script uses
the Python standard library with no third-party Python package requirements.

Disclaimer: TGemini is an independent open-source project. It is not affiliated
with, endorsed by, or sponsored by Google. "Gemini" is a trademark of Google LLC.

Project Files
-------------
- app.py          : Main TGemini terminal assistant and interactive UI
- install.sh      : Cross-shell installer (Bash & Fish) for the global "gemini" command
- HowtoInstall.txt: Step-by-step installation guide
- README.txt      : Project overview and usage guide

Quick Start
-----------
1. Move the extracted ".terminal_gemini" folder to your home directory:
     mv .terminal_gemini ~/.terminal_gemini
     cd ~/.terminal_gemini

2. Make the installer executable and run it:
     chmod +x install.sh
     ./install.sh

3. Download the default local AI model:
     ollama pull qwen2.5:3b

4. Reload your shell if "gemini" is not found:
   - Bash: source ~/.bashrc (or open a new terminal)
   - Fish: open a new terminal (or run: fish_add_path ~/.local/bin)

5. Start TGemini from anywhere:
     gemini

If you prefer not to install the global command, you can run:
  python3 app.py

Command-Line Flags
------------------
  gemini --version   Show the version and exit
  gemini --reset     Delete saved TGemini data and settings, then exit

Ollama Requirement
------------------
TGemini requires Ollama to be installed locally so it can run models on your
machine (default model: qwen2.5:3b). If Ollama is not installed yet, install.sh
can install it automatically, or you can install it manually from:
  https://ollama.com

Privacy & Local Data
--------------------
Chats, settings, memories, and optional owner verification files are stored
locally under ~/.terminal_gemini (or ~/.local/share/terminal_gemini). If you
share or publish this project, avoid committing personal or local runtime files
such as memory.db, prompt_history, or session logs.
