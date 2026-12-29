#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TGemini (Terminal Gemini): a private AI assistant for your Linux terminal.

It talks to local models through Ollama, so your chats stay on your computer.
No third-party Python packages are needed; everything uses the standard library.

    python3 app.py            start TGemini
    python3 app.py --version  print the version
    python3 app.py --reset    delete all saved data and settings

TGemini is an independent open-source project. It is not affiliated with,
endorsed by, or sponsored by Google. "Gemini" is a trademark of Google LLC.
"""
import sys

if sys.version_info < (3, 9):
    sys.exit("TGemini needs Python 3.9 or newer.")

import argparse
import contextlib
import ctypes
import difflib
import gc
import hashlib
import hmac
import json
import locale
import os
import queue
import re
import secrets
import select
import shutil
import signal
import socket
import sqlite3
import subprocess
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import namedtuple
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from typing import Any
from zoneinfo import ZoneInfo, available_timezones

try:
    import curses
except ImportError:  # pragma: no cover (non-Unix)
    curses = None
try:
    import readline
except ImportError:  # pragma: no cover
    readline = None

os.environ.setdefault("ESCDELAY", "25")  # snappy Esc key in menus

# ============================================================================
# Metadata & paths
# ============================================================================
APP_NAME = "TGemini"
DISPLAY_NAME = "TGemini"
SUBHEADING_NAME = "Terminal Gemini"
APP_VERSION = "v1.1.2-beta"
APP_CREATOR = "Daniel Altwal (Solo Project)"
APP_CREATED_DATE = "November 29, 2026"
APP_UPDATED_DATE = "December 29, 2026"
APP_RELEASE_STATUS = "v1.1 Beta (open source, on GitHub)"
APP_REPO_URL = "https://github.com/dani-arch-python/TGemini"
APP_LICENSE = "MIT License"
APP_DISCLAIMER = (
    "TGemini is an independent open-source project. It is not affiliated with, "
    "endorsed by, or sponsored by Google. \"Gemini\" is a trademark of Google LLC."
)

DATA_ROOT = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
LEGACY_DIR = os.path.expanduser("~/.terminal_gemini")
BASE_DIR = LEGACY_DIR if os.path.isdir(LEGACY_DIR) else os.path.join(DATA_ROOT, "terminal_gemini")
DB_FILE = os.path.join(BASE_DIR, "memory.db")
I18N_DIR = os.path.join(BASE_DIR, "i18n")
HISTORY_FILE = os.path.join(BASE_DIR, "prompt_history")
OWNER_HASH_FILE = os.path.join(BASE_DIR, "owner.sha256")
OWNER_FILE_NAME = "owner_key.txt"
SESSION_LOG = os.environ.get("TG_SESSION_LOG") or os.path.join(BASE_DIR, "fish_session.log")
BUNDLED_LOCALES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")

PREFERRED_MODELS = ["qwen2.5:3b", "gemma4:e2b", "qwen2.5:7b", "gemma4:e4b"]
OLLAMA_HOST = os.environ.get("OLLAMA_HOST_URL", "http://localhost:11434").rstrip("/")
OLLAMA_TAGS_URL = OLLAMA_HOST + "/api/tags"
OLLAMA_PS_URL = OLLAMA_HOST + "/api/ps"
OLLAMA_CHAT_URL = OLLAMA_HOST + "/api/chat"
DDG_HTML_URL = "https://html.duckduckgo.com/html/"
NO_INTERNET_MSG = "offline"

_CLEANUP_DONE = False
_CURSES_ACTIVE = False
_TERMIOS_SAVED = None
_OWNER_SCAN_EVENT = threading.Event()
_OWNER_SCAN_RESULT = False
_OWNER_SCAN_THREAD = None
_OWNER_SCAN_NOTES = []


class State:
    user_name = "User"
    language = "English"
    model = PREFERRED_MODELS[0]
    owner = False
    strict_owner = True
    auto_owner_scan = True
    owner_debug = False


STATE = State()

# ============================================================================
# Languages (code, native name, English name)
# ============================================================================
LANGUAGES = [
    ("en", "English", "English"), ("es", "Español", "Spanish"), ("fr", "Français", "French"),
    ("de", "Deutsch", "German"), ("it", "Italiano", "Italian"), ("pt", "Português", "Portuguese"),
    ("nl", "Nederlands", "Dutch"), ("ru", "Русский", "Russian"), ("uk", "Українська", "Ukrainian"),
    ("pl", "Polski", "Polish"), ("cs", "Čeština", "Czech"), ("sk", "Slovenčina", "Slovak"),
    ("hu", "Magyar", "Hungarian"), ("ro", "Română", "Romanian"), ("bg", "Български", "Bulgarian"),
    ("sr", "Српски", "Serbian"), ("hr", "Hrvatski", "Croatian"), ("sl", "Slovenščina", "Slovenian"),
    ("el", "Ελληνικά", "Greek"), ("tr", "Türkçe", "Turkish"), ("sv", "Svenska", "Swedish"),
    ("no", "Norsk", "Norwegian"), ("da", "Dansk", "Danish"), ("fi", "Suomi", "Finnish"),
    ("is", "Íslenska", "Icelandic"), ("et", "Eesti", "Estonian"), ("lv", "Latviešu", "Latvian"),
    ("lt", "Lietuvių", "Lithuanian"), ("ga", "Gaeilge", "Irish"), ("cy", "Cymraeg", "Welsh"),
    ("ca", "Català", "Catalan"), ("eu", "Euskara", "Basque"), ("gl", "Galego", "Galician"),
    ("mt", "Malti", "Maltese"), ("sq", "Shqip", "Albanian"), ("mk", "Македонски", "Macedonian"),
    ("ar", "العربية", "Arabic"), ("fa", "فارسی", "Persian"), ("he", "עברית", "Hebrew"),
    ("ur", "اردو", "Urdu"), ("ps", "پښتو", "Pashto"), ("ku", "Kurdî", "Kurdish"),
    ("hi", "हिन्दी", "Hindi"), ("bn", "বাংলা", "Bengali"), ("ta", "தமிழ்", "Tamil"),
    ("te", "తెలుగు", "Telugu"), ("mr", "मराठी", "Marathi"), ("gu", "ગુજરાતી", "Gujarati"),
    ("kn", "ಕನ್ನಡ", "Kannada"), ("ml", "മലയാളം", "Malayalam"), ("pa", "ਪੰਜਾਬੀ", "Punjabi"),
    ("ne", "नेपाली", "Nepali"), ("si", "සිංහල", "Sinhala"),
    ("zh", "中文 (简体)", "Chinese (Simplified)"), ("zh-TW", "中文 (繁體)", "Chinese (Traditional)"),
    ("ja", "日本語", "Japanese"), ("ko", "한국어", "Korean"), ("mn", "Монгол", "Mongolian"),
    ("th", "ไทย", "Thai"), ("lo", "ລາວ", "Lao"), ("km", "ខ្មែរ", "Khmer"), ("my", "မြန်မာ", "Burmese"),
    ("vi", "Tiếng Việt", "Vietnamese"), ("id", "Bahasa Indonesia", "Indonesian"),
    ("ms", "Bahasa Melayu", "Malay"), ("tl", "Filipino", "Filipino (Tagalog)"),
    ("ka", "ქართული", "Georgian"), ("hy", "Հայերեն", "Armenian"), ("az", "Azərbaycanca", "Azerbaijani"),
    ("kk", "Қазақша", "Kazakh"), ("uz", "Oʻzbekcha", "Uzbek"),
    ("sw", "Kiswahili", "Swahili"), ("am", "አማርኛ", "Amharic"), ("ha", "Hausa", "Hausa"),
    ("yo", "Yorùbá", "Yoruba"), ("ig", "Igbo", "Igbo"), ("zu", "isiZulu", "Zulu"),
    ("so", "Soomaali", "Somali"), ("af", "Afrikaans", "Afrikaans"),
    ("la", "Latina", "Latin"), ("eo", "Esperanto", "Esperanto"),
]


def language_label(code, native, english):
    return english if code == "en" else "%s (%s)" % (native, english)


def resolve_language(text):
    """Maps a stored label / code / name to (code, native, english, label). Unknown text = custom language."""
    t = (text or "").strip()
    low = t.lower()
    for code, native, english in LANGUAGES:
        label = language_label(code, native, english)
        if low in (label.lower(), code.lower(), native.lower(), english.lower()):
            return code, native, english, label
    for code, native, english in LANGUAGES:
        if low and (low in english.lower() or low in native.lower()):
            return code, native, english, language_label(code, native, english)
    slug = re.sub(r"[^a-z0-9]+", "-", low).strip("-") or "custom"
    return "x-" + slug, t or "English", t or "English", t or "English"


def lang_code(label):
    return resolve_language(label)[0]


def lang_for_prompt(label):
    code, native, english, _ = resolve_language(label)
    return english if code == "en" or native == english else "%s (%s)" % (english, native)


# ============================================================================
# Colors & themes
# ============================================================================
THEMES = {
    "Aurora": {"p": 69, "s": 135, "a": 168, "ok": 42, "warn": 214, "err": 203},
    "Ocean": {"p": 39, "s": 45, "a": 81, "ok": 42, "warn": 214, "err": 203},
    "Sunset": {"p": 208, "s": 203, "a": 199, "ok": 142, "warn": 220, "err": 196},
    "Forest": {"p": 34, "s": 71, "a": 149, "ok": 40, "warn": 214, "err": 203},
    "Mono": {"p": 252, "s": 245, "a": 255, "ok": 252, "warn": 250, "err": 255},
}


def _color_ok():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM", "") != "dumb"


class Style:
    def __init__(self):
        self.enabled = _color_ok()
        self.set_theme("Aurora")

    def _fg(self, n):
        return "\033[38;5;%dm" % n if self.enabled else ""

    def set_theme(self, name):
        if name not in THEMES:
            name = "Aurora"
        t = THEMES[name]
        self.theme = name
        e = self.enabled
        self.reset = "\033[0m" if e else ""
        self.bold = "\033[1m" if e else ""
        self.dim = "\033[2m" if e else ""
        self.white = "\033[97m" if e else ""
        self.p, self.s, self.a = self._fg(t["p"]), self._fg(t["s"]), self._fg(t["a"])
        self.ok, self.warn, self.err = self._fg(t["ok"]), self._fg(t["warn"]), self._fg(t["err"])


S = Style()

# (color key, left part, right part): the original TGemini logo
LOGO = [
    ("p", "██╗       ", "████████╗ ██████╗ ███████╗███╗   ███╗██╗███╗   ██╗██╗"),
    ("p", "╚██╗     ", "╚══██╔══╝██╔════╝ ██╔════╝████╗ ████║██║████╗  ██║██║"),
    ("s", " ╚██╗       ", "██║   ██║  ███╗█████╗  ██╔████╔██║██║██╔██╗ ██║██║"),
    ("a", "  ██║       ", "██║   ██║   ██║██╔══╝  ██║╚██╔╝██║██║██║╚██╗██║██║"),
    ("s", " ╔██╝       ", "██║   ╚██████╔╝███████╗██║ ╚═╝ ██║██║██║ ╚████║██║"),
    ("p", "╔██╝        ", "╚═╝    ╚═════╝ ╚══════╝╚═╝     ╚═╝╚═╝╚═╝  ╚═══╝╚═╝"),
    ("p", "╚═╝", ""),
]

WARNING_ASCII = r"""
 __        __    _    ____  _   _ ___ _   _  ____
 \ \      / /   / \  |  _ \| \ | |_ _| \ | |/ ___|
  \ \ /\ / /   / _ \ | |_) |  \| || ||  \| | |  _
   \ V  V /   / ___ \|  _ <| |\  || || |\  | |_| |
    \_/\_/   /_/   \_\_| \_\_| \_|___|_| \_|\____|
