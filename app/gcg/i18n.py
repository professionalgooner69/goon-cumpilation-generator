"""Deutsch/Englisch. German is the source language of all texts; with
language "en" tr() looks the text up in gcg/i18n_en.py (exact match, or line
by line for longer texts). Unknown texts stay German.

The language is fixed per program run (switching restarts the window), so
module level constants may call tr() directly."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

LANG = "de"
MISSING: set = set()          # texts that had no translation (debug aid)
_EN = None
_DEBUG = bool(os.environ.get("GCG_I18N_DEBUG"))


def _load():
    global _EN
    if _EN is None:
        try:
            from .i18n_en import EN, INFO_EN_LINES
            _EN = dict(EN)
            try:
                from .downloader_ui import INFO_TEXT
                de_lines = INFO_TEXT.split("\n")
                if len(de_lines) == len(INFO_EN_LINES):
                    _EN.update({d: e for d, e in zip(de_lines, INFO_EN_LINES) if d.strip()})
            except Exception:
                pass
        except Exception:
            _EN = {}
    return _EN


def set_lang(lang):
    global LANG
    LANG = "en" if str(lang).lower().startswith("en") else "de"


def read_saved_lang(base_dir) -> str:
    """Language from settings.json (before the window exists)."""
    try:
        data = json.loads((Path(base_dir) / "settings.json").read_text(encoding="utf-8"))
        return "en" if str(data.get("language", "de")).lower().startswith("en") else "de"
    except Exception:
        return "de"


_has_letters = re.compile(r"[A-Za-zÄÖÜäöüß]{3,}")
_en_values = None


def _note_missing(s):
    """Debug aid: remember German texts without translation (not English ones)."""
    global _en_values
    if _en_values is None:
        _en_values = set(_load().values())
    if s not in _en_values and _has_letters.search(s) and not re.search(r"\d", s[:4] or ""):
        MISSING.add(s)


def tr(s):
    if LANG != "en" or not isinstance(s, str) or not s.strip():
        return s
    en = _load()
    if s in en:
        return en[s]
    if "\n" in s:
        parts = s.split("\n")
        out = [en.get(p, p) if p.strip() else p for p in parts]
        if _DEBUG:
            for p in parts:
                if p.strip() and p not in en:
                    _note_missing(p)
        return "\n".join(out)
    if _DEBUG:
        _note_missing(s)
    return s


def trf(template, *args):
    """Translated format string: trf("Etwa {0} Schnitte", n)."""
    return tr(template).format(*args)


def install(ctk):
    """Makes the customtkinter widgets translate their texts automatically."""
    text_kw = ("text", "placeholder_text")

    def wrap(cls, names, kws, method="__init__"):
        orig = getattr(cls, method, None)
        if orig is None:
            return

        def patched(self, *a, **k):
            for kw in kws:
                if isinstance(k.get(kw), str):
                    k[kw] = tr(k[kw])
            return orig(self, *a, **k)
        try:
            setattr(cls, method, patched)
        except Exception:
            pass

    for name in ("CTkLabel", "CTkButton", "CTkSwitch", "CTkCheckBox", "CTkRadioButton",
                 "CTkEntry"):
        cls = getattr(ctk, name, None)
        if cls is not None:
            wrap(cls, name, text_kw)
            wrap(cls, name, text_kw, "configure")
    dlg = getattr(ctk, "CTkInputDialog", None)
    if dlg is not None:
        wrap(dlg, "CTkInputDialog", ("text", "title"))
    # tab names are used as keys everywhere, so translate them on every access
    for name in ("CTk", "CTkToplevel"):
        cls = getattr(ctk, name, None)
        if cls is not None:
            orig_title = getattr(cls, "title", None)
            if orig_title is None:
                continue

            def mkt(orig):
                def patched(self, string=None, *a, **k):
                    return orig(self, tr(string) if isinstance(string, str) else string, *a, **k)
                return patched
            try:
                cls.title = mkt(orig_title)
            except Exception:
                pass
    tv = getattr(ctk, "CTkTabview", None)
    if tv is not None:
        for m in ("add", "tab", "set", "delete"):
            orig = getattr(tv, m, None)
            if orig is None:
                continue

            def mk(orig):
                def patched(self, name=None, *a, **k):
                    return orig(self, tr(name) if isinstance(name, str) else name, *a, **k)
                return patched
            try:
                setattr(tv, m, mk(orig))
            except Exception:
                pass
    # texts that arrive through StringVars (status line, notes ...)
    sv = getattr(ctk, "StringVar", None)
    if sv is not None:
        orig_set = getattr(sv, "set", None)
        orig_init = sv.__init__

        def vinit(self, master=None, value=None, *a, **k):
            return orig_init(self, master, tr(value) if isinstance(value, str) else value, *a, **k)
        try:
            sv.__init__ = vinit
        except Exception:
            pass

        def vset(self, value):
            return orig_set(self, tr(value))
        try:
            sv.set = vset
        except Exception:
            pass


def install_dialogs(messagebox, filedialog):
    """Dialog boxes and file dialogs: translate title, message and file type names."""
    for name in ("showinfo", "showerror", "showwarning", "askyesno", "askokcancel"):
        orig = getattr(messagebox, name, None)
        if orig is None:
            continue

        def mk(orig):
            def patched(title=None, message=None, *a, **k):
                return orig(tr(title), tr(message), *a, **k)
            return patched
        try:
            setattr(messagebox, name, mk(orig))
        except Exception:
            pass
    for name in ("askopenfilename", "asksaveasfilename", "askdirectory"):
        orig = getattr(filedialog, name, None)
        if orig is None:
            continue

        def mk2(orig):
            def patched(*a, **k):
                if isinstance(k.get("title"), str):
                    k["title"] = tr(k["title"])
                if k.get("filetypes"):
                    k["filetypes"] = [(tr(n), p) for n, p in k["filetypes"]]
                return orig(*a, **k)
            return patched
        try:
            setattr(filedialog, name, mk2(orig))
        except Exception:
            pass
