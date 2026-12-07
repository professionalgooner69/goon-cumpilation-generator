# Goon Cumpilation Generator (GCG)

Baut aus deinen Bildern und Videos ein Compilation-Video im Takt eines Liedes.
Mit Oberfläche (CustomTkinter), Beat- und Drop-Erkennung, 8-Phasen-Steigerung,
Effekt-Presets und eigenen Overlays. **Nur für Erwachsene (18+).**

Ziel-System ist **Windows**. Auf anderen Systemen läuft der Renderer, die
Start-Datei ist aber eine `.bat`.

## Schnellstart

1. Python 3.12 oder 3.13 installieren (`start.bat` bietet das per winget an). Neuere Versionen haben für einige Bibliotheken noch keine fertigen Pakete.
2. `start.bat` doppelklicken. Beim ersten Start wird eine private Umgebung
   (`.venv`) angelegt und alles Nötige installiert. Das braucht Internet und
   ein paar Minuten.
3. Die Oberfläche öffnet sich. Mit **Assistent starten** wirst du Schritt für
   Schritt durch alles geführt, mit **Hilfe** gibt es Erklärungen zu Presets,
   Phasen, Takt und Ordnern.

Wer lieber im Terminal arbeitet: `start_terminal.bat`.

## Ordner (liegen neben `start.bat`)

| Ordner | Inhalt |
| --- | --- |
| `audio files` | deine Lieder (mp3, wav, m4a, ogg, flac) |
| `content` | Bilder und Videos als Rohmaterial |
| `generated goon cumpilations` | fertige Videos |
| `text presets` | Wort-Presets für die Progression (`.txt`) |
| `effect presets` | Effekt-Presets (`.json`) |
| `overlays` | eigene Overlay-GIFs oder -Videos (schwarz = durchsichtig) |
| `savefiles` | gespeicherte Projekte (`.gcgproj`) |
| `cache` | Vorschau-GIFs und Lied-Analysen, darf gelöscht werden |

Diese Ordner enthalten bewusst keine Medien im Repository. Sie werden beim
ersten Start angelegt bzw. von dir befüllt.

## Was das Programm kann

- **Lied-Analyse:** BPM, Beats und Drops (librosa), Ergebnis wird zwischengespeichert.
- **Tempo:** feste Stufen von "sehr langsam" bis "sehr schnell", eigene Werte
  oder **Beat-Sync** (Schnitte im Takt, Drops lösen einen Blitz aus).
- **Videos im Material:** kurze Ausschnitte (Standard 2 bis 4 Sekunden).
- **Effekte mit Vorschau-GIF:** Übergänge (Zoom, Geister-Überblendung, Zoom-Blur,
  Wisch-Blur, Blitz, Kachelwand), Bewegung (Parallax, Wackeln, Glitch, Strobe,
  Puls, S/W mit Farbfenster), Look (Vignette, Chromatic, Scanlines, Glow),
  **Overlays** (Funken, Neon-Herzen, tropfende Herzen, Farbspritzer,
  Plasma, Formen oder eigene Dateien).
- **Effekt-Presets:** `auto`, `love`, `chaos`, `clean`, `glitchcore` und eigene.
- **Im Takt:** Metronom folgt dem BPM, Text wechselt alle n Beats, Beat-Effekte
  (Punch, Lichtpuls, RGB-Versatz).
- **Progression:** 8 Phasen mit Pausen, pro Phase andere Wörter, schnelleres
  Metronom und stärkere Effekte.
- **Live-Vorschau:** ein paar Sekunden direkt im Fenster abspielen, an beliebiger Stelle des Liedes.
- **Projekte:** Lied und alle Einstellungen als eine Datei speichern und laden.
- **Fortschritt:** Prozent, Restzeit und Signal, wenn das Video fertig ist.
- **Schnelles Rendern:** mehrere CPU-Kerne, H.264 über FFmpeg (NVIDIA-Beschleunigung
  wird automatisch genutzt, wenn vorhanden).

## FFmpeg

Das Programm nutzt FFmpeg zum Schreiben des Videos und zum Einbetten des Tons.
Es bringt über `imageio-ffmpeg` eine eigene Kopie mit, du musst also normalerweise
nichts tun. Beim Start wird geprüft, ob FFmpeg funktioniert (Meldung im Render-Log
und unter **Hilfe > System**). Fehlt es, hilft ein erneutes `start.bat`, oder du
installierst FFmpeg von <https://ffmpeg.org> und legst es in den `PATH`.
Ohne FFmpeg entsteht nur ein größeres Video ohne Ton im ersten Durchgang.

## Tipps

- Das Lied sollte **mindestens 2,5 bis 3 Minuten** lang sein, sonst werden die
  Phasen und Pausen der Progression kürzer, alle 8 Phasen bleiben aber erhalten.
- Erst die **Vorschau** (15 Sekunden) rendern, dann das ganze Video.
- Bei vielen Overlays hilft es, die **CPU-Kerne** im Tab "Render" zu erhöhen.
- Strobe und sehr schnelle Schnitte können bei Lichtempfindlichkeit
  (Epilepsie) Anfälle auslösen.

## Entwicklung

```
gui.py            Oberfläche (dünne Schale)
main.py           Terminal-Version
gcg/              Logik: settings, planner, renderer, effects, overlays,
                  progression, rhythm, analysis, audio, encoder, previews ...
```

Die Logik in `gcg/` kennt weder Konsole noch Oberfläche. Der Renderer bekommt
`Settings`, Medienliste und optional Lied plus Beat-Analyse.

## Rechtliches

Nutze nur Material, an dem du die Rechte hast bzw. dessen Nutzung erlaubt ist.
Der Downloader lädt Inhalte von Drittseiten; du bist selbst für die Einhaltung
von Urheberrecht und Nutzungsbedingungen verantwortlich. Lizenz: siehe `LICENSE`.