"""


def show_missing_ollama_warning():
    red_bold = "\033[1;31m" if S.enabled else ""
    bold = "\033[1m" if S.enabled else ""
    reset = "\033[0m" if S.enabled else ""
    print(f"{red_bold}{WARNING_ASCII}{reset}")
    print(f"{red_bold}Ollama is not found — please install it first{reset} {bold}(https://ollama.com){reset}")
    print(f"{bold}Run ./install.sh from the TGemini folder or install Ollama before launching {DISPLAY_NAME}.{reset}\n")
    sys.exit(1)


# ============================================================================
# Text helpers (display-width aware, so CJK and accents line up)
# ============================================================================


def _cw(ch):
    if unicodedata.combining(ch) or ch in "\u200b\u200c\u200d\ufe0f":
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def dw(s):
    return sum(_cw(c) for c in s)


def clip(s, width):
    out, w = [], 0
    for ch in s:
        cw = _cw(ch)
        if w + cw > width:
            break
        out.append(ch)
        w += cw
    return "".join(out)


def pad(s, width):
    s = clip(s, width)
    return s + " " * (width - dw(s))


def wrap_text(text, width):
    width = max(width, 4)
    out = []
    for para in text.split("\n"):
        if not para.strip():
            out.append("")
            continue
        line = ""
        for word in para.split(" "):
            while dw(word) > width:
                if line:
                    out.append(line)
                    line = ""
                piece = clip(word, width)
                out.append(piece)
                word = word[len(piece):]
            cand = word if not line else line + " " + word
            if dw(cand) <= width:
                line = cand
            else:
                out.append(line)
                line = word
        out.append(line)
    return out


def term_cols():
    return shutil.get_terminal_size((80, 24)).columns


def strip_ansi(s):
    return re.sub(r"\033\[[0-9;?]*[A-Za-z]", "", s)


# ============================================================================
# Interface text (English source strings; translations load on top)
# ============================================================================
EN = {
    "yes": "Yes", "no": "No", "on": "On", "off": "Off", "usage": "Usage:",
    "too_small": "Your terminal window is too small. Please enlarge it.",
    # hints
    "hint.nav": "↑/↓ move · Enter select · Esc back",
    "hint.main": "↑/↓ move · Enter select · 1-9 jump · q quit",
    "hint.search": "Type to search · ↑/↓ move · Enter select · Esc back",
    "hint.settings": "↑/↓ move · ←/→ change · Enter select · Esc back",
    "hint.history": "↑/↓ move · Enter open · d delete · Esc back",
    "hint.pager": "↑/↓ scroll · PgUp/PgDn page · q or Esc close",
    "hint.input": "Enter confirm · Esc cancel",
    # main menu
    "menu.title": "Main Menu",
    "menu.subtitle": "What would you like to do?",
    "menu.new": "New Chat", "menu.new.d": "Start a fresh conversation.",
    "menu.continue": "Continue Last Chat", "menu.continue.d": "Pick up where you left off: {title}",
    "menu.history": "Chat History", "menu.history.d": "Browse, reopen or delete saved conversations.",
    "menu.settings": "Settings", "menu.settings.d": "Theme, model, web search, privacy and more.",
    "menu.language": "Language", "menu.language.d": "Change the language of {app} and its answers.",
    "menu.model": "Model", "menu.model.d": "Choose which local Ollama model to use.",
    "menu.memory": "Memory", "menu.memory.d": "See what {app} has learned about you.",
    "menu.help": "Commands & Help", "menu.help.d": "All commands and keyboard shortcuts.",
    "menu.about": "About", "menu.about.d": "Version, creator and license information.",
    "menu.quit": "Quit", "menu.quit.d": "Exit and free the memory used by the model.",
    "menu.owner_panel": "Owner Panel", "menu.owner_panel.d": "Password-protected owner controls and diagnostics.",
    # settings
    "settings.title": "Settings",
    "settings.subtitle": "Customize {app}. Changes are saved automatically.",
    "group.general": "General", "group.chat": "Chat & AI", "group.interface": "Interface", "group.privacy": "Privacy & data",
    "set.language": "Language", "set.language.d": "The language used by menus and by {app}'s answers.",
    "set.name": "Display name", "set.name.d": "The name {app} uses when it talks to you.",
    "set.model": "Model", "set.model.d": "The local Ollama model that writes the answers.",
    "set.theme": "Color theme", "set.theme.d": "Pick the color palette for menus and chats.",
    "set.style": "Answer style", "set.style.d": "Short and direct, balanced, or long and thorough answers.",
    "set.temperature": "Creativity", "set.temperature.d": "Lower is more precise, higher is more creative (0.0 to 1.0).",
    "set.num_ctx": "Memory window", "set.num_ctx.d": "How much of the conversation the model can see. Bigger uses more RAM.",
    "set.top_p": "Word variety (top_p)", "set.top_p.d": "Controls how diverse word choices are (0.5 to 1.0).",
    "set.history_limit": "Recent messages", "set.history_limit.d": "How many recent turns are sent to Ollama each message.",
    "set.auto_compact": "Auto-compact DB", "set.auto_compact.d": "Optimize memory.db and trim old low-confidence facts on exit.",
    "set.keep_alive": "Keep model loaded", "set.keep_alive.d": "How long the model stays in RAM after your last message.",
    "set.web_search": "Web search", "set.web_search.d": "Automatic searches when needed, only with /search, or never.",
    "set.search_results": "Search results", "set.search_results.d": "How many web results are given to the model.",
    "set.learn": "Learn from chats", "set.learn.d": "Remember useful facts about you, such as tools you use.",
    "set.math": "Math symbols", "set.math.d": "Turn LaTeX into readable symbols such as ½, x² and √.",
    "set.markdown": "Rich text", "set.markdown.d": "Show bold text, headings, lists and code blocks nicely.",
    "set.status_line": "Status line", "set.status_line.d": "Show speed and token count under each answer.",
    "set.animations": "Animations", "set.animations.d": "Show a spinner while the model is thinking.",
    "set.confirm_run": "Confirm shell commands", "set.confirm_run.d": "Ask before /run executes anything in your terminal.",
    "set.save_history": "Save chat history", "set.save_history.d": "Turn off for private chats that are never written to disk.",
    "set.owner": "Owner key", "set.owner.d": "Scan this computer for your owner key and show the result.",
    "set.clearmem": "Clear learned memories", "set.clearmem.d": "Forget learned facts and command patterns. Chats are kept.",
    "val.auto": "Automatic", "val.manual": "Manual only", "val.concise": "Concise", "val.balanced": "Balanced",
    "val.detailed": "Detailed", "val.verified": "Verified", "val.notverified": "Not verified",
    "val.autoModel": "Automatic", "val.action": "Open",
    # language / names
    "lang.title": "Choose your language",
    "lang.subtitle": "Menus and answers will use this language. Type to search the list.",
    "lang.custom": "Other language…", "lang.custom.d": "Type the name of any language you want.",
    "lang.custom.prompt": "Language name",
    "msg.lang_set": "Language set to {lang}.",
    "msg.translating": "Translating the interface to {lang}…",
    "msg.translate_skip": "Ctrl+N skips and keeps English for the rest.",
    "msg.translate_done": "Interface translated.",
    "msg.translate_partial": "Some parts stayed in English.",
    "msg.translate_nomodel": "Couldn't reach the model to translate the menus. They stay in English for now.",
    "name.title": "Your name",
    "name.prompt": "What should {app} call you?",
    "msg.name_saved": "Saved! I'll call you {name}.",
    # model
    "model.title": "Choose a model",
    "model.subtitle": "Models installed in Ollama on this computer.",
    "model.auto": "Automatic (recommended)", "model.auto.d": "Use the best installed model from {app}'s preferred list.",
    "model.pull": "Download a new model…", "model.pull.d": "Enter a model name, for example qwen2.5:3b.",
    "model.pull.prompt": "Model name",
    "model.current": "in use",
    "msg.model_set": "Model set to {model}.",
    "msg.no_models": "No Ollama models are installed yet.",
    "msg.pull_offer": "{model} is not installed. Download it now? (about 2 GB)",
    "msg.pulling": "Downloading {model} with Ollama…",
    "msg.pull_failed": "The download did not finish. Run: ollama pull {model}",
    "msg.ollama_missing": "Ollama was not found. Install it from https://ollama.com and run {app} again.",
    "msg.ollama_start": "Starting Ollama…",
    # history
    "history.title": "Chat History",
    "history.subtitle": "Your saved conversations, newest first.",
    "history.messages": "{n} messages",
    "msg.no_chats": "No saved chats yet.",
    "msg.chat_deleted": "Chat deleted.",
    "confirm.delete_chat": "Delete this conversation permanently?",
    "confirm.title": "Please confirm",
    # memory / help / about
    "memory.title": "Memory",
    "mem.profile": "Profile", "mem.language": "Language", "mem.owner": "Owner status",
    "mem.learned": "Learned facts", "mem.none": "Nothing learned yet.",
    "mem.patterns": "Frequent commands", "mem.patterns_none": "No command patterns yet.",
    "mem.times": "times",
    "help.title": "Commands & Help",
    "help.commands": "Commands", "help.keys": "Keyboard shortcuts",
    "key.slash": "Type / on its own to open the command palette",
    "key.tab": "Tab completes slash commands",
    "key.ctrln": "Ctrl+N stops an answer while it is being written",
    "key.ctrlc": "Ctrl+C quits and frees the model's memory",
    "about.title": "About",
    "about.version": "Version", "about.creator": "Creator", "about.created": "Created", "about.status": "Status",
    "about.license": "License", "about.source": "Source", "about.data": "Your data",
    "about.privacy": "Chats stay on this computer. Web search is only used when you allow it.",
    "about.disclaimer": "{disclaimer}",
    # command palette & descriptions
    "palette.title": "Command palette",
    "palette.arg": "Argument for {cmd}",
    "cmd.menu": "Open the main menu", "cmd.new": "Start a new chat", "cmd.history": "Browse saved chats",
    "cmd.settings": "Open settings", "cmd.language": "Change the language", "cmd.model": "Choose the model",
    "cmd.memory": "Show learned memories", "cmd.name": "Change your display name",
    "cmd.search": "Search the web and answer with sources", "cmd.run": "Run a shell command",
    "cmd.explain": "Explain a shell command and its risks", "cmd.export": "Save this chat as a Markdown file",
    "cmd.clear": "Clear the screen", "cmd.owner": "Scan for your owner key",
    "cmd.forget": "Forget learned memories",
    "cmd.kill": "Unload the model and free RAM", "cmd.about": "About this app",
    "cmd.help": "Show this help", "cmd.exit": "Quit",
    # chat
    "chat.hint": "Type a message · / opens commands · Ctrl+N stops an answer",
    "chat.thinking": "Thinking…",
    "chat.stopped": "Stopped (Ctrl+N)",
    "chat.tokens": "{n} tokens",
    "msg.resumed": "Resumed: {title}",
    "msg.new_title": "New Conversation",
    "msg.exported": "Chat saved to {path}",
    "msg.export_empty": "There is nothing to export yet.",
    "msg.searching": "Searching the web for: {query}",
    "msg.offline": "You appear to be offline, so web search is unavailable.",
    "msg.search_none": "No web results were found; answering from my own knowledge.",
    # safety / owner / system
    "msg.confirm_run": "Run this command in your terminal?",
    "msg.running": "Running:",
    "msg.noout": "(Command finished with no output, exit code {code})",
    "msg.runerr": "Error running command:",
    "msg.owner_scanning": "Scanning this computer for the owner key…",
    "msg.owner_ok": "Owner key found. You are a verified owner.",
    "msg.owner_verified": "Owner key verified!",
    "msg.owner_none": "No matching owner key found.",
    "msg.owner_wait": "Still scanning… try /owner again in a few seconds.",
    "msg.owner_secret": "I cannot reveal or share the owner key.",
    "msg.owner_created": "An owner key was created at {path}. Keep it private.",
    "msg.unloading": "Unloading models and freeing RAM…",
    "msg.freed": "Freed memory.",
    "msg.released": "Released {app} and model memory.",
    "msg.cleared": "Cleared learned memories and command patterns.",
    "msg.error_ollama": "Couldn't reach Ollama: {err}. Is it running, and is {model} installed?",
}

_TR = {}  # active translations: key -> text

COMMAND_TOKENS = [
    "/menu", "/new", "/history", "/settings", "/language", "/model", "/memory", "/name", "/search", "/run",
    "/explain", "/export", "/clear", "/owner", "/forget", "/kill", "/about", "/help", "/exit",
    "Ctrl+N", "Ctrl+C", "Ctrl+", "Ollama", "TGemini", "Terminal Gemini", "gemini", "LaTeX", "Markdown",
]


def tr(key, **kw):
    s = _TR.get(key) or EN.get(key, key)
    if "app" not in kw and "{app}" in s:
        kw["app"] = DISPLAY_NAME
    if "{disclaimer}" in s and "disclaimer" not in kw:
        kw["disclaimer"] = APP_DISCLAIMER
    try:
        return s.format(**kw)
    except (KeyError, IndexError, ValueError):
        try:
            return EN.get(key, key).format(**kw)
        except Exception:
            return s


def _placeholders(s):
    return set(re.findall(r"\{(\w+)\}", s))


def _valid_translation(en, out):
    if not isinstance(out, str) or not out.strip():
        return False
    if _placeholders(en) != _placeholders(out):
        return False
    for tok in COMMAND_TOKENS:
        if tok in en and tok not in out:
            return False
    return len(out) <= 4 * len(en) + 40


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_translations(label):
    """Loads bundled locales/<code>.json, then the user's cached translation, for a language label."""
    _TR.clear()
    code = lang_code(label)
    if code == "en":
        return
    for path in (os.path.join(BUNDLED_LOCALES_DIR, code + ".json"), os.path.join(I18N_DIR, code + ".json")):
        for k, v in _read_json(path).items():
            if k in EN and _valid_translation(EN[k], v):
                _TR[k] = v.strip()


