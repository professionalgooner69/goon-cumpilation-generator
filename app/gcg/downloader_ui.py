"""Downloader-Tab für die GCG-Oberfläche.

Link oder Name eintippen, die Quelle wird erkannt (Reddit, Redgifs, coomer,
direkter Bild-/Video-Link). Der Download läuft im Hintergrund, die Ausgaben von
downloader.py erscheinen im Protokoll, neue Dateien als Vorschau-Kacheln.
Die Dateien landen im Medienordner (content).
"""
import io
import os
import queue
import re
import sys
import threading
from contextlib import redirect_stdout
from pathlib import Path
from urllib.parse import urlparse

import customtkinter as ctk
from PIL import Image

from .i18n import tr, trf

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif")
VIDEO_EXT = (".mp4", ".webm", ".mov", ".mkv")
INFO_TEXT = """WOHER KANN ICH DOWNLOADEN?

1) Reddit-Beitrag (ein Bild/Video/eine Galerie)
   Beispiel: https://www.reddit.com/r/NAME/comments/abc123/titel/
   Tipp: Auf Reddit beim Beitrag "Teilen" > "Link kopieren".

2) Subreddit (die beliebtesten Beiträge des Monats)
   Eingabe: r/NAME   oder nur   NAME
   Anzahl = wie viele Beiträge (max. 100).

3) Reddit-User (dessen beliebteste Beiträge)
   Eingabe: u/NAME   oder   https://www.reddit.com/user/NAME
   Anzahl und Zeitraum (Heute ... Gesamte Zeit) gelten hier.

4) Redgifs (einzelnes Video)
   Beispiel: https://www.redgifs.com/watch/beispielname

5) coomer.st - ein einzelner Beitrag
   Beispiel: https://coomer.st/onlyfans/user/NAME/post/12345

6) coomer.st - alle Medien eines Creators
   Beispiel: https://coomer.st/onlyfans/user/NAME
   Anzahl = wie viele Dateien. Dienste: OnlyFans, Fansly, Patreon, Fanbox ...

7) X / Twitter (ein Beitrag mit Bildern, Videos oder GIFs)
   Beispiel: https://x.com/NAME/status/1234567890
   Tipp: Beim Beitrag "Teilen" > "Link kopieren". Funktioniert auch mit twitter.com.

8) Link direkt auf eine Bild- oder Videodatei (von jeder Webseite)
   Beispiel: https://i.redd.it/bild.jpg   oder   ...video.mp4
   So kommst du dran: Rechtsklick aufs Bild > "Bildadresse kopieren". Der Link endet auf .jpg, .png, .gif, .mp4 ...

WICHTIG
- Videos länger als 30 Sekunden werden übersprungen.
- Schon vorhandene Dateien werden nicht doppelt geladen.
- Alles landet im Ordner content (siehe Tab Medien).
- Lade nur Inhalte, an denen du die Rechte hast bzw. die du nutzen darfst.
"""

TIMEFRAMES = {tr("Heute"): "day", tr("Diese Woche"): "week", tr("Diesen Monat"): "month",
              tr("Dieses Jahr"): "year", tr("Gesamte Zeit"): "all"}
COOMER_SERVICES = ("onlyfans", "fansly", "patreon", "fanbox", "fantia", "candfans",
                   "boosty", "gumroad", "subscribestar", "dlsite")
THUMB = (110, 110)


