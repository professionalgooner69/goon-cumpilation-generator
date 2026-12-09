# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Rezept fuer GCG.exe. Wird von build_exe.bat aufgerufen.
#  - onedir (Ordner statt Einzeldatei)   - kein UPX
#  - Versionsinfo + icon.ico in der exe  - kein Konsolenfenster (GUI)
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

PROJECT = Path(SPECPATH).resolve()             # Hauptordner = naechster Elternordner mit "app"
while not (PROJECT / "app").is_dir() and PROJECT.parent != PROJECT:
    PROJECT = PROJECT.parent
APP = PROJECT / "app"

datas = [(str(APP / "logo.png"), "."), (str(APP / "icon.ico"), ".")]
binaries = []
hiddenimports = ["downloader", "requests"] + collect_submodules("gcg")

# Pakete mit Daten/DLLs, die PyInstaller sonst nicht von allein findet.
# imageio_ffmpeg bringt dabei die ffmpeg.exe mit -> FFmpeg ist in der exe-Version dabei.
for pkg in ("customtkinter", "librosa", "imageio_ffmpeg", "soundfile", "soxr", "lazy_loader", "darkdetect"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [str(APP / "gui.py")],
    pathex=[str(APP)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["matplotlib", "IPython", "pytest", "PyQt5", "PyQt6", "PySide2", "PySide6", "torch", "tensorflow",
              # not needed by GCG, saves ~9 MB zipped: scikit-learn (only used by unused librosa parts), AVIF image plugin
              "sklearn", "PIL._avif"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,           # onedir
    name="GCG",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                       # KEIN UPX (loest oft Antivirus-Alarme aus)
    console=False,                   # GUI ohne Konsolenfenster
    icon=str(APP / "icon.ico"),
    version=str(Path(SPECPATH) / "version_info.txt"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="GCG",
)
