"""German help texts for the help window (plain strings, no UI code)."""

HELP = {
"Erste Schritte": """\
So entsteht ein Video:

1. Lied: Wähle im Tab "Lied" ein Lied aus dem Ordner "audio files". Das Programm erkennt BPM, Beats und Drops. Je länger das Lied (am besten 3 Minuten oder mehr), desto besser kommen Phasen und Pausen zur Geltung.
2. Medien: Bilder und Videos kommen in den Ordner "content". Der Knopf im Tab "Medien" öffnet ihn. Neue Bilder und Videos lädst du im Tab "Download".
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

Phasen sind mindestens 8 Sekunden lang (einstellbar). Bei kurzen Videos schrumpfen Pausen und Mindestlänge automatisch, und kurze Phasen bekommen auf Kosten langer Phasen etwas mehr Zeit, damit immer alle 8 Phasen vorkommen, auch die letzte. Die letzte Phase bekommt immer mindestens 15 % der Länge (höchstens 40 Sekunden) und zeigt der Reihe nach alle ihre Wörter, davor liegt eine Pause. Dafür werden die anderen Phasen bei Bedarf kürzer. Das Programm zeigt dir im Tab "Progression" an, wenn es deine Werte kürzen musste. Bei einer Minute dauert jede Phase dann etwa 4 bis 6 Sekunden und die Pausen etwa 3 Sekunden. Für die volle Steigerung mit langen Pausen ist ein Lied ab 3 Minuten besser.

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

Alternativ wählst du "Eigene Wörter (selbst eintippen)" und tippst die Wörter pro Phase direkt in die Felder.
""",

"Takt und Beats": """\
Alles Rhythmische braucht ein Lied, das analysiert wurde (steht im Tab "Lied").

- Metronom im Takt: Das Metronom-GIF schwingt passend zum BPM. Du wählst, wie viele Beats ein voller Durchlauf dauert. In Pausen steht es still. Mit Phasen wird es zusätzlich in ganzen Beats schneller: Level 1-4 wie eingestellt, Level 5-7 doppelt so schnell, Level 8 vierfach.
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
Im Hauptordner (neben start.bat) liegen nur README.md, requirements.txt, start.bat und settings.json. Alles, was du selbst befüllst, liegt im Ordner "user data":

- audio files: deine Lieder (mp3, wav, m4a, ogg, flac).
- content: Bilder und Videos, aus denen das Video gebaut wird.
- generated goon cumpilations: fertige Videos.
- text presets: Wort-Presets für die Progression (.txt).
- effect presets: Effekt-Presets (.json).
- overlays: eigene Overlay-GIFs oder -Videos.
- savefiles: gespeicherte Projekte (.gcgproj).
- cache: Vorschau-GIFs und Lied-Analysen. Darf jederzeit gelöscht werden, wird neu erzeugt.

Dateien: settings.json (Hauptordner) und user data/gui_state.json speichern deine letzten Einstellungen. user data/metronome.gif ist das Metronom und kann ausgetauscht werden. Der Programmcode samt Logo liegt im Ordner "app".
""",

"Schneller rendern": """\
Das Rendern nutzt standardmäßig mehrere CPU-Kerne: Das Video wird in Stücke geteilt, die Stücke werden gleichzeitig berechnet und danach zusammengesetzt. Das hilft vor allem bei Overlays.

Im Tab "Render" kannst du die Zahl der Kerne wählen. "Automatisch" nimmt alle Kerne bis auf einen (maximal 8). Kurze Videos unter 25 Sekunden und die Vorschau laufen immer auf einem Kern, weil das Starten der Hilfsprozesse sonst länger dauert als es spart.

Wird der Arbeitsspeicher knapp, stell weniger Kerne ein. Startet die Parallel-Berechnung nicht, rechnet das Programm automatisch auf einem Kern weiter.
""",
}


