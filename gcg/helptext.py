"""German help texts for the help window (plain strings, no UI code)."""

HELP = {
"Erste Schritte": """\
So entsteht ein Video:

1. Lied: Wähle im Tab "Lied" ein Lied aus dem Ordner "audio files". Das Programm erkennt BPM, Beats und Drops. Je länger das Lied (am besten 3 Minuten oder mehr), desto besser kommen Phasen und Pausen zur Geltung.
2. Medien: Bilder und Videos kommen in den Ordner "content". Der Knopf im Tab "Medien" öffnet ihn oder startet den Downloader.
3. Tempo und Länge: Wie lange jedes Bild gezeigt wird, oder Schnitt auf den Beat.
4. Effekte: Wähle ein Effekt-Preset oder schalte Effekte einzeln an. Neben jedem Effekt läuft eine kleine Vorschau.
5. Progression: Wörter, Metronom und Effekte werden Phase für Phase intensiver.
6. Render: Erst die Vorschau (15 Sekunden), dann das ganze Video.

Tipp: Der Knopf "Assistent starten" führt dich durch alles der Reihe nach.
""",

"Effekt-Presets": """\
Ein Effekt-Preset ist eine fertige Auswahl von Effekten.

Mitgeliefert:
- auto: alle Haupteffekte, ausgewogen.
- love: weich und rosa, Überblendungen, Zoom-/Wisch-Blur, Kachelwand, Herzen, Funken, Plasma.
- chaos: alles an. Sehr intensiv (Strobe-Warnung!).
- clean: ruhig, nur Zoom, Überblendung, Text.
- glitchcore: hart und digital, Glitch, RGB-Versatz, Scanlines.

Eigenes Preset: Effekte wie gewünscht anschalten und auf "Als Preset speichern" klicken. Es liegt dann als kleine .json-Datei im Ordner "effect presets" und kann dort auch kopiert oder weitergegeben werden.

Wählst du ein Preset und änderst danach einen Schalter, steht das Dropdown wieder auf "Eigene Auswahl".

Eigene Overlays: Lege GIFs oder Videos in den Ordner "overlays" und schalte "Overlay: eigene GIF-/Video-Dateien" an. Sie werden wie die eingebauten Overlays (Funken, Herzen, Plasma ...) im Screen-Blend darübergelegt. Schwarz wird durchsichtig, deshalb eignen sich Clips auf schwarzem Hintergrund am besten.
""",

"Text-Presets und Phasen": """\
Die Progression teilt das Video in 8 Phasen (in Prozent der Länge):

Phase 1: 0-10 %   Phase 2: 10-30 %   Phase 3: 30-50 %   Phase 4: 50-60 %
Phase 5: 60-80 %  Phase 6: 80-90 %   Phase 7: 90-95 %   Phase 8: 95-100 %

Zwischen den Phasen gibt es kurze Pausen (Standard 4 Sekunden, einstellbar). Die Pause liegt mittig auf der Grenze und rastet auf den nächsten Beat oder Drop ein (innerhalb von 1,5 Sekunden). In der Pause steht das Metronom still, die Effekte werden ruhiger und es erscheinen die Pausen-Wörter.

Phasen sind mindestens 8 Sekunden lang (einstellbar). Bei kurzen Videos schrumpfen Pausen und Mindestlänge automatisch mit, damit alle 8 Phasen vorkommen, auch die letzte. Bei einer Minute sind die letzten Phasen dann nur wenige Sekunden lang. Unter 2,5 Minuten sind die Pausen kürzer als eingestellt; für die volle Steigerung mit langen Pausen ist ein Lied ab 3 Minuten besser.

Modi:
- Aus: nur die Texte aus dem Effekte-Tab.
- Wörter + Metronom: pro Phase andere Wörter, das Metronom wird schneller (0,4x bis 1,4x).
- Wörter + Metronom + Effekte: zusätzlich werden Wackeln, Glitch und Parallax pro Phase stärker.

Text-Presets liegen als .txt im Ordner "text presets". Aufbau:

[phase 1]
wort eins, wort zwei, wort drei
[phase 2]
...
[pause]
breathe, wait

Pro Phase bis zu 20 Wörter, 5 werden zufällig gewählt. Zeilen mit # sind Kommentare. Mitgeliefert sind "normal_preset" und "professional_gooner_preset". Kopiere eine Datei und ändere sie, schon hast du ein eigenes Preset. Es taucht im Dropdown auf, sobald du den Tab neu öffnest oder das Programm neu startest.

Alternativ wählst du "Eigene Woerter (selbst eintippen)" und tippst die Wörter pro Phase direkt in die Felder.
""",

"Takt und Beats": """\
Alles Rhythmische braucht ein Lied, das analysiert wurde (steht im Tab "Lied").

- Metronom im Takt: Das Metronom-GIF schwingt passend zum BPM. Du wählst, wie viele Beats ein voller Durchlauf dauert. In Pausen steht es still.
- Text im Takt: Der Text wechselt alle 1, 2, 4 oder 8 Beats statt bei jedem Schnitt, mit kurzem Ein- und Ausblenden.
- Beat-Effekte (Gruppe "Takt"): Beat-Punch (kurzer Zoom), Lichtpuls und RGB-Versatz auf jedem Beat. Beats direkt nach einem Drop schlagen stärker zu. Die Stärke regelst du mit dem Schieber.
- Schnitt auf Beat: Im Tempo-Tab "Beat-Sync (Schnitte im Takt des Liedes)" wählen, dann sitzen auch die Bildwechsel auf Beat und Drops (Drops lösen einen Blitz aus).

Ohne erkanntes Lied laufen Metronom und Text wie bisher und die Beat-Effekte tun nichts.
""",

"Live-Vorschau und Projekte": """\
Live-Vorschau (Tab "Live"):
Rechnet 3, 5 oder 8 Sekunden klein vor und spielt sie direkt im Fenster in Schleife ab, ohne Ton. Mit dem Schieber springst du an eine Stelle des Liedes, zum Beispiel zu einem Drop oder in eine andere Phase. Beats, Text, Phasen und Effekte passen zu dieser Stelle. Die Zufallsschnitte im fertigen Video sind andere.

Projekte (Knöpfe "Speichern" und "Laden" oben rechts und im Tab "Render"):
"Speichern" legt Lied, Länge und alle Einstellungen in eine .gcgproj-Datei im Ordner "savefiles". "Laden" stellt alles wieder her. Die Bilder und das Lied selbst stehen nicht in der Datei: Sie müssen im Ordner "content" und "audio files" liegen. Fehlt das Lied, sagt dir das Programm Bescheid.

Fortschritt:
Beim Rendern zeigt die Statuszeile Prozent, vergangene Zeit und die geschätzte Restzeit, der Fenstertitel zeigt die Prozent. Ist das Video fertig, ertönt ein Signal und das Fenster springt nach vorn (abschaltbar im Tab "Render").
""",

"Ordner": """\
Alle Ordner liegen neben der Datei start.bat:

- audio files: deine Lieder (mp3, wav, m4a, ogg, flac).
- content: Bilder und Videos, aus denen das Video gebaut wird.
- generated goon cumpilations: fertige Videos.
- text presets: Wort-Presets für die Progression (.txt).
- effect presets: Effekt-Presets (.json).
- overlays: eigene Overlay-GIFs oder -Videos.
- savefiles: gespeicherte Projekte (.gcgproj).
- cache: Vorschau-GIFs und Lied-Analysen. Darf jederzeit gelöscht werden, wird neu erzeugt.

Dateien: settings.json und gui_state.json speichern deine letzten Einstellungen. metronome.gif ist das Metronom, logo.png und icon.ico das Logo.
""",

"Schneller rendern": """\
Das Rendern nutzt standardmäßig mehrere CPU-Kerne: Das Video wird in Stücke geteilt, die Stücke werden gleichzeitig berechnet und danach zusammengesetzt. Das hilft vor allem bei Overlays.

Im Tab "Render" kannst du die Zahl der Kerne wählen. "Automatisch" nimmt alle Kerne bis auf einen (maximal 8). Kurze Videos unter 25 Sekunden und die Vorschau laufen immer auf einem Kern, weil das Starten der Hilfsprozesse sonst länger dauert als es spart.

Wird der Arbeitsspeicher knapp, stell weniger Kerne ein. Startet die Parallel-Berechnung nicht, rechnet das Programm automatisch auf einem Kern weiter.
""",
}