def detect_source(text):
    """Erkennt die Quelle aus dem Eingabetext.

    Rückgabe: (art, daten) oder (None, Meldung). Arten:
    coomer_post, coomer_user, reddit_post, reddit_sub, reddit_user, redgifs, direct.
    """
    t = (text or "").strip()
    if not t:
        return None, "Bitte zuerst einen Link oder Namen eintippen."
    low = t.lower()

    if re.match(r"^(/?r/)[\w]+/?$", low):
        return "reddit_sub", t.rstrip("/").split("/")[-1]
    if re.match(r"^(/?u/|/?user/)[\w-]+/?$", low):
        return "reddit_user", t.rstrip("/").split("/")[-1]

    if "://" not in t and "." not in t and "/" not in t:
        return "reddit_sub", t          # nacktes Wort = Subreddit

    if "://" not in t:
        t = "https://" + t
    u = urlparse(t)
    host = (u.netloc or "").lower()
    parts = [p for p in u.path.split("/") if p]

    if "coomer" in host:
        if "user" in parts:
            i = parts.index("user")
            if i >= 1 and i + 1 < len(parts):
                service, creator = parts[i - 1], parts[i + 1]
                if "post" in parts and parts.index("post") + 1 < len(parts):
                    return "coomer_post", (service, creator, parts[parts.index("post") + 1])
                return "coomer_user", (service, creator)
        return None, "Der coomer-Link muss so aussehen: coomer.st/<dienst>/user/<name> (oder /post/<id>)."

    if "redgifs.com" in host:
        return "redgifs", t

    if host.split(":")[0] in ("x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com",
                              "mobile.x.com", "fxtwitter.com", "vxtwitter.com", "fixupx.com"):
        if re.search(r"/status(?:es)?/\d+", u.path):
            return "twitter", t
        return None, "Der X/Twitter-Link muss ein einzelner Beitrag sein: x.com/NAME/status/ZAHL."

    if "reddit.com" in host or host in ("redd.it", "www.redd.it"):
        if "comments" in parts:
            return "reddit_post", t
        if host.endswith("redd.it") and parts and not parts[0].lower().startswith("i."):
            return "reddit_post", parts[0]
        if parts and parts[0].lower() in ("r", "subreddit") and len(parts) >= 2:
            return "reddit_sub", parts[1]
        if parts and parts[0].lower() in ("u", "user") and len(parts) >= 2:
            return "reddit_user", parts[1]
        if host.startswith("i.redd.it") or host.startswith("v.redd.it"):
            return "direct", t
        return None, "Diesen Reddit-Link verstehe ich nicht (Beitrag, r/Name oder u/Name erwartet)."

    if u.path.lower().endswith(IMAGE_EXT + VIDEO_EXT):
        return "direct", t

    return None, "Quelle nicht erkannt. Unterstützt: Reddit, Redgifs, X/Twitter, coomer und direkte Bild-/Video-Links."


class _LineWriter(io.TextIOBase):
    """Leitet print()-Ausgaben des Downloaders zeilenweise in eine Queue."""

    def __init__(self, q):
        self.q = q
        self.buf = ""

    def write(self, s):
        self.buf += s
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            if line.strip():
                self.q.put(("log", line.rstrip()))
        return len(s)

    def flush(self):
        if self.buf.strip():
            self.q.put(("log", self.buf.rstrip()))
        self.buf = ""


def _list_media(folder):
    out = {}
    try:
        for p in Path(folder).iterdir():
            if p.is_file() and p.suffix.lower() in IMAGE_EXT + VIDEO_EXT:
                out[p.name] = p.stat().st_mtime
    except OSError:
        pass
    return out


def make_thumbnail(path):
    """PIL-Bild (Vorschau) für Bild oder erstes Videobild, oder None."""
    p = Path(path)
    try:
        if p.suffix.lower() in IMAGE_EXT:
            im = Image.open(p)
            im.seek(0)
            im = im.convert("RGB")
        else:
            import cv2
            cap = cv2.VideoCapture(str(p))
            ok, frame = cap.read()
            cap.release()
            if not ok:
                return None
            im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        im.thumbnail(THUMB)
        return im
    except Exception:
        return None