HELP_EN = {
"First steps": """\
How a video is made:

1. Song: in the "Song" tab choose a song from the folder "audio files". The program detects BPM, beats and drops. The longer the song (ideally 3 minutes or more), the better the phases and pauses work.
2. Media: images and videos go into the folder "content". The button in the "Media" tab opens it. Load new images and videos in the "Download" tab.
3. Tempo and length: how long each image is shown, or cut on the beat.
4. Effects: choose an effect preset or switch effects on one by one. A small preview runs next to every effect.
5. Progression: words, metronome and effects get more intense phase by phase.
6. Render: first the preview (15 seconds), then the whole video.

Tip: the "Start assistant" button guides you through everything in order.
""",

"Effect presets": """\
An effect preset is a ready-made selection of effects.

Included:
- auto: all main effects, balanced.
- love: soft and pink, crossfades, zoom/whip blur, photo wall, hearts, sparks, plasma.
- chaos: everything on. Very intense (strobe warning!).
- clean: calm, only zoom, crossfade, text.
- glitchcore: harsh and digital, glitch, RGB split, scanlines.

Own preset: switch the effects on as you like and click "Save as preset". It is stored as a small .json file in the folder "effect presets" and can be copied or shared from there.

If you choose a preset and then change a switch, the dropdown goes back to "Custom selection".

Own overlays: put GIFs or videos into the folder "overlays" and switch on "Overlay: your own GIF/video files". They are laid over the video in screen blend like the built-in overlays (sparks, hearts, plasma ...). Black becomes transparent, so clips on a black background work best.
""",

"Text presets and phases": """\
The progression divides the video into 8 phases (as a percentage of the length):

Phase 1: 0-10 %   Phase 2: 10-30 %   Phase 3: 30-50 %   Phase 4: 50-60 %
Phase 5: 60-80 %  Phase 6: 80-90 %   Phase 7: 90-95 %   Phase 8: 95-100 %

Between the phases there are short pauses (default 4 seconds, adjustable). The pause sits in the middle of the border and snaps to the nearest beat or drop (within 1.5 seconds). During the pause the metronome stands still, the effects calm down and the pause words appear.

Phases are at least 8 seconds long (adjustable). With short videos pauses and minimum length shrink automatically, and short phases get a bit more time at the expense of long ones, so that all 8 phases always appear, the last one too. The last phase always gets at least 15 % of the length (40 seconds at most) and shows all its words in order, with a pause before it. The other phases get shorter if needed. The "Progression" tab tells you when your values had to be shortened. At one minute each phase lasts about 4 to 6 seconds and the pauses about 3 seconds. For the full build-up with long pauses a song of 3 minutes or more is better.

Modes:
- Off: only the texts from the Effects tab.
- Words + metronome: different words per phase, the metronome gets faster (0.4x to 1.4x).
- Words + metronome + effects: in addition shake, glitch and parallax get stronger per phase.

Text presets are .txt files in the folder "text presets". Structure:

[phase 1]
word one, word two, word three
[phase 2]
...
[pause]
breathe, wait

Up to 20 words per phase, 5 are chosen at random. Lines starting with # are comments. Included are "normal_preset" and "professional_gooner_preset". Copy a file and edit it and you have your own preset. It shows up in the dropdown as soon as you reopen the tab or restart the program.

Alternatively choose "Own words (type them yourself)" and type the words per phase directly into the fields.
""",

"Rhythm and beats": """\
Everything rhythmic needs a song that has been analysed (shown in the "Song" tab).

- Metronome in time: the metronome GIF swings to the BPM. You choose how many beats one full swing takes. In pauses it stands still. With phases on, it also gets faster in whole beats: levels 1-4 as chosen, levels 5-7 twice as fast, level 8 four times as fast.
- Text in time: the text changes every 1, 2, 4 or 8 beats instead of on every cut, with a short fade in and out.
- Beat effects (group "Rhythm"): beat punch (short zoom), light pulse and RGB split on every beat. Beats right after a drop hit harder. You set the strength with the slider.
- Cut on beat: choose "Beat sync (cuts on the beat of the song)" in the Tempo tab, then the image changes also sit on beats and drops (drops trigger a flash).

Without a detected song the metronome and text work as before and the beat effects do nothing.
""",

"Live preview and projects": """\
Live preview ("Live" tab):
Pre-renders 3, 5 or 8 seconds small and plays them right in the window in a loop, without sound. With the slider you jump to a place in the song, for example a drop or another phase. Beats, text, phases and effects match that place. The random cuts in the finished video are different.

Projects ("Save" and "Load" buttons top right and in the "Render" tab):
"Save" puts song, length and all settings into a .gcgproj file in the folder "savefiles". "Load" restores everything. The images and the song themselves are not in the file: they must be in the folders "content" and "audio files". If the song is missing, the program tells you.

Progress:
While rendering the status line shows percent, elapsed time and the estimated time left, the window title shows the percent. When the video is done a sound plays and the window jumps to the front (can be switched off in the "Render" tab).
""",

"Folders": """\
The main folder (next to start.bat) only holds README.md, requirements.txt, start.bat and settings.json. Everything you fill yourself lives in the folder "user data":

- audio files: your songs (mp3, wav, m4a, ogg, flac).
- content: images and videos the video is built from.
- generated goon cumpilations: finished videos.
- text presets: word presets for the progression (.txt).
- effect presets: effect presets (.json).
- overlays: your own overlay GIFs or videos.
- savefiles: saved projects (.gcgproj).
- cache: preview GIFs and song analyses. Can be deleted any time, is created again.

Files: settings.json (main folder) and user data/gui_state.json store your last settings. user data/metronome.gif is the metronome and can be swapped. The program code and the logo are in the folder "app".
""",

"Faster rendering": """\
By default rendering uses several CPU cores: the video is split into pieces, the pieces are calculated at the same time and joined afterwards. This helps especially with overlays.

In the "Render" tab you can choose the number of cores. "Automatic" uses all cores but one (at most 8). Short videos under 25 seconds and the preview always run on one core, because starting the helper processes would take longer than it saves.

If memory gets tight, set fewer cores. If the parallel calculation does not start, the program continues on one core automatically.
""",
}