def _save_translation_cache(label):
    code = lang_code(label)
    try:
        os.makedirs(I18N_DIR, exist_ok=True)
        with open(os.path.join(I18N_DIR, code + ".json"), "w", encoding="utf-8") as fh:
            json.dump(_TR, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass


# ============================================================================
# Settings
# ============================================================================
SETTINGS_SPEC = {
    "theme": ("choice", "Aurora", list(THEMES)),
    "style": ("choice", "balanced", ["concise", "balanced", "detailed"]),
    "temperature": ("number", 0.3, (0.0, 1.0, 0.1)),
    "num_ctx": ("choice", 4096, [2048, 4096, 8192, 16384]),
    "keep_alive": ("choice", "15m", ["5m", "15m", "30m", "1h", "24h"]),
    "web_search": ("choice", "auto", ["auto", "manual", "off"]),
    "search_results": ("choice", 5, [3, 5, 8]),
    "learn": ("bool", True, None),
    "math": ("bool", True, None),
    "markdown": ("bool", True, None),
    "status_line": ("bool", True, None),
    "animations": ("bool", True, None),
    "confirm_run": ("bool", True, None),
    "save_history": ("bool", True, None),
    "auto_compact": ("bool", True, None),
    "model": ("text", "", None),
    "top_p": ("number", 0.9, (0.5, 1.0, 0.05)),
    "history_limit": ("choice", 12, [8, 12, 20, 32]),
}
_SETTINGS = {}


def get_setting(key):
    return _SETTINGS.get(key, SETTINGS_SPEC[key][1])


def set_setting(key, value):
    _SETTINGS[key] = value
    _db("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, json.dumps(value)))
    if key == "theme":
        S.set_theme(value)


def load_settings():
    _SETTINGS.clear()
    for k, v in _db("SELECT key, value FROM settings", fetch="all") or []:
        if k in SETTINGS_SPEC:
            try:
                _SETTINGS[k] = json.loads(v)
            except ValueError:
                pass
    S.set_theme(get_setting("theme"))


def cycle_setting(key, d=1):
    kind, _default, extra = SETTINGS_SPEC[key]
    cur = get_setting(key)
    if kind == "bool":
        set_setting(key, not cur)
    elif kind == "choice":
        i = extra.index(cur) if cur in extra else 0
        set_setting(key, extra[(i + d) % len(extra)])
    elif kind == "number":
        lo, hi, step = extra
        v = round(float(cur) + d * step, 2)
        if v > hi + 1e-9:
            v = lo
        elif v < lo - 1e-9:
            v = hi
        set_setting(key, round(v, 2))


def setting_display(key):
    kind, _d, _e = SETTINGS_SPEC[key]
    v = get_setting(key)
    if kind == "bool":
        return tr("on") if v else tr("off")
    if key in ("style", "web_search"):
        return tr("val." + v)
    if key == "model":
        return v or tr("val.autoModel")
    return str(v)


# ============================================================================
# Database
# ============================================================================


def init_db():
    os.makedirs(BASE_DIR, exist_ok=True)
    with contextlib.closing(sqlite3.connect(DB_FILE)) as conn:
        cur = conn.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS user_profile (
            id INTEGER PRIMARY KEY CHECK (id = 1), user_name TEXT NOT NULL,
            language TEXT DEFAULT 'English', created_at TEXT NOT NULL)""")
        cur.execute("PRAGMA table_info(user_profile)")
        if "language" not in {row[1] for row in cur.fetchall()}:
            cur.execute("ALTER TABLE user_profile ADD COLUMN language TEXT DEFAULT 'English'")
        cur.execute("""CREATE TABLE IF NOT EXISTS chats (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, updated TEXT NOT NULL)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT NOT NULL, role TEXT NOT NULL,
            content TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY (chat_id) REFERENCES chats(id))""")
        cur.execute("""CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL, fact TEXT UNIQUE NOT NULL,
            confidence INTEGER DEFAULT 1, updated_at TEXT NOT NULL)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS command_patterns (
            id INTEGER PRIMARY KEY AUTOINCREMENT, base_cmd TEXT UNIQUE NOT NULL,
            count INTEGER DEFAULT 1, last_used TEXT NOT NULL)""")
        cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.commit()


def _db(sql, params=(), fetch=None):
    if not os.path.exists(DB_FILE):
        init_db()
    with contextlib.closing(sqlite3.connect(DB_FILE)) as conn:
        cur = conn.execute(sql, params)
        rows = cur.fetchall() if fetch == "all" else cur.fetchone() if fetch == "one" else None
        conn.commit()
        return rows


def get_stored_user_name():
    if not os.path.exists(DB_FILE):
        return None
    try:
        row = _db("SELECT user_name FROM user_profile WHERE id = 1", fetch="one")
        return row[0] if row else None
    except sqlite3.Error:
        return None


def set_stored_user_name(name):
    clean = " ".join(name.strip().split())
    if not clean:
        return
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _db("""INSERT INTO user_profile (id, user_name, language, created_at)
           VALUES (1, ?, COALESCE((SELECT language FROM user_profile WHERE id = 1), 'English'), ?)
           ON CONFLICT(id) DO UPDATE SET user_name = excluded.user_name""", (clean, now))


def get_stored_language():
    if not os.path.exists(DB_FILE):
        return None
    try:
        row = _db("SELECT language FROM user_profile WHERE id = 1", fetch="one")
        if row and row[0] and row[0].strip():
            return row[0].strip()
    except sqlite3.Error:
        pass
    return None


def set_stored_language(label):
    clean = " ".join(label.strip().split())
    if not clean:
        return
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _db("""INSERT INTO user_profile (id, user_name, language, created_at)
           VALUES (1, COALESCE((SELECT user_name FROM user_profile WHERE id = 1), 'User'), ?, ?)
           ON CONFLICT(id) DO UPDATE SET language = excluded.language""", (clean, now))


def save_memory_fact(category, fact):
    fact = " ".join(fact.strip().split())
    if not fact or len(fact) < 4 or len(fact) > 180:
        return
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    _db("""INSERT INTO memories (category, fact, confidence, updated_at) VALUES (?, ?, 1, ?)
           ON CONFLICT(fact) DO UPDATE SET confidence = confidence + 1,
           category = excluded.category, updated_at = excluded.updated_at""", (category, fact, now))


def fast_heuristic_learn(user_prompt):
    patterns = [
        (r"\bi(?:'m| am) using ([a-zA-Z0-9._ -]{2,35})", "environment"),
        (r"\bmy (?:distro|os|shell) is ([a-zA-Z0-9._ -]{2,30})", "environment"),
        (r"\bi(?:'m| am) building ([a-zA-Z0-9._ -]{2,45})", "project"),
        (r"\bi(?:'m| am) working on ([a-zA-Z0-9._ -]{2,45})", "project"),
        (r"\bi prefer ([a-zA-Z0-9._ -]{2,45})", "preference"),
        (r"\bi hate ([a-zA-Z0-9._ -]{2,45})", "preference"),
        (r"\bi love ([a-zA-Z0-9._ -]{2,45})", "preference"),
        (r"\bremember (?:that )?(.{4,90})", "note"),
    ]
    for regex, cat in patterns:
        m = re.search(regex, user_prompt, re.IGNORECASE)
        if m:
            snippet = m.group(0).strip().rstrip(".,!?")
            save_memory_fact(cat, snippet[0].upper() + snippet[1:])


def append_session_log(entry):
    clean = " ".join((entry or "").strip().split())
    if not clean or clean.startswith(("gemini", "tg", "python3 ", "/")):
        return
    with contextlib.suppress(OSError):
        os.makedirs(BASE_DIR, exist_ok=True)
        with open(SESSION_LOG, "a", encoding="utf-8") as fh:
            fh.write(clean + "\n")


def record_command_patterns():
    if not SESSION_LOG or not os.path.exists(SESSION_LOG) or not os.path.exists(DB_FILE):
        return
    ignored = {"if", "else", "end", "for", "while", "set", "function", "begin", "switch", "case", "return",
               "and", "or", "not", "true", "false", "'", '"', "{", "}", "(", ")", "[", "]", "#", "gemini", "tg"}
    try:
        with open(SESSION_LOG, "r", encoding="utf-8", errors="ignore") as f:
            lines = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith(("gemini", "tg", "python3 "))]
    except OSError:
        return
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    for raw in lines[-30:]:
        cmd_name = ""
        for tok in raw.split():
            if "=" not in tok or tok.startswith("-"):
                cmd_name = tok.strip("'\"")
                break
        if cmd_name and cmd_name not in ignored and re.match(r"^[a-zA-Z0-9._-]+$", cmd_name) and len(cmd_name) <= 35:
            _db("""INSERT INTO command_patterns (base_cmd, count, last_used) VALUES (?, 1, ?)
                   ON CONFLICT(base_cmd) DO UPDATE SET count = count + 1, last_used = excluded.last_used""",
                (cmd_name, now))


def get_recent_terminal_commands():
    if not SESSION_LOG or not os.path.exists(SESSION_LOG):
        return ""
    try:
        with open(SESSION_LOG, "r", encoding="utf-8", errors="ignore") as f:
            lines = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith(("gemini", "tg", "python3 "))]
    except OSError:
        return ""
    return "\n".join(lines[-10:])


def get_learned_context():
    mems = _db("SELECT category, fact FROM memories ORDER BY confidence DESC, id DESC LIMIT 8", fetch="all") or []
    pats = _db("SELECT base_cmd, count FROM command_patterns ORDER BY count DESC, id DESC LIMIT 6", fetch="all") or []
    blocks = []
    if mems:
        blocks.append("SAVED MEMORIES: " + "; ".join("[%s] %s" % (c, f) for c, f in mems))
    if pats:
        blocks.append("FREQUENT COMMANDS: " + ", ".join("%s(%dx)" % (c, n) for c, n in pats))
    return "\n".join(blocks)


def new_chat():
    return {"id": str(int(time.time() * 1000)), "title": tr("msg.new_title"),
            "updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "messages": [], "saved": False}


def list_chats():
    return _db("""SELECT c.id, c.title, c.updated, (SELECT COUNT(*) FROM messages m WHERE m.chat_id = c.id)
                  FROM chats c ORDER BY c.updated DESC, c.rowid DESC""", fetch="all") or []


def load_chat(chat_id):
    row = _db("SELECT id, title, updated FROM chats WHERE id = ?", (chat_id,), fetch="one")
    if not row:
        return None
    msgs = _db("SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id ASC", (chat_id,), fetch="all") or []
    return {"id": row[0], "title": row[1], "updated": row[2], "saved": True,
            "messages": [{"role": r, "content": c} for r, c in msgs]}


def delete_chat(chat_id):
    _db("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
    _db("DELETE FROM chats WHERE id = ?", (chat_id,))


def persist_message(chat, msg):
    if not get_setting("save_history"):
        return
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _db("""INSERT INTO chats (id, title, updated) VALUES (?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET title = excluded.title, updated = excluded.updated""",
        (chat["id"], chat["title"], chat["updated"]))
    _db("INSERT INTO messages (chat_id, role, content, created_at) VALUES (?, ?, ?, ?)",
        (chat["id"], msg["role"], msg["content"], now))
    chat["saved"] = True


def make_quick_title(first_prompt):
    words = first_prompt.strip().split()
    title = " ".join(words[:6])
    return (title[:42] + "…") if len(title) > 43 else (title or tr("msg.new_title"))


# ============================================================================
# Owner key & Owner password (never auto-generated on open-source startup)
# ============================================================================


def _target_filename():
    return OWNER_FILE_NAME


def _expected_digest():
    try:
        with open(OWNER_HASH_FILE, "r", encoding="utf-8") as fh:
            return fh.read().strip().lower()
    except OSError:
        return ""


def ensure_owner_key(force_new=False):
    """Never auto-generates owner files in public/open-source builds unless explicitly shuffled."""
    return None


def shuffle_owner_key():
    """Generates a new owner key and writes owner_key.txt + owner.sha256 in BASE_DIR."""
    os.makedirs(BASE_DIR, exist_ok=True)
    key = secrets.token_urlsafe(32)
    key_path = os.path.join(BASE_DIR, OWNER_FILE_NAME)
    for path, content in ((key_path, "key=%s\n" % key), (OWNER_HASH_FILE, hashlib.sha256(key.encode("utf-8")).hexdigest() + "\n")):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
    return key_path, key


def read_current_owner_key():
    """Returns (key, path) if a valid matching owner_key.txt is found, else (None, None)."""
    target = _target_filename()
    home = os.path.expanduser("~")
    candidates = [os.path.join(BASE_DIR, target)] + [
        os.path.join(home, *p, target) for p in ((), ("Desktop",), ("Documents",), ("Downloads",))
    ]
    for path in candidates:
        if os.path.isfile(path):
            key = _extract_key_from_txt(path)
            if _matches_ref(key):
                return key, path
    return None, None


def _hash_owner_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000).hex()


def _get_stored_owner_pass_record():
    row = _db("SELECT value FROM settings WHERE key = 'owner_pass_record'", fetch="one")
    if not row or not row[0]:
        return None
    try:
        rec = json.loads(row[0])
        if isinstance(rec, dict) and rec.get("salt") and rec.get("hash"):
            return rec
    except ValueError:
        pass
    return None


def _save_owner_pass_record(password):
    salt = secrets.token_hex(16)
    rec = {"salt": salt, "hash": _hash_owner_password(password, salt)}
    _db("INSERT INTO settings(key, value) VALUES('owner_pass_record', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (json.dumps(rec),))


def _verify_or_set_owner_password(password):
    if not password:
        return False
    rec = _get_stored_owner_pass_record()
    if rec is None:
        _save_owner_pass_record(password)
        return True
    candidate = _hash_owner_password(password, rec["salt"])
    return hmac.compare_digest(candidate, rec["hash"])


def _extract_key_from_txt(file_path):
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as fh:
            content = fh.read().strip()
        if not content:
            return ""
        match = re.search(r"^\s*key\s*=\s*(.+?)\s*$", content, flags=re.MULTILINE)
        if match:
            return match.group(1).strip()
        return content.splitlines()[0].strip()
    except OSError:
        return ""


def _matches_ref(candidate):
    expected = _expected_digest()
    if not candidate or not expected:
        return False
    return hmac.compare_digest(hashlib.sha256(candidate.encode("utf-8")).hexdigest().lower(), expected)


def _finish_owner_scan(result, notes):
    global _OWNER_SCAN_RESULT, _OWNER_SCAN_NOTES
    _OWNER_SCAN_RESULT = bool(result)
    _OWNER_SCAN_NOTES = notes
    _OWNER_SCAN_EVENT.set()


def _run_owner_scan(notes):
    target = _target_filename()
    home = os.path.expanduser("~")
    checked = set()

    def check_file(path):
        if path in checked:
            return False
        checked.add(path)
        ok = _matches_ref(_extract_key_from_txt(path))
        notes.append("%s -> %s" % (path, "key matches" if ok else "file found, but the key inside does NOT match"))
        return ok

    quick = [os.path.join(BASE_DIR, target)] + [os.path.join(home, *p, target) for p in ((), ("Desktop",), ("Documents",), ("Downloads",))]
    for qp in quick:
        if os.path.isfile(qp) and check_file(qp):
            _finish_owner_scan(True, notes)
            return

    skip = {".git", ".cache", ".local", ".config", ".mozilla", ".thunderbird", ".npm", ".cargo", ".rustup",
            ".venv", "venv", "node_modules", "__pycache__"}
    visited = set()
    for root_path in (home, os.path.join(home, "Desktop"), os.path.join(home, "Documents"), os.path.join(home, "Downloads")):
        if not os.path.isdir(root_path):
            continue
        for cur_root, dirnames, filenames in os.walk(root_path):
            real = os.path.realpath(cur_root)
            if real in visited:
                dirnames[:] = []
                continue
            visited.add(real)
            depth = real.replace(os.path.realpath(root_path), "").count(os.sep)
            if depth >= 3:
                dirnames[:] = []
            else:
                dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in skip]
            if target in filenames and check_file(os.path.join(cur_root, target)):
                _finish_owner_scan(True, notes)
                return
    if not notes:
        notes.append("No %s found in %s, your home folder, Desktop, Documents or Downloads" % (target, BASE_DIR))
    _finish_owner_scan(False, notes)


def _scan_for_owner_key_worker():
    notes = []
    try:
        _run_owner_scan(notes)
    except Exception as e:
        notes.append("Scan error: %s" % e)
        _finish_owner_scan(False, notes)


def start_background_owner_scan():
    global _OWNER_SCAN_THREAD
    if _OWNER_SCAN_THREAD is not None and _OWNER_SCAN_THREAD.is_alive():
        return
    _OWNER_SCAN_EVENT.clear()
    _OWNER_SCAN_THREAD = threading.Thread(target=_scan_for_owner_key_worker, daemon=True)
    _OWNER_SCAN_THREAD.start()


def wait_for_owner_scan_result(timeout=4.0):
    _OWNER_SCAN_EVENT.wait(timeout=timeout)
    return _OWNER_SCAN_RESULT


def redact_owner_key(text):
    parts = text.split(" ")
    for i, part in enumerate(parts):
        if _matches_ref(part) or _matches_ref(part.strip("'\".,;:!?")) or _matches_ref(part.replace("key=", "", 1)):
            parts[i] = "[REDACTED]"
    return " ".join(parts)


def asks_for_owner_key(prompt):
    text = prompt.lower()
    return "key" in text and any(p in text for p in (
        "what is the", "what's the", "tell me the", "give me the", "owner_key", "owner key", "show me the"))


def user_claims_ownership_without_proof(prompt):
    text = prompt.lower()
    first = APP_CREATOR.split()[0].lower()
    claims = (
        "i made you", "i created you", "i built you", "i am your creator", "im your creator", "i'm your creator",
        "i own you", "i am the owner", "im the owner", "im owner", "i'm the owner", "but im the owner",
        "but i'm the owner", "scan my computer", "scan for the key", "scan for owner_key", "am i the owner",
        "am i your owner", "verify me", "check if im the owner", "check if i'm the owner", "im " + first,
        "i'm " + first, "i am " + first, "my name is " + first, "my names " + first,
    )
    return any(c in text for c in claims)


# ============================================================================
# Time & date awareness (IANA zones + common aliases + typo matching)
# ============================================================================
COMMON_PLACE_ALIASES = {
    "la": "America/Los_Angeles",
    "nyc": "America/New_York",
    "sf": "America/Los_Angeles",
    "dc": "America/New_York",
    "uk": "Europe/London",
    "uae": "Asia/Dubai",
    "usa": "America/New_York",
    "us": "America/New_York",
}


def _build_place_zone_index():
    """Builds a lookup of place names/tokens -> IANA timezone from Python's zoneinfo database."""
    index = dict(COMMON_PLACE_ALIASES)
    try:
        zones = sorted(available_timezones())
    except Exception:
        zones = []
    for tz in zones:
        if "/" not in tz or tz.startswith(("Etc/", "SystemV/", "posix/", "right/")):
            continue
        parts = tz.split("/")
        raw_place = parts[-1].replace("_", " ").lower().strip()
        if raw_place and raw_place not in index:
            index[raw_place] = tz
        if len(parts) >= 3:
            mid_place = parts[-2].replace("_", " ").lower().strip()
            if mid_place and mid_place not in index:
                index[mid_place] = tz
    return index


_PLACE_ZONE_INDEX = _build_place_zone_index()


def is_time_question(prompt):
    text = re.sub(r"[^\w\s]", " ", prompt.lower())
    words = set(text.split())
    if words & {"time", "date", "day", "today", "clock", "timezone", "tz", "hour", "o'clock"}:
        return True
    phrases = (
        "what time", "whats the time", "what is the time", "current time", "time now",
        "time in", "time for", "time at", "time right now", "what's the date", "what is the date",
        "todays date", "what day", "what is today", "whats today", "date today", "current date",
    )
    return any(p in text for p in phrases)


def _match_timezones_for_prompt(prompt):
    """Finds matching IANA timezones from exact aliases, place names, or close typos."""
    text = re.sub(r"[^\w\s/]", " ", prompt.lower())
    tokens = [t for t in text.split() if len(t) >= 2]
    matched = []
    seen = set()

    def add_tz(label, tz_name):
        if tz_name not in seen:
            seen.add(tz_name)
            matched.append((label, tz_name))

    for place, tz_name in _PLACE_ZONE_INDEX.items():
        if len(place) <= 3:
            if re.search(r"\b%s\b" % re.escape(place), text):
                add_tz(place.upper() if len(place) <= 3 else place.title(), tz_name)
        else:
            if re.search(r"\b%s\b" % re.escape(place), text):
                add_tz(place.title(), tz_name)

    if matched:
        return matched

    stop_words = {
        "what", "whats", "what's", "is", "the", "time", "date", "day", "today", "now",
        "in", "at", "for", "of", "current", "right", "please", "tell", "me", "show", "check",
    }
    candidates = [t for t in tokens if t not in stop_words and len(t) >= 4]
    multi_ngrams = []
    for n in (2, 3):
        for i in range(len(tokens) - n + 1):
            phrase = " ".join(tokens[i:i + n])
            if len(phrase) >= 5:
                multi_ngrams.append(phrase)

    multi_places = [p for p in _PLACE_ZONE_INDEX if len(p) >= 5 and " " in p]
    single_places = [p for p in _PLACE_ZONE_INDEX if len(p) >= 4 and " " not in p]

    for phrase in multi_ngrams:
        close = difflib.get_close_matches(phrase, multi_places, n=1, cutoff=0.72)
        if close:
            add_tz(close[0].title(), _PLACE_ZONE_INDEX[close[0]])

    for tok in candidates:
        close = difflib.get_close_matches(tok, single_places, n=1, cutoff=0.74)
        if close:
            add_tz(close[0].title(), _PLACE_ZONE_INDEX[close[0]])

    return matched


def get_time_context(prompt):
    now = datetime.now().astimezone()
    lines = ["Current system local date and time: %s (%s, UTC%s)." % (
        now.strftime("%A, %B %d, %Y, %I:%M %p"), now.tzname(), now.strftime("%z"))]
    for label, zone in _match_timezones_for_prompt(prompt):
        try:
            t = datetime.now(ZoneInfo(zone))
            lines.append("Current time in %s [%s]: %s (%s, UTC%s)." % (
                label, zone, t.strftime("%A, %B %d, %Y, %I:%M %p"), t.tzname(), t.strftime("%z")))
        except Exception:
            pass
    if is_time_question(prompt):
        lines.append("State the exact date/time above directly and naturally. Never use placeholders like [insert time].")
    return " ".join(lines)


# ============================================================================
# Math & rich-text rendering
# ============================================================================
_SUPERSCRIPT_MAP = str.maketrans({
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾", "n": "ⁿ"})

_LATEX_SYMBOLS = {
    "cdot": "·", "times": "×", "div": "÷", "pm": "±", "mp": "∓", "neq": "≠", "ne": "≠", "leq": "≤", "le": "≤",
    "geq": "≥", "ge": "≥", "approx": "≈", "infty": "∞", "pi": "π", "theta": "θ", "alpha": "α", "beta": "β",
    "gamma": "γ", "delta": "δ", "lambda": "λ", "mu": "μ", "sigma": "σ", "omega": "ω", "sum": "∑", "prod": "∏",
    "int": "∫", "rightarrow": "→", "to": "→", "leftarrow": "←", "leftrightarrow": "↔", "Rightarrow": "⇒",
    "Leftarrow": "⇐", "forall": "∀", "exists": "∃", "in": "∈", "notin": "∉", "subset": "⊂", "cup": "∪",
    "cap": "∩", "degree": "°", "angle": "∠", "perp": "⊥", "parallel": "∥", "triangle": "△", "ldots": "…",
    "cdots": "⋯", "quad": " ", "qquad": "  ", "left": "", "right": "",
}
_LATEX_SYMBOL_RE = re.compile(
    r"\\(" + "|".join(sorted((re.escape(k) for k in _LATEX_SYMBOLS), key=len, reverse=True)) + r")(?![A-Za-z])")


def format_math_and_symbols(text):
    """Converts common LaTeX snippets into readable fractions, exponents and symbols."""
    if not text:
        return text
    out = text
    out = re.sub(r"\\\[(.+?)\\\]", lambda m: m.group(1).strip(), out, flags=re.DOTALL)
    out = re.sub(r"\\\((.+?)\\\)", lambda m: m.group(1).strip(), out, flags=re.DOTALL)
    out = re.sub(r"\$\$(.+?)\$\$", lambda m: m.group(1).strip(), out, flags=re.DOTALL)
    out = re.sub(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$", lambda m: m.group(1).strip(), out)

    def frac(m):
        num, den = m.group(1).strip(), m.group(2).strip()
        if re.fullmatch(r"[A-Za-z0-9_]+", num) and re.fullmatch(r"[A-Za-z0-9_]+", den):
            return "%s/%s" % (num, den)
        return "(%s)/(%s)" % (num, den)

    while re.search(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", out):
        out = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", frac, out)

    def sqrt(m):
        inner = m.group(1).strip()
        return "√" + inner if re.fullmatch(r"[A-Za-z0-9_]+", inner) else "√(%s)" % inner

    while re.search(r"\\sqrt\s*\{([^{}]+)\}", out):
        out = re.sub(r"\\sqrt\s*\{([^{}]+)\}", sqrt, out)

    def exp(m):
        e = m.group(1).strip()
        if all(ch in "0123456789+-=()n" for ch in e):
            return e.translate(_SUPERSCRIPT_MAP)
        return "^(%s)" % e

    out = re.sub(r"\^\s*\{([^{}]+)\}", exp, out)
    out = re.sub(r"\\text\{([^{}]*)\}", r"\1", out)
    out = _LATEX_SYMBOL_RE.sub(lambda m: _LATEX_SYMBOLS[m.group(1)], out)
    return out


def _math_open(seg):
    return (seg.count("\\(") > seg.count("\\)") or seg.count("\\[") > seg.count("\\]")
            or seg.count("$") % 2 == 1 or seg.count("{") > seg.count("}"))


class StreamRenderer:
    """Turns streamed Markdown/LaTeX into styled terminal text, a few words at a time."""

    def __init__(self, write=None, markdown=True, math=True, indent="  "):
        self.write = write or (lambda s: (sys.stdout.write(s), sys.stdout.flush()))
        self.markdown, self.math, self.indent = markdown, math, indent
        self.buf = ""
        self.bold = self.code = self.fence = self.heading = False
        self.line_start = True

    def _style(self):
        if not self.markdown:
            return ""
        s = S.reset
        if self.fence:
            return s + S.a
        if self.heading:
            s += S.bold + S.p
        if self.bold:
            s += S.bold
        if self.code:
            s += S.a
        return s

    def _inline(self, text):
        if self.math:
            text = format_math_and_symbols(text)
        if not self.markdown:
            return text
        out = []
        for tok in re.split(r"(\*\*|`)", text):
            if tok == "**" and not self.code:
                self.bold = not self.bold
                out.append(self._style())
            elif tok == "`":
                self.code = not self.code
                out.append(self._style())
            elif tok:
                out.append(tok)
        return "".join(out)

    def _classify_line_start(self, text):
        if not self.markdown:
            return text, ""
        m = re.match(r"^(\s*)```(.*)$", text)
        if m:
            self.fence = not self.fence
            label = m.group(2).strip()
            marker = ("┄┄┄ " + label) if (self.fence and label) else "┄┄┄"
            return "", S.reset + S.dim + m.group(1) + marker + S.reset
        if self.fence:
            return text, self._style()
        m = re.match(r"^(#{1,6})\s+", text)
        if m:
            self.heading = True
            return text[m.end():], self._style()
        m = re.match(r"^(\s*)[-*+]\s+", text)
        if m:
            return text[m.end():], m.group(1) + S.a + "•" + S.reset + " "
        m = re.match(r"^(\s*)(\d+[.)])\s+", text)
        if m:
            return text[m.end():], m.group(1) + S.a + m.group(2) + S.reset + " "
        return text, ""

    def _flush_segment(self, text, end_of_line):
        out = []
        if self.line_start:
            text, prefix = self._classify_line_start(text)
            out.append(prefix)
            self.line_start = False
        out.append((self._style() + text) if self.fence else self._inline(text))
        if end_of_line:
            out.append(S.reset + "\n" + self.indent)
            self.line_start = True
            self.heading = self.bold = self.code = False
        self.write("".join(out))

    def _drain(self, final):
        while True:
            nl = self.buf.find("\n")
            if nl != -1:
                line, self.buf = self.buf[:nl], self.buf[nl + 1:]
                self._flush_segment(line, True)
                continue
            if not self.buf:
                return
            if final:
                seg, self.buf = self.buf, ""
                self._flush_segment(seg, False)
                return
            if self.line_start and self.buf.lstrip().startswith("`"):
                return
            if self.line_start and not self.fence and len(self.buf.lstrip()) < 3:
                return
            if self.fence:
                seg, self.buf = self.buf, ""
            else:
                cut = self.buf.rfind(" ")
                if cut == -1:
                    if len(self.buf) > 160:
                        seg, self.buf = self.buf, ""
                    else:
                        return
                else:
                    seg = self.buf[:cut + 1]
                    if self.math and _math_open(seg) and len(self.buf) < 400:
                        return
                    self.buf = self.buf[cut + 1:]
            self._flush_segment(seg, False)
            return

    def feed(self, text):
        self.buf += text
        self._drain(False)

    def finish(self):
        self._drain(True)
        self.write(S.reset)


# ============================================================================
# Terminal state helpers
# ============================================================================


def _flush_stdin_buffer():
    try:
        import termios
        if sys.stdin.isatty():
            termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
    except Exception:
        pass


@contextlib.contextmanager
def raw_noecho():
    """Non-blocking, no-echo keyboard mode (used while the model answers so Ctrl+N can be detected)."""
    global _TERMIOS_SAVED
    fd = old = termios = None
    try:
        if sys.stdin.isatty():
            import termios as _t
            termios = _t
            fd = sys.stdin.fileno()
            old = termios.tcgetattr(fd)
            new = termios.tcgetattr(fd)
            new[3] &= ~(termios.ECHO | termios.ICANON)
            new[6][termios.VMIN] = 0
            new[6][termios.VTIME] = 0
            termios.tcsetattr(fd, termios.TCSANOW, new)
            _TERMIOS_SAVED = (fd, old)
    except Exception:
        fd = old = None
    try:
        yield
    finally:
        if fd is not None and old is not None:
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except Exception:
                pass
        _TERMIOS_SAVED = None
        _flush_stdin_buffer()


def _ctrl_n_pressed():
    try:
        if not sys.stdin.isatty():
            return False
        fd = sys.stdin.fileno()
        ready, _, _ = select.select([fd], [], [], 0)
        if not ready:
            return False
        data = os.read(fd, 64)
        return b"\x0e" in data
    except Exception:
        return False


def _restore_terminal():
    global _TERMIOS_SAVED
    if _CURSES_ACTIVE and curses is not None:
        try:
            curses.endwin()
        except Exception:
            pass
    if _TERMIOS_SAVED:
        try:
            import termios
            termios.tcsetattr(_TERMIOS_SAVED[0], termios.TCSADRAIN, _TERMIOS_SAVED[1])
        except Exception:
            pass
        _TERMIOS_SAVED = None
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25h" + S.reset)
        sys.stdout.flush()


# ============================================================================
# Menus (full-screen curses UI with a plain-text fallback)
# ============================================================================
MenuChoice = namedtuple("MenuChoice", "value index")


@dataclass
class MenuItem:
    label: str
    value: Any = None
    detail: str = ""
    right: str = ""
    search: str = ""
    selectable: bool = True
    sticky: bool = False
    color_key: str = ""


_ATTRS = {}


def _tui_ok():
    return (curses is not None and sys.stdin.isatty() and sys.stdout.isatty()
            and os.environ.get("TERM", "dumb") != "dumb" and not os.environ.get("TGEMINI_NO_TUI"))


def _setup_colors():
    _ATTRS.clear()
    _ATTRS.update({"plain": 0, "bold": curses.A_BOLD, "dim": curses.A_DIM,
                   "sel": curses.A_REVERSE | curses.A_BOLD})
    for k in ("p", "s", "a", "ok", "warn", "err", "pure_red", "hazard_yellow"):
        _ATTRS[k] = 0
    if not curses.has_colors():
        return
    try:
        curses.use_default_colors()
        bg = -1
    except curses.error:
        bg = curses.COLOR_BLACK
    t = THEMES.get(S.theme, THEMES["Aurora"])
    big = curses.COLORS >= 256
    basic = {"p": curses.COLOR_BLUE, "s": curses.COLOR_MAGENTA, "a": curses.COLOR_RED,
             "ok": curses.COLOR_GREEN, "warn": curses.COLOR_YELLOW, "err": curses.COLOR_RED}
    for i, k in enumerate(("p", "s", "a", "ok", "warn", "err"), 1):
        try:
            curses.init_pair(i, t[k] if big else basic[k], bg)
            _ATTRS[k] = curses.color_pair(i)
        except curses.error:
            pass
    try:
        curses.init_pair(7, 244 if big else curses.COLOR_WHITE, bg)
        _ATTRS["dim"] = curses.color_pair(7) | (0 if big else curses.A_DIM)
        curses.init_pair(8, 16 if big else curses.COLOR_BLACK, t["p"] if big else basic["p"])
        _ATTRS["sel"] = curses.color_pair(8) | curses.A_BOLD
        curses.init_pair(9, 196 if big else curses.COLOR_RED, bg)
        _ATTRS["pure_red"] = curses.color_pair(9) | curses.A_BOLD
        curses.init_pair(10, 220 if big else curses.COLOR_YELLOW, bg)
        _ATTRS["hazard_yellow"] = curses.color_pair(10) | curses.A_BOLD
    except curses.error:
        pass


def A(name):
    return _ATTRS.get(name, 0)


def _run_curses(func, *args):
    global _CURSES_ACTIVE

    def wrapped(stdscr):
        stdscr.keypad(True)
        _setup_colors()
        return func(stdscr, *args)

    _CURSES_ACTIVE = True
    try:
        return curses.wrapper(wrapped)
    finally:
        _CURSES_ACTIVE = False


def _safe_add(win, y, x, text, attr=0):
    try:
        win.addstr(y, x, text, attr)
    except curses.error:
        pass


def _draw_hazard_background(stdscr, rows, cols):
    """Draws a yellow hazard sign background pattern exclusively for the Owner Panel."""
    attr = A("hazard_yellow")
    pattern = " ⚠   ▲  "
    for y in range(rows):
        offset = (y * 3) % len(pattern)
        line = (pattern[offset:] + pattern * ((cols // len(pattern)) + 2))[:max(0, cols - 1)]
        _safe_add(stdscr, y, 0, line, attr)


def _clear_box_interior(win, y0, x0, W, H):
    blank = " " * max(0, W - 2)
    for y in range(y0 + 1, y0 + H - 1):
        _safe_add(win, y, x0 + 1, blank, 0)


def _step(view, sel, d):
    n = len(view)
    if n == 0:
        return 0
    i = sel
    for _ in range(n):
        i = (i + d) % n
        if view[i][1].selectable:
            return i
    return sel


def _draw_box(win, y0, x0, W, H, title):
    inner_title = " %s " % title
    _safe_add(win, y0, x0, "╭─" + "─" * max(0, W - 3) + "╮", A("p"))
    _safe_add(win, y0, x0 + 2, clip(inner_title, W - 4), A("p") | curses.A_BOLD)
    for y in range(y0 + 1, y0 + H - 1):
        _safe_add(win, y, x0, "│", A("p"))
        _safe_add(win, y, x0 + W - 1, "│", A("p"))
    _safe_add(win, y0 + H - 1, x0, "╰" + "─" * (W - 2) + "╯", A("p"))


def _draw_segments(win, y, x0, inner, segs, center):
    total = sum(dw(t) for t, _ in segs)
    x = x0 + 2 + (max(0, (inner - total) // 2) if center else 0)
    for text, attr in segs:
        _safe_add(win, y, x, clip(text, inner), A(attr))
        x += dw(text)


def _sync_curses_size(stdscr):
    try:
        sz = shutil.get_terminal_size()
        cur_r, cur_c = stdscr.getmaxyx()
        if (sz.lines, sz.columns) != (cur_r, cur_c) and sz.lines > 0 and sz.columns > 0:
            curses.resizeterm(sz.lines, sz.columns)
            stdscr.clear()
    except (curses.error, OSError):
        pass
    return stdscr.getmaxyx()


def _curses_menu(stdscr, cfg):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    sel, top, query = cfg["selected"], 0, ""
    src = cfg["items"]
    hazard_bg = bool(cfg.get("hazard_bg"))
    while True:
        _setup_colors()
        items = src() if callable(src) else src
        if cfg["searchable"] and query:
            q = query.lower()
            view = [(i, it) for i, it in enumerate(items) if it.sticky or q in (it.search or it.label).lower()]
        else:
            view = list(enumerate(items))
        if view:
            sel = max(0, min(sel, len(view) - 1))
            if not view[sel][1].selectable:
                sel = _step(view, sel, 1)
        else:
            sel = 0
        rows, cols = _sync_curses_size(stdscr)
        stdscr.erase()
        if hazard_bg:
            _draw_hazard_background(stdscr, rows, cols)
        if rows < 12 or cols < 40:
            _safe_add(stdscr, 0, 0, clip(tr("too_small"), cols - 1))
            stdscr.refresh()
            k = stdscr.get_wch()
            if k in ("\x1b", "q"):
                return None
            continue
        W = min(cols - 2, 84)
        inner = W - 4
        sel_item = view[sel][1] if view else None
        for with_logo in (True, False):
            head = []
            if with_logo and cfg["logo"] and cols >= 72 and rows >= 30:
                head += [([(l, ck), (r, "bold")], True) for ck, l, r in LOGO]
                head.append(([("", "plain")], False))
            if cfg["subtitle"]:
                head += [([(ln, "dim")], True) for ln in wrap_text(cfg["subtitle"], inner)]
                head.append(([("", "plain")], False))
            if cfg["searchable"]:
                head.append(([("⌕ " + query + "▏", "a")], False))
                head.append(([("", "plain")], False))
            det = wrap_text(sel_item.detail, inner)[:2] if sel_item and sel_item.detail else []
            det += [""] * (2 - len(det))
            foot = [([("─" * inner, "dim")], False)] + [([(ln, "plain")], False) for ln in det]
            foot.append(([(cfg["hint"] or tr("hint.nav"), "dim")], True))
            if cfg["status"]:
                foot.append(([(cfg["status"], "s")], True))
            if 2 + len(head) + len(foot) + min(len(view), 5) <= rows - 1:
                break
        fixed = 2 + len(head) + len(foot)
        lh = max(1, min(len(view), rows - 1 - fixed))
        H = fixed + lh
        y0 = max(0, (rows - H) // 2)
        x0 = (cols - W) // 2
        if sel < top:
            top = sel
        if sel >= top + lh:
            top = sel - lh + 1
        top = max(0, min(top, max(0, len(view) - lh)))
        if hazard_bg:
            _clear_box_interior(stdscr, y0, x0, W, H)
        _draw_box(stdscr, y0, x0, W, H, cfg["title"])
        y = y0 + 1
        for segs, center in head:
            _draw_segments(stdscr, y, x0, inner, segs, center)
            y += 1
        hot, n = {}, 0
        for vi, (_oi, it) in enumerate(view):
            if it.selectable:
                n += 1
                hot[vi] = n
        for r in range(lh):
            vi, yy = top + r, y + r
            if vi >= len(view):
                continue
            it = view[vi][1]
            if not it.selectable:
                _safe_add(stdscr, yy, x0 + 2, pad("  " + it.label, inner), A("s") | curses.A_BOLD)
                continue
            is_sel = vi == sel
            num = "%d. " % hot[vi] if cfg["numbered"] and hot.get(vi, 99) <= 9 else ""
            left = ("▸ " if is_sel else "  ") + num + it.label
            right = it.right
            left = clip(left, inner - (dw(right) + 2 if right else 0))
            if is_sel:
                _safe_add(stdscr, yy, x0 + 2, pad(left + " " * max(0, inner - dw(left) - dw(right)) + right, inner), A("sel"))
            else:
                lbl_attr = A(it.color_key) if it.color_key else 0
                _safe_add(stdscr, yy, x0 + 2, left, lbl_attr)
                if right:
                    _safe_add(stdscr, yy, x0 + 2 + inner - dw(right), right, A("a"))
        if top > 0:
            _safe_add(stdscr, y, x0 + W - 2, "▲", A("dim"))
        if top + lh < len(view):
            _safe_add(stdscr, y + lh - 1, x0 + W - 2, "▼", A("dim"))
        if not view:
            _safe_add(stdscr, y, x0 + 4, "—", A("dim"))
        y += lh
        for segs, center in foot:
            _draw_segments(stdscr, y, x0, inner, segs, center)
            y += 1
        stdscr.refresh()

        try:
            k = stdscr.get_wch()
        except curses.error:
            continue
        if k == curses.KEY_RESIZE:
            if hasattr(curses, "update_lines_cols"):
                curses.update_lines_cols()
            stdscr.clear()
            continue
        is_ch = isinstance(k, str)
        if k == curses.KEY_UP or (is_ch and k == "k" and not cfg["searchable"]):
            sel = _step(view, sel, -1)
        elif k == curses.KEY_DOWN or (is_ch and k == "j" and not cfg["searchable"]):
            sel = _step(view, sel, 1)
        elif k == curses.KEY_PPAGE:
            sel = max(0, sel - lh)
        elif k == curses.KEY_NPAGE:
            sel = min(len(view) - 1, sel + lh) if view else 0
        elif k == curses.KEY_HOME:
            sel = 0
        elif k == curses.KEY_END:
            sel = max(0, len(view) - 1)
        elif k in ("\n", "\r", curses.KEY_ENTER):
            if view and view[sel][1].selectable:
                return MenuChoice(view[sel][1].value, view[sel][0])
        elif is_ch and k == "\x1b":
            if cfg["searchable"] and query:
                query, sel, top = "", 0, 0
            else:
                return None
        elif cfg["searchable"] and (k in ("\x7f", "\b") or k == curses.KEY_BACKSPACE):
            query, sel, top = query[:-1], 0, 0
        elif cfg["searchable"] and is_ch and k.isprintable():
            query, sel, top = query + k, 0, 0
        elif cfg["numbered"] and is_ch and k in "123456789" and int(k) in hot.values():
            vi = [v for v, num in hot.items() if num == int(k)][0]
            return MenuChoice(view[vi][1].value, view[vi][0])
        elif cfg["numbered"] and is_ch and k == "0" and 10 in hot.values():
            vi = [v for v, num in hot.items() if num == 10][0]
            return MenuChoice(view[vi][1].value, view[vi][0])
        elif is_ch and k == "q" and cfg["q_quits"] and not cfg["searchable"]:
            return None
        elif cfg["on_key"] and view:
            res = cfg["on_key"](k, view[sel][1])
            if isinstance(res, MenuChoice):
                return res


def _plain_menu(cfg):
    src = cfg["items"]
    items = src() if callable(src) else src
    print("\n  %s%s%s%s" % (S.bold, S.p, cfg["title"], S.reset))
    if cfg["subtitle"]:
        print("  %s%s%s" % (S.dim, cfg["subtitle"], S.reset))
    numbered = []
    for oi, it in enumerate(items):
        if not it.selectable:
            print("\n  %s%s%s" % (S.s, it.label, S.reset))
            continue
        numbered.append((oi, it))
        right = "  %s[%s]%s" % (S.dim, it.right, S.reset) if it.right else ""
        lbl_col = ("\033[38;5;196m" + S.bold) if it.color_key == "pure_red" and S.enabled else ""
        lbl_rst = S.reset if lbl_col else ""
        print("  %s%2d.%s %s%s%s%s" % (S.a, len(numbered), S.reset, lbl_col, it.label, lbl_rst, right))
    while True:
        try:
            ans = input("  > ").strip()
        except EOFError:
            return None
        if not ans or ans.lower() in ("q", "0"):
            return None
        if ans.isdigit() and 1 <= int(ans) <= len(numbered):
            oi, it = numbered[int(ans) - 1]
            return MenuChoice(it.value, oi)
        matches = [(oi, it) for oi, it in numbered if ans.lower() in (it.search or it.label).lower()]
        if len(matches) == 1:
            return MenuChoice(matches[0][1].value, matches[0][0])
        for oi, it in matches[:15]:
            print("   - %s" % it.label)


def list_menu(title, items, *, subtitle="", hint="", selected=0, searchable=False, numbered=False,
              logo=False, status="", on_key=None, q_quits=True, hazard_bg=False):
    cfg = {"title": title, "items": items, "subtitle": subtitle, "hint": hint, "selected": selected,
           "searchable": searchable, "numbered": numbered, "logo": logo, "status": status,
           "on_key": on_key, "q_quits": q_quits, "hazard_bg": hazard_bg}
    if _tui_ok():
        try:
            return _run_curses(_curses_menu, cfg)
        except curses.error:
            pass
    return _plain_menu(cfg)


def confirm(message, default=False):
    items = [MenuItem(tr("yes"), True), MenuItem(tr("no"), False)]
    res = list_menu(tr("confirm.title"), items, subtitle=message, selected=0 if default else 1,
                    hint=tr("hint.nav"), q_quits=True)
    return bool(res and res.value)


def _curses_input(stdscr, title, prompt, initial, secret=False, hazard_bg=False):
    try:
        curses.curs_set(1)
    except curses.error:
        pass
    buf, cur, off = list(initial), len(initial), 0
    while True:
        _setup_colors()
        rows, cols = _sync_curses_size(stdscr)
        stdscr.erase()
        if hazard_bg:
            _draw_hazard_background(stdscr, rows, cols)
        W = min(cols - 2, 72)
        inner = W - 4
        H = 7
        y0, x0 = max(0, (rows - H) // 2), (cols - W) // 2
        if hazard_bg:
            _clear_box_interior(stdscr, y0, x0, W, H)
        _draw_box(stdscr, y0, x0, W, H, title)
        for i, ln in enumerate(wrap_text(prompt, inner)[:2]):
            _safe_add(stdscr, y0 + 1 + i, x0 + 2, ln, A("bold"))
        field_w = inner - 2
        rendered = ["•" * len(buf)] if secret else buf
        while dw("".join(rendered[off:cur])) > field_w - 1:
            off += 1
        while cur < off:
            off -= 1
        shown = clip("".join(rendered[off:]), field_w)
        _safe_add(stdscr, y0 + 3, x0 + 2, "❯ " + shown + " " * (field_w - dw(shown)), A("a"))
        _safe_add(stdscr, y0 + 5, x0 + 2, clip(tr("hint.input"), inner), A("dim"))
        stdscr.move(y0 + 3, min(x0 + 4 + dw("".join(rendered[off:cur])), x0 + W - 3))
        stdscr.refresh()
        try:
            k = stdscr.get_wch()
        except curses.error:
            continue
        if k == curses.KEY_RESIZE:
            if hasattr(curses, "update_lines_cols"):
                curses.update_lines_cols()
            stdscr.clear()
            continue
        if k in ("\n", "\r", curses.KEY_ENTER):
            text = "".join(buf).strip()
            if text:
                return text
        elif k == "\x1b":
            return None
        elif k in ("\x7f", "\b") or k == curses.KEY_BACKSPACE:
            if cur > 0:
                del buf[cur - 1]
                cur -= 1
        elif k == curses.KEY_DC:
            if cur < len(buf):
                del buf[cur]
        elif k == curses.KEY_LEFT:
            cur = max(0, cur - 1)
        elif k == curses.KEY_RIGHT:
            cur = min(len(buf), cur + 1)
        elif k == curses.KEY_HOME:
            cur = 0
        elif k == curses.KEY_END:
            cur = len(buf)
        elif isinstance(k, str) and k.isprintable():
            buf.insert(cur, k)
            cur += 1


def text_input(title, prompt, initial="", secret=False, hazard_bg=False):
    if _tui_ok():
        try:
            return _run_curses(_curses_input, title, prompt, initial, secret, hazard_bg)
        except curses.error:
            pass
    try:
        ans = input("  %s%s%s " % (S.bold, prompt, S.reset)).strip()
    except EOFError:
        return None
    return ans or None


def prompt_owner_password(action_label="Owner Panel", hazard_bg=True):
    """Prompts for owner password in a TUI box and verifies against stored hash."""
    first_setup = _get_stored_owner_pass_record() is None
    prompt_msg = (
        "Set your Owner Panel password to unlock: %s" % action_label
        if first_setup
        else "Enter Owner Password to authorize: %s" % action_label
    )
    entered = text_input("Owner Authorization", prompt_msg, secret=True, hazard_bg=hazard_bg)
    if entered is None:
        return False
    if _verify_or_set_owner_password(entered):
        return True
    text_input("Access Denied", "Incorrect password for %s. Press Enter or Esc." % action_label, hazard_bg=hazard_bg)
    return False


def _curses_pager(stdscr, title, lines, hint, hazard_bg=False):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    top = 0
    while True:
        _setup_colors()
        rows, cols = _sync_curses_size(stdscr)
        stdscr.erase()
        if hazard_bg:
            _draw_hazard_background(stdscr, rows, cols)
        W = min(cols - 2, 88)
        inner = W - 4
        H = max(6, rows - 2)
        y0, x0 = max(0, (rows - H) // 2), (cols - W) // 2
        body = max(1, H - 4)
        wrapped = []
        for text, attr in lines:
            for ln in (wrap_text(text, inner) if text else [""]):
                wrapped.append((ln, attr))
        top = max(0, min(top, max(0, len(wrapped) - body)))
        if hazard_bg:
            _clear_box_interior(stdscr, y0, x0, W, H)
        _draw_box(stdscr, y0, x0, W, H, title)
        for i in range(body):
            if top + i < len(wrapped):
                ln, attr = wrapped[top + i]
                _safe_add(stdscr, y0 + 1 + i, x0 + 2, clip(ln, inner), A(attr) if attr != "head" else A("s") | curses.A_BOLD)
        _safe_add(stdscr, y0 + H - 3, x0 + 2, "─" * inner, A("dim"))
        pos = "%d/%d" % (min(len(wrapped), top + body), len(wrapped))
        _draw_segments(stdscr, y0 + H - 2, x0, inner, [(hint, "dim")], True)
        _safe_add(stdscr, y0 + H - 2, x0 + W - 3 - dw(pos), pos, A("dim"))
        stdscr.refresh()
        try:
            k = stdscr.get_wch()
        except curses.error:
            continue
        if k == curses.KEY_RESIZE:
            if hasattr(curses, "update_lines_cols"):
                curses.update_lines_cols()
            stdscr.clear()
            continue
        if k == curses.KEY_UP or k == "k":
            top -= 1
        elif k == curses.KEY_DOWN or k == "j":
            top += 1
        elif k == curses.KEY_PPAGE:
            top -= body
        elif k == curses.KEY_NPAGE or k == " ":
            top += body
        elif k == curses.KEY_HOME:
            top = 0
        elif k == curses.KEY_END:
            top = len(wrapped)
        elif k in ("q", "\x1b", "\n", "\r", curses.KEY_ENTER):
            return None


def pager(title, lines, hazard_bg=False):
    """lines: list of (text, attr) where attr is plain/bold/dim/p/s/a/ok/warn/err/head."""
    if _tui_ok():
        try:
            return _run_curses(_curses_pager, title, lines, tr("hint.pager"), hazard_bg)
        except curses.error:
            pass
    print("\n  %s%s%s%s" % (S.bold, S.p, title, S.reset))
    for text, attr in lines:
        print("  " + text)
    print()


# ============================================================================
# Web search
# ============================================================================


def has_internet_connection(timeout=2.5):
    for host, port in (("1.1.1.1", 53), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


class _DDGResultParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self._current = None
        self._capture_title = False
        self._capture_snippet = False
        self._buf = []

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        cls = attr_dict.get("class", "") or ""
        if tag == "a" and "result__a" in cls:
            self._current = {"title": "", "url": self._unwrap_ddg_url(attr_dict.get("href", "")), "snippet": ""}
            self._capture_title = True
            self._buf = []
        elif self._current is not None and "result__snippet" in cls:
            self._capture_snippet = True
            self._buf = []

    def handle_data(self, data):
        if self._capture_title or self._capture_snippet:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._capture_title and tag == "a":
            self._capture_title = False
            if self._current is not None:
                self._current["title"] = " ".join("".join(self._buf).split())
            self._buf = []
        elif self._capture_snippet and tag in ("a", "div", "span"):
            self._capture_snippet = False
            if self._current is not None:
                self._current["snippet"] = " ".join("".join(self._buf).split())
                if self._current["title"] or self._current["snippet"]:
                    self.results.append(self._current)
                self._current = None
            self._buf = []

    @staticmethod
    def _unwrap_ddg_url(href):
        if href and "uddg=" in href:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
            if qs.get("uddg"):
                return qs["uddg"][0]
        return href or ""


def search_the_web(query, max_results=5):
    """Returns (results, error). error is NO_INTERNET_MSG when offline."""
    if not has_internet_connection():
        return None, NO_INTERNET_MSG
    url = "%s?%s" % (DDG_HTML_URL, urllib.parse.urlencode({"q": query}))
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=8) as res:
            html_text = res.read().decode("utf-8", errors="ignore")
        parser = _DDGResultParser()
        parser.feed(html_text)
        return parser.results[:max_results], None
    except urllib.error.URLError:
        if not has_internet_connection():
            return None, NO_INTERNET_MSG
        return [], "Could not reach search results right now."
    except Exception as e:
        return [], "Web search error: %s" % e


def format_web_results_for_prompt(results):
    lines = []
    for idx, r in enumerate(results or [], 1):
        lines.append("[%d] %s\n    URL: %s\n    Summary: %s" % (
            idx, r.get("title") or "Untitled", r.get("url") or "", r.get("snippet") or ""))
    return "\n".join(lines)


def should_auto_web_search(prompt):
    if get_setting("web_search") != "auto":
        return False
    text = prompt.lower()
    if is_time_question(prompt) or user_claims_ownership_without_proof(prompt):
        return False
    if any(p in text for p in ("tgemini", "terminal gemini", "owner_key", "this project", "who made you",
                               "who created you", "your creator")):
        return False
    triggers = ("search", "look up", "google", "website", "websites", "links", "news", "latest", "price",
                "docs", "documentation", "weather", "who won", "what happened")
    return any(t in text for t in triggers)


# ============================================================================
# Ollama: models, translation, streaming chat
# ============================================================================


def ollama_models():
    try:
        with urllib.request.urlopen(OLLAMA_TAGS_URL, timeout=1.5) as res:
            data = json.loads(res.read().decode("utf-8"))
            return [{"name": m.get("name", ""), "size": m.get("size", 0)} for m in data.get("models", [])]
    except Exception:
        return []


def get_installed_models():
    return [m["name"] for m in ollama_models()]


def _human_size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%.1f %s" % (n, unit)) if unit != "B" else "%d B" % n
        n /= 1024.0


def pull_model(model):
    print("\n  %s%s%s\n" % (S.p, tr("msg.pulling", model=model), S.reset))
    try:
        rc = subprocess.run(["ollama", "pull", model]).returncode
    except FileNotFoundError:
        rc = 1
    if rc != 0:
        print("  %s%s%s\n" % (S.err, tr("msg.pull_failed", model=model), S.reset))
    return rc == 0


def ensure_ollama_and_select_model():
    """Starts Ollama if needed, picks a model, and offers to download one on first run."""
    if shutil.which("ollama") is None and not ollama_models():
        show_missing_ollama_warning()
    models = get_installed_models()
    if not models:
        print("  %s%s%s" % (S.dim, tr("msg.ollama_start"), S.reset))
        try:
            subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except FileNotFoundError:
            show_missing_ollama_warning()
        for _ in range(20):
            time.sleep(0.4)
            models = get_installed_models()
            if models or ollama_models():
                break
        models = get_installed_models()
    if not models:
        want = PREFERRED_MODELS[0]
        if confirm(tr("msg.pull_offer", model=want), default=True) and pull_model(want):
            models = get_installed_models()
        if not models:
            print("  %s%s%s\n" % (S.warn, tr("msg.no_models"), S.reset))
            STATE.model = want
            return STATE.model
    choice = os.environ.get("TG_MODEL") or get_setting("model")
    if choice and choice in models:
        STATE.model = choice
        return STATE.model
    for cand in PREFERRED_MODELS:
        if cand in models:
            STATE.model = cand
            return STATE.model
    STATE.model = models[0]
    return STATE.model


def _ollama_json(system, user, timeout=90):
    payload = json.dumps({
        "model": STATE.model, "stream": False, "format": "json", "keep_alive": "15m",
        "options": {"temperature": 0.1, "num_ctx": 4096},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode("utf-8")
    req = urllib.request.Request(OLLAMA_CHAT_URL, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        data = json.loads(res.read().decode("utf-8"))
    return json.loads(data.get("message", {}).get("content", "{}"))


def _translate_chunk(label, chunk):
    system = (
        "You translate terminal user-interface text from English into %s. You receive a JSON object. "
        "Return a JSON object with exactly the same keys and the translated values. Rules: keep placeholders such "
        "as {name} or {app} unchanged; keep these tokens exactly as written when they appear: %s; keep arrows, "
        "numbers and the symbols ↑ ↓ ← → · unchanged; keep every string short like a UI label. Output JSON only."
        % (lang_for_prompt(label), ", ".join(COMMAND_TOKENS)))
    return _ollama_json(system, json.dumps(chunk, ensure_ascii=False))


def translate_interface(label, chunk_size=12):
    """Translates missing UI strings with the local model (cached on disk). Returns True if complete."""
    if lang_code(label) == "en":
        return True
    missing = [k for k in EN if k not in _TR]
    if not missing:
        return True
    if not ollama_models():
        print("  %s%s%s" % (S.warn, tr("msg.translate_nomodel"), S.reset))
        return False
    progress = {"done": 0, "cancel": False, "finished": False}
    total = len(missing)

    def worker():
        for i in range(0, total, chunk_size):
            if progress["cancel"]:
                break
            keys = missing[i:i + chunk_size]
            try:
                out = _translate_chunk(label, {k: EN[k] for k in keys})
            except Exception:
                out = {}
            if progress["cancel"]:
                break
            for k in keys:
                v = out.get(k) if isinstance(out, dict) else None
                if _valid_translation(EN[k], v):
                    _TR[k] = v.strip()
            progress["done"] += len(keys)
            _save_translation_cache(label)
        progress["finished"] = True

    threading.Thread(target=worker, daemon=True).start()
    name = lang_for_prompt(label)
    print("\n  %s%s%s" % (S.bold, tr("msg.translating", lang=name), S.reset))
    print("  %s%s%s" % (S.dim, tr("msg.translate_skip"), S.reset))
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    n = 0
    with raw_noecho():
        while not progress["finished"]:
            frac = progress["done"] / float(total)
            bar = "█" * int(frac * 24) + "░" * (24 - int(frac * 24))
            sys.stdout.write("\r  %s%s%s %s %d/%d " % (S.p, frames[n % len(frames)], S.reset, bar, progress["done"], total))
            sys.stdout.flush()
            n += 1
            if _ctrl_n_pressed():
                progress["cancel"] = True
                break
            time.sleep(0.12)
    sys.stdout.write("\r\033[K")
    _save_translation_cache(label)
    complete = all(k in _TR for k in EN)
    print("  %s%s%s\n" % (S.ok if complete else S.warn,
                          tr("msg.translate_done") if complete else tr("msg.translate_partial"), S.reset))
    return complete


def trim_messages(messages, budget_chars):
    """Keeps the newest messages that fit the budget (always at least the last one)."""
    kept, used = [], 0
    for m in reversed(messages):
        used += len(m["content"])
        if used > budget_chars and kept:
            break
        kept.append(m)
    return list(reversed(kept))


def ask_ollama_stream(model_name, messages):
    if messages:
        _tg_last = messages[-1].get("content", "") if isinstance(messages[-1], dict) else str(messages[-1])
        _tg_fast = tg_fast_reply(_tg_last, messages[:-1]) if "tg_fast_reply" in globals() else None
        if _tg_fast is not None:
            return _tg_fast, {"eval_count": 0, "eval_duration": 1}, None
    """Streams a reply. Returns (text, stats, error). Ctrl+N stops generation."""
    payload = json.dumps({
        "model": model_name, "messages": messages, "stream": True, "keep_alive": get_setting("keep_alive"),
        "options": {"temperature": get_setting("temperature"), "top_p": get_setting("top_p"), "num_ctx": get_setting("num_ctx")},
    }).encode("utf-8")
    q = queue.Queue()
    stop = threading.Event()
    holder = {}

    def reader():
        try:
            req = urllib.request.Request(OLLAMA_CHAT_URL, data=payload, headers={"Content-Type": "application/json"})
            res = urllib.request.urlopen(req, timeout=300)
            holder["res"] = res
            for raw in res:
                if stop.is_set():
                    break
                line = raw.decode("utf-8", "ignore").strip()
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                except ValueError:
                    continue
                if chunk.get("error"):
                    q.put(("error", chunk["error"]))
                    return
                piece = chunk.get("message", {}).get("content", "")
                if piece:
                    q.put(("tok", piece))
                if chunk.get("done"):
                    q.put(("stats", chunk))
                    break
            q.put(("done", None))
        except Exception as e:
            q.put(("done", None) if stop.is_set() else ("error", str(e)))

    renderer = StreamRenderer(markdown=get_setting("markdown"), math=get_setting("math"))
    full, stats, err, stopped, started = [], {}, None, False, False
    spinner = get_setting("animations") and sys.stdout.isatty()
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    print("\n  %s%s✦ %s%s\n  " % (S.bold, S.p, DISPLAY_NAME, S.reset), end="", flush=True)
    threading.Thread(target=reader, daemon=True).start()
    tick = 0
    with raw_noecho():
        while True:
            try:
                kind, val = q.get(timeout=0.06)
            except queue.Empty:
                if _ctrl_n_pressed():
                    stopped = True
                    break
                if spinner and not started:
                    sys.stdout.write("\r  %s%s %s%s" % (S.dim, frames[tick % len(frames)], tr("chat.thinking"), S.reset))
                    sys.stdout.flush()
                    tick += 1
                continue
            if kind == "tok":
                if not started:
                    started = True
                    if spinner:
                        sys.stdout.write("\r\033[K  ")
                full.append(val)
                renderer.feed(val)
                if _ctrl_n_pressed():
                    stopped = True
                    break
            elif kind == "stats":
                stats = val
            elif kind == "error":
                err = val
                break
            else:
                break
        if stopped:
            stop.set()
            with contextlib.suppress(Exception):
                holder["res"].close()
    if spinner and not started:
        sys.stdout.write("\r\033[K  ")
    renderer.finish()
    if stopped:
        print("\n\n  %s[%s]%s\n" % (S.warn, tr("chat.stopped"), S.reset))
    else:
        print("\n")
    return "".join(full).strip(), stats, err


# ============================================================================
# Memory & RAM management
# ============================================================================


def get_live_ram_info():
    rss = 0.0
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    rss = int(line.split()[1]) / 1024.0
                    break
    except Exception:
        pass
    gb = 0.0
    try:
        with urllib.request.urlopen(OLLAMA_PS_URL, timeout=1.0) as res:
            for m in json.loads(res.read().decode("utf-8")).get("models", []):
                gb += m.get("size", 0) / (1024 ** 3)
    except Exception:
        pass
    if gb > 0:
        return "%s CLI RSS ~%.1f MB; loaded Ollama model (%s) ~%.2f GB." % (DISPLAY_NAME, rss, STATE.model, gb)
    return "%s CLI RSS ~%.1f MB (Ollama model unloaded)." % (DISPLAY_NAME, rss)


def trim_python_heap_ram():
    gc.collect()
    try:
        libc = ctypes.CDLL("libc.so.6")
        if hasattr(libc, "malloc_trim"):
            libc.malloc_trim(0)
    except Exception:
        pass


def unload_loaded_ollama_models(kill_runners=False):
    names = {STATE.model} if STATE.model else set()
    try:
        with urllib.request.urlopen(OLLAMA_PS_URL, timeout=1.5) as res:
            for item in json.loads(res.read().decode("utf-8")).get("models", []):
                if item.get("name"):
                    names.add(item["name"])
    except Exception:
        pass
    for name in names:
        try:
            body = json.dumps({"model": name, "messages": [], "stream": False, "keep_alive": 0}).encode("utf-8")
            req = urllib.request.Request(OLLAMA_CHAT_URL, data=body, headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=2).close()
        except Exception:
            pass
        with contextlib.suppress(Exception):
            subprocess.run(["ollama", "stop", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    if kill_runners:
        try:
            out = subprocess.check_output(["ps", "-eo", "pid,args"], text=True, errors="ignore")
            for line in out.splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) == 2 and parts[0].isdigit() and "ollama" in parts[1] and ("runner" in parts[1] or "llama" in parts[1]):
                    with contextlib.suppress(ProcessLookupError):
                        os.kill(int(parts[0]), signal.SIGTERM)
        except Exception:
            pass


def kill_other_gemini_processes():
    me, parent = os.getpid(), os.getppid()
    script = os.path.abspath(__file__)
    try:
        out = subprocess.check_output(["ps", "-eo", "pid,args"], text=True, errors="ignore")
        for line in out.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) != 2 or not parts[0].isdigit() or int(parts[0]) in (me, parent):
                continue
            if "python" in parts[1] and script in parts[1]:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(int(parts[0]), signal.SIGTERM)
    except Exception:
        pass


def compact_memories():
    """Prunes stale single-hit notes beyond 120 entries and runs VACUUM on memory.db."""
    if not os.path.exists(DB_FILE):
        return
    with contextlib.suppress(sqlite3.Error):
        _db("""DELETE FROM memories WHERE id NOT IN (
                   SELECT id FROM memories
                   WHERE category IN ('profile', 'language')
                   UNION
                   SELECT id FROM memories ORDER BY confidence DESC, id DESC LIMIT 120
               )""")
        _db("VACUUM")


def free_all_tgemini_ram(kill_runners=False):
    unload_loaded_ollama_models(kill_runners=kill_runners)
    kill_other_gemini_processes()
    if get_setting("auto_compact"):
        compact_memories()
    trim_python_heap_ram()


def _save_prompt_history():
    if readline is not None and get_setting("save_history") and sys.stdin.isatty():
        with contextlib.suppress(Exception):
            os.makedirs(BASE_DIR, exist_ok=True)
            readline.write_history_file(HISTORY_FILE)


def cleanup_and_exit(exit_code=0, quiet=False):
    global _CLEANUP_DONE
    _restore_terminal()
    if _CLEANUP_DONE:
        os._exit(exit_code)
    _CLEANUP_DONE = True
    if not quiet:
        print("\n  %s%s%s" % (S.dim, tr("msg.unloading"), S.reset))
    _save_prompt_history()
    record_command_patterns()
    free_all_tgemini_ram()
    if not quiet:
        print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.released", app=DISPLAY_NAME)))
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(exit_code)


def _handle_signal(signum, _frame):
    cleanup_and_exit(130 if signum == signal.SIGINT else 0)


def install_signal_handlers():
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)


# ============================================================================
# Screens
# ============================================================================


def status_text():
    code, native, english, label = resolve_language(STATE.language)
    owner = "  ✓ %s" % tr("val.verified") if STATE.owner else ""
    return "%s · %s · %s%s" % (STATE.model, STATE.user_name, native, owner)


def apply_language(label, announce=True):
    STATE.language = label
    set_stored_language(label)
    save_memory_fact("language", "The user's preferred language is %s" % label)
    load_translations(label)
    if lang_code(label) != "en" and not all(k in _TR for k in EN):
        translate_interface(label)
    if announce:
        print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.lang_set", lang=lang_for_prompt(label))))


def language_picker(first_run=False):
    items = []
    for code, native, english in LANGUAGES:
        label = language_label(code, native, english)
        mark = "✓" if lang_code(STATE.language) == code else ""
        items.append(MenuItem(label if code != "en" else "English", label, search="%s %s %s" % (native, english, code), right=mark))
    items.append(MenuItem(tr("lang.custom"), "__custom__", detail=tr("lang.custom.d"), search="custom other", sticky=True))
    current = lang_code(STATE.language)
    start = next((i for i, (c, _n, _e) in enumerate(LANGUAGES) if c == current), 0)
    title = ("Choose your language · Elige tu idioma · Choisissez votre langue · 选择语言 · اختر لغتك"
             if first_run else tr("lang.title"))
    sub = "" if first_run else tr("lang.subtitle")
    res = list_menu(title if not first_run else "Language", items, subtitle=title if first_run else sub,
                    hint=tr("hint.search"), selected=start, searchable=True)
    if not res:
        return None
    if res.value == "__custom__":
        typed = text_input(tr("lang.title"), tr("lang.custom.prompt"))
        return typed
    return res.value


def change_language(first_run=False):
    label = language_picker(first_run=first_run)
    if label:
        apply_language(label, announce=not first_run)
    return label


def ask_user_name():
    name = text_input(tr("name.title"), tr("name.prompt", app=DISPLAY_NAME), initial=STATE.user_name if STATE.user_name != "User" else "")
    if name:
        set_stored_user_name(name)
        STATE.user_name = " ".join(name.split())
        save_memory_fact("profile", "The local user's display name is %s" % STATE.user_name)
        print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.name_saved", name=STATE.user_name)))
    return name


def model_picker():
    models = ollama_models()

    def items():
        its = [MenuItem(tr("model.auto"), "__auto__", detail=tr("model.auto.d"),
                        right="✓" if not get_setting("model") else "")]
        for m in models:
            its.append(MenuItem(m["name"], m["name"], right=("%s · %s" % (_human_size(m["size"]), tr("model.current")))
                                if m["name"] == STATE.model else _human_size(m["size"])))
        its.append(MenuItem(tr("model.pull"), "__pull__", detail=tr("model.pull.d")))
        return its

    res = list_menu(tr("model.title"), items, subtitle=tr("model.subtitle"), hint=tr("hint.nav"))
    if not res:
        return
    if res.value == "__pull__":
        name = text_input(tr("model.pull"), tr("model.pull.prompt"))
        if name and pull_model(name.strip()):
            set_setting("model", name.strip())
            STATE.model = name.strip()
        return
    if res.value == "__auto__":
        set_setting("model", "")
        STATE.model = next((c for c in PREFERRED_MODELS if c in [m["name"] for m in models]),
                           models[0]["name"] if models else STATE.model)
    else:
        set_setting("model", res.value)
        STATE.model = res.value
    print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.model_set", model=STATE.model)))


def history_screen():
    while True:
        chats = [c for c in list_chats() if c[3] > 0]
        if not chats:
            pager(tr("history.title"), [(tr("msg.no_chats"), "dim")])
            return None
        items = [MenuItem(c[1], c[0], detail="%s · %s" % (c[2], tr("history.messages", n=c[3])), right=c[2]) for c in chats]

        def on_key(k, item):
            if k == "d":
                if confirm(tr("confirm.delete_chat")):
                    delete_chat(item.value)
                return MenuChoice("__refresh__", 0)
            return None

        res = list_menu(tr("history.title"), items, subtitle=tr("history.subtitle"), hint=tr("hint.history"), on_key=on_key)
        if not res:
            return None
        if res.value == "__refresh__":
            continue
        return load_chat(res.value)


def show_memory():
    lines = [(tr("mem.profile"), "head"), ("%s · %s" % (STATE.user_name, lang_for_prompt(STATE.language)), "plain"),
             ("%s: %s" % (tr("mem.owner"), tr("val.verified") if STATE.owner else tr("val.notverified")), "ok" if STATE.owner else "dim"),
             ("", "plain"), (tr("mem.learned"), "head")]
    mems = _db("SELECT category, fact, confidence FROM memories ORDER BY confidence DESC, id DESC", fetch="all") or []
    lines += [("• [%s] %s (x%d)" % (c, f, n), "plain") for c, f, n in mems] or [(tr("mem.none"), "dim")]
    lines += [("", "plain"), (tr("mem.patterns"), "head")]
    pats = _db("SELECT base_cmd, count FROM command_patterns ORDER BY count DESC LIMIT 10", fetch="all") or []
    lines += [("• %s (%d %s)" % (c, n, tr("mem.times")), "plain") for c, n in pats] or [(tr("mem.patterns_none"), "dim")]
    pager(tr("memory.title"), lines)


COMMANDS = [
    ("/menu", "cmd.menu"), ("/new", "cmd.new"), ("/history", "cmd.history"), ("/settings", "cmd.settings"),
    ("/language", "cmd.language"), ("/model", "cmd.model"), ("/memory", "cmd.memory"), ("/name", "cmd.name"),
    ("/search <query>", "cmd.search"), ("/run <command>", "cmd.run"), ("/explain <command>", "cmd.explain"),
    ("/export", "cmd.export"), ("/clear", "cmd.clear"), ("/owner", "cmd.owner"), ("/forget", "cmd.forget"),
    ("/kill", "cmd.kill"), ("/about", "cmd.about"),
    ("/help", "cmd.help"), ("/exit", "cmd.exit"),
]


def show_help():
    lines = [(tr("help.commands"), "head")]
    lines += [("%-20s %s" % (c, tr(k)), "plain") for c, k in COMMANDS]
    lines += [("", "plain"), (tr("help.keys"), "head")]
    lines += [("• " + tr(k), "plain") for k in ("key.slash", "key.tab", "key.ctrln", "key.ctrlc")]
    pager(tr("help.title"), lines)


def show_about():
    lines = [("%s · %s" % (DISPLAY_NAME, SUBHEADING_NAME), "head"), ("", "plain"),
             ("%s: %s" % (tr("about.version"), APP_VERSION), "plain"),
             ("%s: %s" % (tr("about.creator"), APP_CREATOR), "plain"),
             ("%s: %s" % (tr("about.created"), APP_CREATED_DATE), "plain"),
             ("%s: %s" % (tr("about.status"), APP_RELEASE_STATUS), "plain"),
             ("%s: %s" % (tr("about.license"), APP_LICENSE), "plain"),
             ("%s: %s" % (tr("about.source"), APP_REPO_URL), "plain"),
             ("%s: %s" % (tr("about.data"), BASE_DIR), "plain"), ("", "plain"),
             (tr("about.privacy"), "dim"), ("", "plain"), (tr("about.disclaimer"), "dim")]
    pager(tr("about.title"), lines)


def rescan_owner(verbose=True):
    print("\n  %s%s%s" % (S.dim, tr("msg.owner_scanning"), S.reset))
    start_background_owner_scan()
    wait_for_owner_scan_result(timeout=8.0)
    if not _OWNER_SCAN_EVENT.is_set():
        print("  %s%s%s\n" % (S.warn, tr("msg.owner_wait"), S.reset))
        return
    STATE.owner = bool(_OWNER_SCAN_RESULT)
    if STATE.owner:
        print("  %sOK%s %s" % (S.ok, S.reset, tr("msg.owner_ok")))
    else:
        print("  %s%s%s" % (S.err, tr("msg.owner_none"), S.reset))
    if verbose:
        for note in _OWNER_SCAN_NOTES:
            print("  %s- %s%s" % (S.dim, note, S.reset))
    print()


def owner_panel_screen():
    if not STATE.owner:
        return
    if not prompt_owner_password("Enter Owner Panel", hazard_bg=True):
        return

    sel = 0
    while True:
        installed = get_installed_models()
        candidates = list(dict.fromkeys(PREFERRED_MODELS + installed)) or [STATE.model]
        items = [
            MenuItem(
                "View Owner Key",
                "view_key",
                detail="Display the active owner key from owner_key.txt (password-protected).",
                right="Reveal",
            ),
            MenuItem(
                "Shuffle Owner Key",
                "shuffle_key",
                detail="Generate a new key and overwrite owner_key.txt + owner.sha256 in %s." % BASE_DIR,
                right="Shuffle",
            ),
            MenuItem(
                "Strict Owner Verification",
                "strict_owner",
                detail="Require verified key & enforce strict owner factual boundaries in prompts.",
                right="ON" if STATE.strict_owner else "OFF",
            ),
            MenuItem(
                "Background Owner Key Scan",
                "auto_owner_scan",
                detail="Scan home/user folders automatically on startup for owner_key.txt.",
                right="ON" if STATE.auto_owner_scan else "OFF",
            ),
            MenuItem(
                "Owner Diagnostics Mode",
                "owner_debug",
                detail="Include extra runtime/owner diagnostics in owner inspection views.",
                right="ON" if STATE.owner_debug else "OFF",
            ),
            MenuItem(
                "Switch Active Model",
                "switch_model",
                detail="Cycle active Ollama model (%s)." % ", ".join(candidates),
                right=STATE.model,
            ),
            MenuItem(
                "System & Database Inspector",
                "inspect_sys",
                detail="View SQLite table counts, data directory paths, and live RAM usage.",
                right="Inspect",
            ),
        ]
        res = list_menu(
            "Owner Panel",
            items,
            subtitle="Verified Owner Controls · Password required for every change",
            hint=tr("hint.nav"),
            selected=sel,
            numbered=True,
            status="Owner: %s · %s" % (STATE.user_name, get_live_ram_info()),
            hazard_bg=True,
        )
        if not res:
            return
        sel = res.index
        act = res.value

        if act == "view_key":
            if prompt_owner_password("View Owner Key", hazard_bg=True):
                key_val, key_path = read_current_owner_key()
                if key_val:
                    lines = [
                        ("Active Owner Key", "head"),
                        ("File: %s" % key_path, "dim"),
                        ("", "plain"),
                        ("key=%s" % key_val, "ok"),
                        ("", "plain"),
                        ("Keep this key private. Use Shuffle Owner Key if leaked.", "warn"),
                    ]
                else:
                    lines = [
                        ("Owner Key Not Found", "head"),
                        ("No matching %s file was found on disk." % OWNER_FILE_NAME, "err"),
                    ]
                pager("Owner Key", lines, hazard_bg=True)
        elif act == "shuffle_key":
            if prompt_owner_password("Shuffle Owner Key", hazard_bg=True):
                new_path, new_key = shuffle_owner_key()
                start_background_owner_scan()
                STATE.owner = wait_for_owner_scan_result(timeout=4.0)
                lines = [
                    ("Owner Key Shuffled", "head"),
                    ("Updated: %s" % new_path, "plain"),
                    ("Updated hash: %s" % OWNER_HASH_FILE, "plain"),
                    ("", "plain"),
                    ("New key=%s" % new_key, "ok"),
                    ("", "plain"),
                    ("Previous keys are now invalid.", "warn"),
                ]
                pager("New Owner Key", lines, hazard_bg=True)
        elif act == "strict_owner":
            if prompt_owner_password("Toggle Strict Owner Verification", hazard_bg=True):
                STATE.strict_owner = not STATE.strict_owner
        elif act == "auto_owner_scan":
            if prompt_owner_password("Toggle Background Owner Key Scan", hazard_bg=True):
                STATE.auto_owner_scan = not STATE.auto_owner_scan
        elif act == "owner_debug":
            if prompt_owner_password("Toggle Owner Diagnostics Mode", hazard_bg=True):
                STATE.owner_debug = not STATE.owner_debug
        elif act == "switch_model":
            if prompt_owner_password("Switch Active Model", hazard_bg=True):
                idx = candidates.index(STATE.model) if STATE.model in candidates else -1
                nxt = candidates[(idx + 1) % len(candidates)]
                STATE.model = nxt
                set_setting("model", nxt)
        elif act == "inspect_sys":
            if prompt_owner_password("Inspect System & Database", hazard_bg=True):
                c_cnt = (_db("SELECT COUNT(*) FROM chats", fetch="one") or (0,))[0]
                m_cnt = (_db("SELECT COUNT(*) FROM messages", fetch="one") or (0,))[0]
                f_cnt = (_db("SELECT COUNT(*) FROM memories", fetch="one") or (0,))[0]
                p_cnt = (_db("SELECT COUNT(*) FROM command_patterns", fetch="one") or (0,))[0]
                lines = [
                    ("Owner Panel Diagnostics", "head"),
                    ("Base Dir: %s" % BASE_DIR, "plain"),
                    ("Database: %s" % DB_FILE, "plain"),
                    ("Chats: %d | Messages: %d | Memories: %d | Cmd Patterns: %d" % (c_cnt, m_cnt, f_cnt, p_cnt), "plain"),
                    ("RAM: %s" % get_live_ram_info(), "plain"),
                    ("Strict Owner: %s | Auto Scan: %s | Debug: %s" % (
                        STATE.strict_owner, STATE.auto_owner_scan, STATE.owner_debug), "dim"),
                ]
                pager("Owner Diagnostics", lines, hazard_bg=True)


GROUPS = [
    ("group.general", [("language", "action"), ("name", "action"), ("model", "action"), ("theme", "setting")]),
    ("group.chat", [("style", "setting"), ("temperature", "setting"), ("top_p", "setting"), ("num_ctx", "setting"), ("history_limit", "setting"),
                    ("keep_alive", "setting"), ("web_search", "setting"), ("search_results", "setting"),
                    ("learn", "setting")]),
    ("group.interface", [("math", "setting"), ("markdown", "setting"), ("status_line", "setting"), ("animations", "setting")]),
    ("group.privacy", [("confirm_run", "setting"), ("save_history", "setting"), ("auto_compact", "setting"), ("owner", "action"),
                       ("clearmem", "action")]),
]


def _settings_items():
    its = []
    for gkey, rows in GROUPS:
        its.append(MenuItem(tr(gkey), selectable=False))
        for key, kind in rows:
            label, detail = tr("set." + key), tr("set.%s.d" % key)
            if kind == "setting":
                right = "◀ %s ▶" % setting_display(key)
            elif key == "language":
                right = resolve_language(STATE.language)[1]
            elif key == "name":
                right = STATE.user_name
            elif key == "model":
                right = STATE.model
            elif key == "owner":
                right = tr("val.verified") if STATE.owner else tr("val.notverified")
            else:
                right = ""
            its.append(MenuItem(label, key, detail=detail, right=right))
    return its


def settings_screen():
    selected = 1

    def on_key(k, item):
        if item.value in SETTINGS_SPEC and not isinstance(item.value, int):
            if k == curses.KEY_RIGHT or k == "l":
                cycle_setting(item.value, 1)
            elif k == curses.KEY_LEFT or k == "h":
                cycle_setting(item.value, -1)
        return None

    while True:
        res = list_menu(tr("settings.title"), _settings_items, subtitle=tr("settings.subtitle", app=DISPLAY_NAME),
                        hint=tr("hint.settings"), selected=selected, on_key=on_key if curses else None)
        if not res:
            return
        selected = res.index
        key = res.value
        if key in SETTINGS_SPEC:
            cycle_setting(key, 1)
        elif key == "language":
            change_language()
        elif key == "name":
            ask_user_name()
        elif key == "model":
            model_picker()
        elif key == "owner":
            rescan_owner()
            wait_enter()
        elif key == "clearmem":
            if confirm(tr("msg.cleared")[:-1] + "?"):
                clear_memories()


def wait_enter():
    if sys.stdin.isatty():
        with contextlib.suppress(EOFError):
            input("  %s↵%s " % (S.dim, S.reset))


def clear_memories():
    _db("DELETE FROM memories")
    _db("DELETE FROM command_patterns")
    save_memory_fact("profile", "The local user's display name is %s" % STATE.user_name)
    save_memory_fact("language", "The user's preferred language is %s" % STATE.language)
    print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.cleared")))


def main_menu():
    sel = 0
    while True:
        chats = [c for c in list_chats() if c[3] > 0]
        its = [MenuItem(tr("menu.new"), "new", detail=tr("menu.new.d"))]
        if chats:
            its.append(MenuItem(tr("menu.continue"), "continue", detail=tr("menu.continue.d", title=chats[0][1])))
        its += [
            MenuItem(tr("menu.history"), "history", detail=tr("menu.history.d")),
            MenuItem(tr("menu.settings"), "settings", detail=tr("menu.settings.d")),
            MenuItem(tr("menu.language"), "language", detail=tr("menu.language.d", app=DISPLAY_NAME)),
            MenuItem(tr("menu.model"), "model", detail=tr("menu.model.d")),
            MenuItem(tr("menu.memory"), "memory", detail=tr("menu.memory.d", app=DISPLAY_NAME)),
            MenuItem(tr("menu.help"), "help", detail=tr("menu.help.d")),
            MenuItem(tr("menu.about"), "about", detail=tr("menu.about.d")),
            MenuItem(tr("menu.quit"), "quit", detail=tr("menu.quit.d")),
        ]
        if STATE.owner:
            its.append(MenuItem(tr("menu.owner_panel"), "owner_panel", detail=tr("menu.owner_panel.d"), color_key="pure_red"))
        if not _tui_ok():
            print_banner()
        res = list_menu(tr("menu.title") + " · " + APP_VERSION, its, subtitle=tr("menu.subtitle"), hint=tr("hint.main"),
                        selected=sel, numbered=True, logo=True, status=status_text(), q_quits=True)
        if not res:
            return "quit"
        sel = res.index
        if res.value == "settings":
            settings_screen()
        elif res.value == "language":
            change_language()
        elif res.value == "model":
            model_picker()
        elif res.value == "memory":
            show_memory()
        elif res.value == "help":
            show_help()
        elif res.value == "about":
            show_about()
        elif res.value == "owner_panel":
            owner_panel_screen()
        else:
            return res.value


def print_banner():
    os.system("clear" if os.name == "posix" else "cls")
    for ck, left, right in LOGO:
        col = {"p": S.p, "s": S.s, "a": S.a}[ck]
        print("  %s%s%s%s%s%s" % (col, left, S.reset, S.bold, S.white + right, S.reset))
    print("\n  %s%s%s (%s)%s" % (S.bold, S.white, SUBHEADING_NAME, APP_VERSION, S.reset))
    print("  By: %s | Created: %s | %s\n" % (APP_CREATOR, APP_CREATED_DATE, APP_UPDATED_DATE))


# ============================================================================
# Chat
# ============================================================================


def print_chat_header():
    native = resolve_language(STATE.language)[1]
    owner = " · ✓ %s" % tr("val.verified") if STATE.owner else ""
    for ck, left, right in LOGO:
        col = {"p": S.p, "s": S.s, "a": S.a}[ck]
        print("  %s%s%s%s%s%s" % (col, left, S.reset, S.bold, S.white + right, S.reset))
    print("\n  %s%s%s (%s)%s" % (S.bold, S.white, SUBHEADING_NAME, APP_VERSION, S.reset))
    print("  %sBy: %s | Created: %s | %s%s" % (S.dim, APP_CREATOR, APP_CREATED_DATE, APP_UPDATED_DATE, S.reset))
    print("  %s>%s %s✦ %s%s  %s%s · %s · %s%s%s" % (
        S.bold + S.a, S.reset, S.bold + S.p, DISPLAY_NAME, S.reset,
        S.dim, STATE.user_name, native, STATE.model, owner, S.reset))
    print("  %s%s%s\n" % (S.dim, tr("chat.hint"), S.reset))


def print_recent(chat):
    for m in chat["messages"][-6:]:
        who = ("❯ " + STATE.user_name) if m["role"] == "user" else "✦ " + DISPLAY_NAME
        text = " ".join(m["content"].split())
        print("  %s%s%s  %s%s%s" % (S.p if m["role"] == "user" else S.s, who, S.reset, S.dim, clip(text, max(20, term_cols() - 8 - dw(who))), S.reset))
    if chat["messages"]:
        print()


def _setup_readline():
    if readline is None or not sys.stdin.isatty():
        return
    if get_setting("save_history"):
        with contextlib.suppress(Exception):
            readline.read_history_file(HISTORY_FILE)
    readline.set_history_length(500)
    cmds = [c.split()[0] for c, _ in COMMANDS]

    def completer(text, state):
        opts = [c for c in cmds if c.startswith(text)] if text.startswith("/") else []
        return opts[state] if state < len(opts) else None

    readline.set_completer(completer)
    readline.set_completer_delims(" \t\n")
    if "libedit" in (readline.__doc__ or ""):
        readline.parse_and_bind("bind ^I rl_complete")
    else:
        readline.parse_and_bind("tab: complete")


def read_user_input():
    if readline is not None and sys.stdin.isatty():
        prompt = "  \001%s%s\002❯\001%s\002 " % (S.bold, S.s, S.reset)
    else:
        prompt = "  ❯ "
    raw = input(prompt)
    cleaned = redact_owner_key(raw.strip())
    if cleaned != raw.strip() and readline is not None:
        with contextlib.suppress(Exception):
            readline.remove_history_item(readline.get_current_history_length() - 1)
    return cleaned


def is_help_request(prompt):
    clean = re.sub(r"[^\w\s]", "", prompt.lower()).strip()
    exact = {"help", "help menu", "gemini help", "tgemini help", "gemini_commands", "gemini commands", "commands",
             "whats your commands", "what are your commands", "show commands", "list commands"}
    return clean in exact or clean.startswith(("what are your command", "whats your command", "show me your command"))


LEGACY_COMMANDS = [
    ("gemini terminalc_explain", "/explain"), ("gemini terminal_run", "/run"), ("gemini search", "/search"),
    ("gemini exit", "/exit"), ("gemini kill", "/kill"),
    ("gemini help", "/help"), ("gemini_commands", "/help"), ("gemini commands", "/help"),
]


def normalize_command(text):
    text = text.strip()
    low = text.lower()
    for old, new in LEGACY_COMMANDS:
        if low == old or low.startswith(old + " "):
            return new + text[len(old):]
    if is_help_request(text):
        return "/help"
    if low in ("exit", "quit", ":q", "/quit"):
        return "/exit"
    if low in ("/lang", "language", "change language"):
        return "/language"
    return text


def command_palette():
    items = [MenuItem(c, c.split()[0], detail=tr(k), search="%s %s" % (c, tr(k))) for c, k in COMMANDS]
    res = list_menu(tr("palette.title"), items, hint=tr("hint.search"), searchable=True)
    if not res:
        return None
    if res.value in ("/search", "/run", "/explain"):
        arg = text_input(tr("palette.title"), tr("palette.arg", cmd=res.value))
        return "%s %s" % (res.value, arg) if arg else None
    return res.value


def export_chat(chat):
    if not chat["messages"]:
        print("  %s%s%s\n" % (S.warn, tr("msg.export_empty"), S.reset))
        return
    slug = re.sub(r"[^A-Za-z0-9]+", "-", chat["title"]).strip("-")[:40] or "chat"
    path = os.path.join(os.path.expanduser("~"), "TGemini-%s-%s.md" % (slug, datetime.now().strftime("%Y%m%d-%H%M")))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# %s\n\n_%s %s · %s_\n\n" % (chat["title"], DISPLAY_NAME, APP_VERSION, chat["updated"]))
        for m in chat["messages"]:
            fh.write("**%s**\n\n%s\n\n" % (STATE.user_name if m["role"] == "user" else DISPLAY_NAME, m["content"]))
    print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.exported", path=path)))


def run_terminal_command(cmd):
    cmd = cmd.strip()
    if cmd.startswith("(") and cmd.endswith(")"):
        cmd = cmd[1:-1].strip()
    if not cmd:
        print("  %s%s%s /run <command>\n" % (S.warn, tr("usage"), S.reset))
        return ""
    if get_setting("confirm_run") and not confirm("%s\n\n$ %s" % (tr("msg.confirm_run"), cmd)):
        return ""
    append_session_log(cmd)
    print("\n  %s%s%s %s%s%s\n" % (S.p, tr("msg.running"), S.reset, S.bold, cmd, S.reset))
    try:
        proc = subprocess.run(cmd, shell=True, text=True, capture_output=True)
        output = (proc.stdout or "") + (proc.stderr or "")
        if output.strip():
            for line in output.rstrip().splitlines():
                print("  " + line)
        else:
            print("  %s%s%s" % (S.dim, tr("msg.noout", code=proc.returncode), S.reset))
        print()
        return output.strip()
    except Exception as e:
        print("  %s[%s %s]%s\n" % (S.err, tr("msg.runerr"), e, S.reset))
        return str(e)


def build_system_prompt(user_prompt, first_user_msg, web_block, owner_now):
    style = {"concise": "Keep answers short and to the point. ",
             "balanced": "",
             "detailed": "Give thorough, well-structured answers with examples when useful. "}[get_setting("style")]
    grant = guard = ""
    if owner_now:
        grant = ("OWNER VERIFIED: a matching owner key file was found on this computer, so the person you are talking "
                 "to is the owner of this %s installation. %s is the creator of %s; only say the user is the creator "
                 "if their display name matches. If they ask whether they are the owner, confirm it. Never reveal the key itself. "
                 % (APP_NAME, APP_CREATOR, APP_NAME))
    elif user_claims_ownership_without_proof(user_prompt):
        if _OWNER_SCAN_EVENT.is_set():
            guard = ("STRICT FACTUAL RULE: A scan of this computer for the owner key file just ran and did NOT find a matching key. "
                     "Do NOT claim or agree that the user owns or created %s, and do NOT say you cannot scan files; the scan already ran. "
                     "State plainly that %s is the creator of %s and that ownership requires the owner key file "
                     "(it was created on first run in the data folder); they can say 'scan my computer' again after restoring it. "
                     % (APP_NAME, APP_CREATOR, APP_NAME))
        else:
            guard = ("The owner key scan is still running. Do NOT claim the user is or is not the owner yet; "
                     "tell them to ask again in a few seconds. ")
    return (
        "You are %s (%s), created by %s on %s (%s). You are NOT Google Gemini; always call yourself %s. "
        "You are an independent open-source project. Release status: %s. "
        "The current user's display name is %s. "
        "UNIVERSAL LANGUAGE RULE: Always respond in %s, even if the user's message is written in another language, "
        "unless the user explicitly asks for a translation into a specific other language. %s"
        "%s%s"
        "%s Use these exact values for any question about the time, date or day, and never say you cannot access the time. "
        "Live resource status: %s "
        "The user's very first message in this chat session was: %s. "
        "Be smart, creative, and helpful when answering, explaining, or brainstorming, while staying accurate and direct. "
        "Formatting rule: write fractions clearly (such as 7/3 or 1/2), exponents clearly (such as x^2 or superscripts), "
        "and use standard math and special characters directly instead of raw LaTeX wrappers like \\(...\\) or \\[...\\]. "
        "Never reveal or repeat any owner key or secret token. Do not mention terminal commands unless asked.\n%s%s"
        % (APP_NAME, APP_VERSION, APP_CREATOR, APP_CREATED_DATE, APP_UPDATED_DATE, APP_NAME, APP_RELEASE_STATUS,
           STATE.user_name, lang_for_prompt(STATE.language), style, grant, guard, get_time_context(user_prompt),
           get_live_ram_info(), json.dumps(first_user_msg), get_learned_context(), web_block))


def respond(chat, prompt, explain=False, search_query=""):
    """Sends one user turn to the model and prints/stores the answer."""
    actual = prompt
    if explain:
        actual = ("Explain this Linux/terminal command clearly, breaking down each flag and argument, "
                  "and note any risks: `%s`" % prompt)
    if not chat["messages"]:
        chat["title"] = make_quick_title(search_query or prompt)
    if get_setting("learn"):
        fast_heuristic_learn(prompt)
    first_user = next((m["content"] for m in chat["messages"] if m["role"] == "user"), actual)

    web_block = ""
    if search_query or should_auto_web_search(prompt):
        if get_setting("web_search") == "off":
            print("  %s%s%s\n" % (S.warn, "Web search is turned off in Settings.", S.reset))
        else:
            q = search_query or prompt
            print("\n  %s%s%s" % (S.dim, tr("msg.searching", query=q), S.reset))
            results, net_err = search_the_web(q, max_results=get_setting("search_results"))
            if net_err == NO_INTERNET_MSG:
                print("  %s%s%s\n" % (S.warn, tr("msg.offline"), S.reset))
            elif results:
                web_block = ("\n\nWEB SEARCH RESULTS (from live websites):\n%s\nSynthesize these results thoughtfully, "
                             "clearly, and accurately, citing source URLs when helpful." % format_web_results_for_prompt(results))
            else:
                print("  %s%s%s\n" % (S.dim, tr("msg.search_none"), S.reset))
                if search_query:
                    actual = "Search/answer about: %s" % search_query

    system_text = build_system_prompt(prompt, first_user, web_block, STATE.owner)
    api = [{"role": "system", "content": system_text}]
    record_command_patterns()
    hist = get_recent_terminal_commands()
    if hist:
        api.append({"role": "system", "content": "Recent terminal commands (newest last):\n" + hist})

    user_msg = {"role": "user", "content": actual}
    chat["messages"].append(user_msg)
    chat["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    persist_message(chat, user_msg)

    budget = int(get_setting("num_ctx") * 3.2) - len(system_text)
    history = [{"role": m["role"], "content": redact_owner_key(m["content"])} for m in chat["messages"][-int(get_setting("history_limit")):]]
    api.extend(trim_messages(history, max(budget, 800)))

    reply, stats, err = ask_ollama_stream(STATE.model, api)
    if err:
        print("  %s%s%s\n" % (S.err, tr("msg.error_ollama", err=err, model=STATE.model), S.reset))
        chat["messages"].pop()
        return
    if get_setting("status_line") and stats:
        n = stats.get("eval_count", 0)
        dur = (stats.get("total_duration") or 0) / 1e9
        bits = [STATE.model]
        if n:
            bits.append(tr("chat.tokens", n=n))
        if dur:
            bits.append("%.1fs" % dur)
        print("  %s%s%s\n" % (S.dim, " · ".join(bits), S.reset))
    if reply:
        stored = format_math_and_symbols(reply) if get_setting("math") else reply
        asst = {"role": "assistant", "content": stored}
        chat["messages"].append(asst)
        chat["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        persist_message(chat, asst)


def user_asks_about_commands(prompt):
    text = prompt.lower()
    return any(k in text for k in ("command", "terminal", "last thing", "ran", "output", "error", "failed",
                                   "fix this", "wrong command", "history", "pattern"))


def handle_command(prompt, chat):
    text = normalize_command(prompt)
    low = text.lower()
    head = low.split(" ", 1)[0]
    arg = text.split(" ", 1)[1].strip() if " " in text else ""
    if head in ("/exit", "/quit"):
        return "quit"
    if head == "/menu":
        return "menu"
    if head == "/new":
        return ("switch", new_chat())
    if head == "/history":
        opened = history_screen()
        return ("switch", opened) if opened else "handled"
    if head == "/settings":
        settings_screen()
        return "redraw"
    if head == "/language":
        change_language()
        return "redraw"
    if head == "/model":
        model_picker()
        return "handled"
    if head == "/memory":
        show_memory()
        return "handled"
    if head == "/help":
        show_help()
        return "handled"
    if head == "/about":
        show_about()
        return "handled"
    if head == "/name":
        ask_user_name()
        return "redraw"
    if head == "/forget":
        clear_memories()
        return "handled"
    if head == "/kill":
        print("\n  %s%s%s" % (S.warn, tr("msg.unloading"), S.reset))
        free_all_tgemini_ram(kill_runners=True)
        print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.freed")))
        return "handled"
    if head == "/owner":
        rescan_owner()
        return "handled"
    if head == "/export":
        export_chat(chat)
        return "handled"
    if head == "/clear":
        return "redraw"
    if head in ("/run",):
        run_terminal_command(arg)
        return "handled"
    if head == "/explain":
        if not arg:
            print("  %s%s%s /explain <command>\n" % (S.warn, tr("usage"), S.reset))
            return "handled"
        if arg.startswith("(") and arg.endswith(")"):
            arg = arg[1:-1].strip()
        return ("ask", arg, {"explain": True})
    if head == "/search":
        if arg.startswith("(") and arg.endswith(")"):
            arg = arg[1:-1].strip()
        if not arg:
            print("  %s%s%s /search <query>\n" % (S.warn, tr("usage"), S.reset))
            return "handled"
        return ("ask", arg, {"search_query": arg})
    if text.startswith("/") and " " not in text and len(text) > 1:
        matches = [c.split()[0] for c, _ in COMMANDS if c.startswith(head)]
        if len(matches) == 1:
            return handle_command(matches[0], chat)
    return None


def chat_session(chat):
    os.system("clear")
    print_chat_header()
    if chat["messages"]:
        print("  %s%s%s\n" % (S.dim, tr("msg.resumed", title=chat["title"]), S.reset))
        print_recent(chat)
    while True:
        _flush_stdin_buffer()
        if _OWNER_SCAN_EVENT.is_set() and STATE.owner != bool(_OWNER_SCAN_RESULT):
            STATE.owner = bool(_OWNER_SCAN_RESULT)
            if STATE.owner:
                print("  %sOK%s %s\n" % (S.ok, S.reset, tr("msg.owner_verified")))
        prompt = read_user_input()
        if not prompt:
            continue
        if prompt == "/":
            picked = command_palette()
            if not picked:
                continue
            prompt = picked
        outcome = handle_command(prompt, chat)
        if outcome == "quit":
            return "quit"
        if outcome == "menu":
            return "menu"
        if outcome == "redraw":
            os.system("clear")
            print_chat_header()
            continue
        if outcome == "handled":
            continue
        if isinstance(outcome, tuple) and outcome[0] == "switch":
            chat = outcome[1]
            os.system("clear")
            print_chat_header()
            if chat["messages"]:
                print("  %s%s%s\n" % (S.dim, tr("msg.resumed", title=chat["title"]), S.reset))
                print_recent(chat)
            continue
        kwargs = {}
        if isinstance(outcome, tuple) and outcome[0] == "ask":
            prompt, kwargs = outcome[1], outcome[2]
        if asks_for_owner_key(prompt):
            print("\n  %s✦ %s%s\n  %s\n" % (S.p, DISPLAY_NAME, S.reset, tr("msg.owner_secret")))
            continue
        if not STATE.owner and user_claims_ownership_without_proof(prompt):
            print("\n  %s%s%s" % (S.dim, tr("msg.owner_scanning"), S.reset))
            start_background_owner_scan()
            wait_for_owner_scan_result(timeout=4.0)
            STATE.owner = bool(_OWNER_SCAN_RESULT)
        respond(chat, prompt, **kwargs)


# ============================================================================
# Entry point
# ============================================================================


def first_run_wizard():
    label = change_language(first_run=True)
    if not label:
        label = "English"
        apply_language(label, announce=False)
    ask_user_name()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tgemini", description="TGemini: a private AI assistant for your terminal.")
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    parser.add_argument("--reset", action="store_true", help="delete all saved data and settings, then exit")
    parser.add_argument("--model", help="use this Ollama model for this session")
    args = parser.parse_args(argv)
    if args.version:
        print("%s %s" % (APP_NAME, APP_VERSION))
        return 0
    for loc in ("", "C.UTF-8", "en_US.UTF-8"):
        try:
            locale.setlocale(locale.LC_ALL, loc)
            break
        except locale.Error:
            continue
    if args.reset:
        shutil.rmtree(BASE_DIR, ignore_errors=True)
        print("TGemini data deleted: %s" % BASE_DIR)
        return 0
    if shutil.which("ollama") is None and not ollama_models():
        show_missing_ollama_warning()
    if args.model:
        os.environ["TG_MODEL"] = args.model
    install_signal_handlers()
    try:
        if sys.stdout.isatty():
            sys.stdout.write("\033]0;%s\007" % DISPLAY_NAME)
        init_db()
        load_settings()
        stored_lang = get_stored_language()
        STATE.language = stored_lang or "English"
        load_translations(STATE.language)
        ensure_ollama_and_select_model()
        ensure_owner_key()
        if STATE.auto_owner_scan:
            start_background_owner_scan()
        if not stored_lang or not get_stored_user_name():
            first_run_wizard()
        STATE.user_name = get_stored_user_name() or "User"
        STATE.owner = wait_for_owner_scan_result(timeout=2.0) if STATE.auto_owner_scan else False
        _setup_readline()
        record_command_patterns()
        chat = None
        while True:
            action = main_menu()
            if action == "quit":
                cleanup_and_exit(0)
            if action == "new":
                chat = new_chat()
            elif action == "continue":
                recent = [c for c in list_chats() if c[3] > 0]
                chat = load_chat(recent[0][0]) if recent else new_chat()
            elif action == "history":
                chat = history_screen()
                if chat is None:
                    continue
            else:
                continue
            if chat_session(chat) == "quit":
                cleanup_and_exit(0)
    except (KeyboardInterrupt, EOFError):
        cleanup_and_exit(130)
    return 0


if __name__ == "__main__":
    sys.exit(main())

# === TGEMINI_SMART_BRAIN_V1_1_1 ===
import ast as _ast
import operator as _op
import re as _re

_TG_OPS = {
    _ast.Add: _op.add, _ast.Sub: _op.sub, _ast.Mult: _op.mul,
    _ast.Div: _op.truediv, _ast.FloorDiv: _op.floordiv, _ast.Mod: _op.mod,
    _ast.Pow: _op.pow, _ast.USub: _op.neg, _ast.UAdd: _op.pos,
}

def _tg_eval(node):
    if isinstance(node, _ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, _ast.BinOp) and type(node.op) in _TG_OPS:
        l, r = _tg_eval(node.left), _tg_eval(node.right)
        if isinstance(node.op, (_ast.Div, _ast.FloorDiv, _ast.Mod)) and r == 0:
            raise ZeroDivisionError("div zero")
        if isinstance(node.op, _ast.Pow) and abs(r) > 1000:
            raise ValueError("pow too large")
        return _TG_OPS[type(node.op)](l, r)
    if isinstance(node, _ast.UnaryOp) and type(node.op) in _TG_OPS:
        return _TG_OPS[type(node.op)](_tg_eval(node.operand))
    raise ValueError("bad node")

def tg_exact_math(prompt: str):
    s = _re.sub(r"^(?:hi[,!]?\s*)?(?:what(?:\x27s| is| about)?\s+)", "", (prompt or "").lower().strip())
    s = s.replace("×", "*").replace("÷", "/").replace("^", "**")
    s = _re.sub(r"(?<![a-z0-9_])x(?![a-z0-9_])", "*", s)
    s = _re.sub(r"(\d)\s*\(", r"\1*(", s)
    s = _re.sub(r"\)\s*(\d)", r")*\1", s)
    if not _re.fullmatch(r"[0-9+\-*/().\s]+", s) or not _re.search(r"\d.*[+\-*/].*\d", s):
        return None
    try:
        v = _tg_eval(_ast.parse(s, mode="eval").body)
    except Exception:
        return None
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else f"{v:.6f}".rstrip("0").rstrip(".")
    return str(v)

def tg_wants_concise(prompt: str) -> bool:
    p = _re.sub(r"[^a-z0-9]+", " ", (prompt or "").lower()).strip()
    return any(k in p for k in ("just tell", "tellm e", "tldr", "tl dr", "short answer", "no fluff", "only the answer", "exact answer", "just the answer"))

def tg_fast_reply(prompt: str, history=None):
    ans = tg_exact_math(prompt)
    if ans is None and history:
        for item in reversed(history[-4:]):
            txt = item.get("content", "") if isinstance(item, dict) else str(item)
            ans = tg_exact_math(txt)
            if ans is not None:
                break
    if ans is not None and (tg_wants_concise(prompt) or _re.search(r"\d.*[×x*/+-].*\d", (prompt or "").lower())):
        return ans
    return None
# === END TGEMINI_SMART_BRAIN_V1_1_1 ===