class DownloaderTab:
    """Baut den Tab in `parent`. `get_folder()` liefert den Zielordner (Path),
    `on_done()` wird nach jedem Download im UI-Thread aufgerufen."""

    def __init__(self, parent, get_folder, on_done=None, open_folder=None):
        self.parent = parent
        self.get_folder = get_folder
        self.on_done = on_done
        self.open_folder = open_folder
        self.q = queue.Queue()
        self.running = False
        self.thumbs = []          # CTkImage-Referenzen
        self.shown = set()
        self._build()
        self.parent.after(150, self._poll)

    # ------------------------------------------------------------ UI
    def _build(self):
        p = self.parent
        ctk.CTkLabel(p, text="Download", font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).pack(fill="x", pady=(8, 2))
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.pack(fill="x")
        self.link_var = ctk.StringVar()
        self.entry = ctk.CTkEntry(row, textvariable=self.link_var,
                                  placeholder_text="Link einfügen (Reddit, Redgifs, X/Twitter, coomer, Bild/Video) oder r/Name, u/Name")
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda e: self.start())
        ctk.CTkButton(row, text="Einfügen", width=80, fg_color="gray35", hover_color="gray25",
                      command=self._paste).pack(side="left", padx=(8, 0))
        self.btn = ctk.CTkButton(row, text="Herunterladen", width=130, command=self.start)
        self.btn.pack(side="left", padx=(8, 0))
        info = ctk.CTkButton(row, text="i", width=30, fg_color="gray35", hover_color="gray25",
                             font=ctk.CTkFont(size=14, weight="bold"), command=self.show_info)
        info.pack(side="left", padx=(8, 0))

        ctk.CTkLabel(p, text="Unterstützt: Reddit, Redgifs, X/Twitter, coomer.st oder ein Link direkt auf eine Bild-/Videodatei (endet auf .jpg, .png, .mp4 ...). Mit dem Knopf  i  siehst du Beispiele.", text_color="gray", anchor="w",
                     wraplength=700, justify="left").pack(fill="x", pady=(4, 0))

        opt = ctk.CTkFrame(p, fg_color="transparent")
        opt.pack(fill="x", pady=6)
        self.videos_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(opt, text="Videos einschließen (max. 30 s)", variable=self.videos_var
                        ).pack(side="left")
        ctk.CTkLabel(opt, text="Anzahl:").pack(side="left", padx=(16, 4))
        self.count_var = ctk.StringVar(value="20")
        ctk.CTkEntry(opt, textvariable=self.count_var, width=50).pack(side="left")
        ctk.CTkLabel(opt, text="Zeitraum:").pack(side="left", padx=(16, 4))
        self.time_var = ctk.StringVar(value="Diesen Monat")
        ctk.CTkOptionMenu(opt, values=list(TIMEFRAMES), variable=self.time_var, width=140
                          ).pack(side="left")
        ctk.CTkLabel(p, text="Anzahl und Zeitraum gelten nur für Subreddits, Reddit-User und coomer-Creator "
                     "(Zeitraum nur Reddit-User).", text_color="gray", anchor="w", wraplength=700,
                     justify="left").pack(fill="x")

        self.status_var = ctk.StringVar(value="Bereit.")
        ctk.CTkLabel(p, textvariable=self.status_var, anchor="w").pack(fill="x", pady=(8, 2))
        self.bar = ctk.CTkProgressBar(p, mode="indeterminate")
        self.bar.pack(fill="x")
        self.bar.set(0)

        self._lbl(p, "Vorschau (neue Dateien)")
        self.gallery = ctk.CTkScrollableFrame(p, height=150, orientation="horizontal")
        self.gallery.pack(fill="x")
        self.empty_lbl = ctk.CTkLabel(self.gallery, text="Noch nichts heruntergeladen.", text_color="gray")
        self.empty_lbl.pack(padx=8, pady=40)

        self._lbl(p, "Protokoll")
        self.log = ctk.CTkTextbox(p, height=110)
        self.log.pack(fill="both", expand=True)
        self.log.configure(state="disabled")

        bot = ctk.CTkFrame(p, fg_color="transparent")
        bot.pack(fill="x", pady=(6, 0))
        if self.open_folder:
            ctk.CTkButton(bot, text="Ordner öffnen", width=120, command=self.open_folder).pack(side="left")
        ctk.CTkLabel(bot, text="Zielordner: content (siehe Tab Medien)", text_color="gray"
                     ).pack(side="left", padx=10)

    @staticmethod
    def _lbl(parent, text):
        ctk.CTkLabel(parent, text=text, font=ctk.CTkFont(size=13, weight="bold"), anchor="w"
                     ).pack(fill="x", pady=(8, 2))

    def show_info(self):
        win = ctk.CTkToplevel(self.parent)
        win.title("Download: woher und wie?")
        win.geometry("620x560")
        try:
            win.after(100, win.lift)
        except Exception:
            pass
        box = ctk.CTkTextbox(win, wrap="word")
        box.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        box.insert("1.0", tr(INFO_TEXT))
        box.configure(state="disabled")
        ctk.CTkButton(win, text="Schließen", command=win.destroy).pack(pady=(0, 10))

    def _paste(self):
        try:
            txt = self.parent.clipboard_get()
        except Exception:
            return
        self.link_var.set(txt.strip())

    def _log(self, line):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ------------------------------------------------------------ Start
    def start(self):
        if self.running:
            return
        kind, data = detect_source(self.link_var.get())
        if kind is None:
            self.status_var.set(data)
            return
        try:
            count = max(1, min(500, int(self.count_var.get().strip() or "20")))
        except ValueError:
            self.status_var.set("Anzahl muss eine Zahl sein.")
            return
        folder = Path(self.get_folder())
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.status_var.set(trf('Zielordner nicht nutzbar: {0}', e))
            return
        timeframe = TIMEFRAMES.get(self.time_var.get(), "month")
        videos = bool(self.videos_var.get())
        before = _list_media(folder)
        self.running = True
        self.btn.configure(state="disabled", text="Lädt ...")
        self.bar.configure(mode="indeterminate")
        self.bar.start()
        self.status_var.set("Download läuft ...")
        self._log(f"--- {kind}: {self.link_var.get().strip()}")
        threading.Thread(target=self._work, args=(kind, data, count, timeframe, videos, folder, before),
                         daemon=True).start()

    def _work(self, kind, data, count, timeframe, videos, folder, before):
        err = None
        w = _LineWriter(self.q)
        try:
            import downloader as dl
            with redirect_stdout(w):
                f = str(folder)
                if kind == "coomer_post":
                    dl.download_single_coomer_post(data[0], data[1], data[2], f, videos)
                elif kind == "coomer_user":
                    dl.download_from_coomer(data[0], data[1], count, f, videos)
                elif kind == "reddit_post":
                    dl.download_single_reddit_post(data, f, videos)
                elif kind == "reddit_sub":
                    dl.download_from_reddit(data, count, f, videos)
                elif kind == "reddit_user":
                    dl.download_reddit_user_top(data, count, timeframe, f, videos)
                elif kind == "redgifs":
                    url, dur = dl.resolve_redgifs_url(data)
                    gid = data.rstrip("/").split("/")[-1].split("?")[0].lower()
                    if url and dl.MAX_VIDEO_SECONDS and dur and dur > dl.MAX_VIDEO_SECONDS:
                        print(trf('  [>>] Video zu lang ({0:.0f}s) -- übersprungen.', dur))
                    elif url:
                        dl.reddit_download_file(url, os.path.join(f, trf('redgifs_{0}.mp4', gid)))
                elif kind == "twitter":
                    dl.download_single_twitter_post(data, f, videos)
                elif kind == "direct":
                    name = os.path.basename(urlparse(data).path) or "download"
                    dl.reddit_download_file(data, os.path.join(f, name))
            w.flush()
        except Exception as e:
            err = str(e)
        new = [n for n, m in _list_media(folder).items() if before.get(n) != m]
        self.q.put(("done", (new, err, str(folder))))

    # ------------------------------------------------------------ Queue
    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self._log(val)
                elif kind == "done":
                    self._finish(*val)
        except queue.Empty:
            pass
        try:
            self.parent.after(150, self._poll)
        except Exception:
            pass

    def _finish(self, new, err, folder):
        self.running = False
        self.bar.stop()
        self.bar.configure(mode="determinate")
        self.bar.set(1 if not err else 0)
        self.btn.configure(state="normal", text="Herunterladen")
        if err:
            self.status_var.set(trf('Fehler: {0}', err))
            self._log(trf('[X] Fehler: {0}', err))
        elif new:
            self.status_var.set(trf('Fertig: {0} neue Datei(en) im Ordner content.', len(new)))
        else:
            self.status_var.set("Fertig, aber keine neuen Dateien (schon vorhanden, zu lang oder nichts gefunden).")
        self._add_thumbs(sorted(new), folder)
        if self.on_done:
            try:
                self.on_done()
            except Exception:
                pass

    def _add_thumbs(self, names, folder):
        if names and self.empty_lbl is not None:
            self.empty_lbl.destroy()
            self.empty_lbl = None
        for n in names:
            if n in self.shown:
                continue
            self.shown.add(n)
            path = Path(folder) / n
            im = make_thumbnail(path)
            cell = ctk.CTkFrame(self.gallery, width=THUMB[0] + 10)
            cell.pack(side="left", padx=4)
            if im is not None:
                img = ctk.CTkImage(im, size=im.size)
                self.thumbs.append(img)
                lbl = ctk.CTkLabel(cell, text="", image=img)
            else:
                lbl = ctk.CTkLabel(cell, text="(keine Vorschau)", width=THUMB[0], height=THUMB[1],
                                   text_color="gray")
            lbl.pack(padx=2, pady=2)
            tag = "VIDEO" if path.suffix.lower() in VIDEO_EXT else "BILD"
            ctk.CTkLabel(cell, text=f"{tag}  {n[:16]}", font=ctk.CTkFont(size=10)).pack()
            lbl.bind("<Button-1>", lambda e, pth=path: self._open(pth))

    @staticmethod
    def _open(path):
        try:
            if sys.platform.startswith("win"):
                os.startfile(str(path))  # noqa
            elif sys.platform == "darwin":
                import subprocess
                subprocess.Popen(["open", str(path)])
            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(path)])
        except Exception:
            pass
