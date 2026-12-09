# Goon Cumpilation Generator (GCG)

**Welcome, fellow Gooners and Goonettes!** 👋

This is a guide to what GCG is and how to use it. **Adults only (18+).**

**In short:** GCG turns your own [media or downloaded media](#download-tab) into a fast slideshow video with
[effects](#effects-tab), [text overlays](#effects-tab) and a [progression](#progression-tab) that builds up phase by
phase, cut in time with a [song](#song-tab) if you like. Everything runs on your own computer, with a clickable
interface (and an [assistant](#assistant) that walks you through it).

---

## Table of contents

1. [Example](#example)
2. [Installation](#installation)
   - [Option A: executable (no Python needed)](#option-a-executable-no-python-needed)
   - [Option B: Python version (`main` branch)](#option-b-python-version-main-branch)
3. [How to use](#how-to-use)
   - [First video in five minutes](#first-video-in-five-minutes)
   - [Assistant](#assistant)
   - [Song tab](#song-tab)
   - [Media tab](#media-tab)
   - [Tempo & Length tab](#tempo--length-tab)
   - [Effects tab](#effects-tab)
   - [Progression tab](#progression-tab)
   - [Live tab](#live-tab)
   - [Render tab](#render-tab)
   - [Download tab](#download-tab)
   - [Top bar: Save, Load, Help, language](#top-bar-save-load-help-language)
4. [Folders](#folders)
5. [FFmpeg](#ffmpeg)
6. [Tips & safety](#tips--safety)
7. [For developers](#for-developers)
8. [Legal](#legal)

---

## Example

A 24-second sample made with GCG itself: the **chaos** effect preset (without overlays), the Professional Gooner word preset and 39 free cat photos from Wikimedia Commons, no song.

<p align="center"><img src="docs/gcg-demo.gif" alt="Example video made with GCG" width="288"></p>

*Photos: CC0, public domain, CC BY and CC BY-SA images from [Wikimedia Commons](https://commons.wikimedia.org/) (authors and licenses on the file pages). The GIF is a small, low-fps preview; real renders are full-size 9:16 video.*

---

## Installation

GCG is built for **Windows**. There are two ways to get it. Pick one.

| | Option A: executable | Option B: Python version |
| --- | --- | --- |
| Needs Python? | No | Yes (3.12 or 3.13, `start.bat` offers to install it) |
| Needs internet on first start? | No | Yes (installs libraries once) |
| Download size | a few hundred MB | small |
| Good for | just using it | tinkering, changing the code |
| Where | [Releases page](https://github.com/professionalgooner69/goon-cumpilation-generator/releases) | `main` branch |

### Option A: executable (no Python needed)

1. Open the [**Releases**](https://github.com/professionalgooner69/goon-cumpilation-generator/releases) page of this repository and download **`GCG-windows.zip`**.
2. **Unzip the whole folder** somewhere you like (for example `C:\GCG`). Do not move `GCG.exe` out of its folder:
   it needs the `_internal` folder next to it.
3. Double-click **`GCG.exe`**. That's it. FFmpeg is included, nothing gets installed.

Your own files live next to `GCG.exe` in the folder `user data` (see [Folders](#folders)).

> **Windows or your antivirus warns about an unknown program?** That happens with every new unsigned program.
> The exe is built from the open source code in this repository (the build script is in `.github/`), without UPX
> packing, with a self-compiled PyInstaller bootloader. If you don't trust it, use Option B.

### Option B: Python version (`main` branch)

1. Get the code: green **Code** button > **Download ZIP** and unzip it (or `git clone` the repository).
2. Double-click **`start.bat`**. On the first start it
   - checks for Python 3.12 or 3.13 (and offers to install it via winget),
   - creates a private environment `.venv` and installs all libraries (needs internet, takes a few minutes).
3. The window opens. The next starts are instant.

Newer Python versions (3.14+) don't have ready-made packages for some libraries yet, that's why 3.12/3.13 is required.
Prefer the terminal? `app\start_terminal.bat` starts the console version (Python version only).

---

## How to use

### First video in five minutes

1. Put a song (mp3, wav, m4a, ogg, flac) into `user data\audio files` and pick it in the [Song tab](#song-tab).
2. Put images and videos into `user data\content`, or fetch some in the [Download tab](#download-tab).
3. In [Tempo & Length](#tempo--length-tab) choose **Beat-Sync** if you want cuts on the beat.
4. In [Effects](#effects-tab) pick a preset (try **love** or **auto**).
5. Optional: switch on a [Progression](#progression-tab).
6. In the [Render tab](#render-tab) click **Preview (15 s)**. Happy? Click **Render video**.

The finished video appears in `user data\generated goon cumpilations`.

### Assistant

The button **Start assistant** (top right) walks you through Song, Media, Tempo, Length, Rhythm, Effects,
Progression and a final summary, one step at a time. It uses exactly the same settings as the tabs below, so you can
switch between the two whenever you want. New here? Start with the assistant.

### Song tab

Choose the song the video is cut to.

- **Song dropdown:** all audio files from `user data\audio files`. **No song (silent video)** makes a video without sound.
- **Reload** re-reads the folder, **Open folder** opens it.
- When you pick a song, GCG analyses it: length, **BPM**, **beats** and **drops**. The result is cached, so the next
  time it is instant. The info box under the dropdown shows what was found.
- Tip: use a song of **at least 2 to 3 minutes**. With shorter songs the [progression](#progression-tab) phases and
  pauses shrink automatically (all 8 phases are always kept).

### Media tab

Shows the folder with your images and videos (`user data\content`) and how many files are usable.

- **Check again** re-scans the folder, **Open folder** opens it.
- **Choose another folder** uses a different folder as your media source.
- **To Download tab** jumps to the [Download tab](#download-tab) to fetch new material.
- Supported: images (jpg, png, webp, gif) and videos (mp4, webm, mov, mkv). Unreadable files are reported and skipped.

### Tempo & Length tab

This tab has three parts.

**Tempo (how long each image is shown)**

| Setting | Time per image |
| --- | --- |
| Very slow | 1.5 to 3 s |
| Slow | 0.8 to 1.5 s |
| Medium | 0.4 to 0.8 s |
| Fast (default) | 0.2 to 0.4 s |
| Very fast | 0.1 to 0.2 s (flickers like a strobe!) |
| Custom values | you set **Minimum** and **Maximum** with sliders |
| Beat-Sync | cuts on the beat of the song, **Cut on:** every beat, every 2nd or every 4th beat (needs a song with a successful analysis) |

**Rhythm (metronome, text, beat effects)**

- **Metronome swings with the beat (BPM):** the metronome GIF in the corner follows the song's tempo.
- **One metronome swing =** 1, 2 or 4 beats.
- **Text changes:** at every cut, every beat, or every 2 / 4 / 8 beats.
- **Strength of beat effects:** slider that scales the [Beat effects](#effects-tab) (punch, light pulse, RGB split).
- The grey note below explains what is possible with your current song and settings.

**Length of the video**

- **As long as the song** (switch), or set the length yourself with the slider.
- **Repeat images until the video ends:** loops your media if there is not enough of it.
- An estimate shows how many cuts you will get.
- **Videos from the media folder, clip length:** how long a random excerpt of each video plays (as short as an image,
  1 to 2 s, **2 to 4 s (default)**, 4 to 8 s or 8 to 15 s). With Beat-Sync clips run over several beats.

### Effects tab

Every effect has a switch and a small **preview GIF** next to it. Hover over an effect for a longer explanation.

**Presets** (dropdown at the top): a preset is a ready-made selection of switches.

| Preset | Look |
| --- | --- |
| `auto` | all main effects, balanced |
| `love` | soft, pink, dreamy: crossfades, zoom/whip blur, photo wall, glow, hearts, sparks, plasma |
| `chaos` | everything on, very intense (strobe warning!) |
| `clean` | calm: zoom, crossfade, text, vignette |
| `glitchcore` | harsh and digital: glitch, RGB split, scanlines, whip blur, shake |

Change a switch and the dropdown becomes **Custom selection**. **Save as preset** stores your selection as a small
`.json` file in `user data\effect presets` (you can share these files). **Folder** opens that folder, **New preview**
rebuilds the preview GIFs from your own images.

**All effects**

| Group | Effect | What it does |
| --- | --- | --- |
| Transitions | Zoom | the new image zooms in or out on the cut |
| | Ghost crossfade | old and new image overlap half transparent (double exposure) |
| | Zoom blur | radial blur from the centre on the cut |
| | Whip-pan blur | sideways or vertical smear, like a fast camera pan |
| | White flash | short flash with vertical blur on the cut |
| | Photo wall | new image slides in as a grid of tiles (rare, about every 5th cut) |
| Image and motion | Color boost on zoom | stronger colours while zooming (needs Zoom) |
| | Parallax pan | still images slowly slide sideways |
| | Shake | trembling camera |
| | Glitch | colour channels jump apart at random |
| | Strobe | white flash at the start of each cut (stronger on drops, **seizure warning**) |
| | Exposure pulse | warm over-exposure right after each cut |
| | B/W with colour window | dark black-and-white image, only one window (e.g. the eyes) in colour |
| Beat (needs a song) | Beat punch | zoom a few percent on every beat and spring back |
| | Light pulse | image lights up on every beat |
| | RGB split | colour channels split on every beat |
| Look | Vignette | darker edges |
| | Chromatic aberration | red/blue shifted like a cheap lens |
| | Scanlines | fine dark lines, old tube TV |
| | Soft pink glow | bloom over bright areas |
| Text and overlays | Text overlays | the words from the text field or the progression |
| | PNG overlays | your own transparent PNGs in the middle of the picture |
| | Metronome GIF | the swinging metronome in the corner |
| | Sparkles, neon hearts, dripping hearts, paint splats, plasma lightning, neon shapes | built-in overlay clips in screen blend, run in blocks of 1.5 to 4 s |
| | Your own GIF/video files | everything from `user data\overlays` (black becomes transparent) |

**Texts:** type words separated by commas. **Make a progression out of it** spreads them over the
[Progression](#progression-tab) phases. A yellow note warns you about problems (for example Beat effects without a song).

### Progression tab

A progression builds the video up in **8 phases** (as a share of the total length). Between the phases come short
**pauses**: pause words appear, the metronome stands still, effects calm down, but the pictures keep running.

| Phase | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Share of the video | 0 to 10 % | 10 to 30 % | 30 to 50 % | 50 to 60 % | 60 to 80 % | 80 to 90 % | 90 to 95 % | 95 to 100 % |

- **Mode:** **Off** (only the texts from the Effects tab), **Words + metronome** (other words per phase, faster metronome)
  or **Words + metronome + effects** (effects also get stronger per phase).
- **Words from:** a text preset from `user data\text presets` (included: `normal_preset`, `professional_gooner_preset`),
  **Own words** (type them per phase, comma separated, 5 random ones are used per phase) or **My texts from the
  Effects tab**. **Folder** opens the preset folder, **Reload** re-reads it.
- **Pause (seconds):** length of the pauses (0, 2, 3, 4, 5, 6 or 8). Pauses snap to the nearest beat or drop.
- **Phase at least (s):** minimum length of a phase (6 to 20 seconds).
- The plan at the bottom shows the exact times of all phases and pauses for your current song and tells you when values
  had to be shortened. The last phase always gets at least 15 % of the video and a pause before it.
- With Beat-Sync the metronome gets faster in later phases (levels 5 to 7 double, level 8 quadruples the speed).

Your own text preset is just a `.txt` file in `user data\text presets`. Copy an included one and edit it:

```
[phase 1]
word one, word two, word three
[phase 2]
...
[pause]
breathe, wait
```

Up to 20 words per phase (5 are picked at random), lines starting with `#` are comments.

### Live tab

A quick look **inside the window**, without sound.

- The slider picks the **start position** in the song (jump to a drop or another phase), the dropdown picks 3, 5 or
  8 seconds.
- **Create and play preview** renders a small version and loops it. **Stop** ends it.
- Great for checking how an effect or phase looks, much faster than a full render.

### Render tab

**Output**

- **Resolution:** Automatic (from your images), 720x1280 or 1080x1920 (portrait), 1280x720 or 1920x1080 (landscape),
  1080x1080 (square).
- **Frames/second:** 24, 30 or 60.
- **File name:** empty means numbered automatically.
- **CPU cores:** Automatic (recommended), or 1 to 8. More cores render faster (especially with overlays). Short videos
  always use one core.
- **Project:** **Save** and **Load** keep the song and every setting in one `.gcgproj` file in `user data\savefiles`.
- **Sound and blinking window when the video is done** (switch).

**Buttons:** **Preview (15 s)** renders a short test, **Render video** makes the whole thing, **Cancel** stops,
**Open output folder** shows the results. A progress bar with percent and remaining time and a log help while it runs.
Video is written as H.264 via FFmpeg (NVIDIA acceleration is used automatically if available) and the song is added.

### Download tab

Fetch new images and videos straight into your media folder.

1. Paste a link (or type a name; the **Paste** button inserts from the clipboard) and click **Download**. The source is recognised automatically.
2. **Count** and **Time frame** only matter for subreddits, Reddit users and coomer creators.
3. New files show up as thumbnails, the log shows progress. When it is done the [Media tab](#media-tab) re-checks the folder.
4. The **i** button lists all examples inside the program.

| Source | What you enter |
| --- | --- |
| Reddit post | link of the post (image, video or gallery) |
| Subreddit | `r/NAME` or just `NAME` (the most popular posts, count up to 100) |
| Reddit user | `u/NAME` or the profile link (count and time frame apply) |
| Redgifs | `https://www.redgifs.com/watch/...` |
| coomer.st post | link of a single post |
| coomer.st creator | link of the creator, all media (count applies) |
| X / Twitter | link of a post with images, videos or GIFs |
| Direct link | a link ending in `.jpg`, `.png`, `.gif`, `.mp4` ... from any site |

**Include videos** (max. 30 s) is a switch. Videos longer than 30 seconds are skipped, files you already have are not
downloaded twice. Everything lands in `user data\content`.

### Top bar: Save, Load, Help, language

- **Save / Load:** same as in the Render tab (projects as `.gcgproj`).
- **Help:** a window with explanations (first steps, effect presets, text presets and phases, rhythm and beats, live preview and
  projects, folders, faster rendering) and a **System** page (program folder, CPU cores, FFmpeg status).
- **EN / DE:** switches the whole interface between English and German. The window restarts and your settings are kept.

---

## Folders

Everything you fill yourself lives in the folder `user data` (next to `GCG.exe`, or next to `start.bat` in the Python
version). The folders are created on first start.

| Folder | Content |
| --- | --- |
| `audio files` | your songs (mp3, wav, m4a, ogg, flac) |
| `content` | images and videos as raw material |
| `generated goon cumpilations` | finished videos |
| `text presets` | word presets for the progression (`.txt`) |
| `effect presets` | effect presets (`.json`) |
| `overlays` | your own overlay GIFs or videos (black = transparent) |
| `savefiles` | saved projects (`.gcgproj`) |
| `cache` | preview GIFs and song analyses, safe to delete |
| `metronome.gif` | the metronome in the corner, replace it with your own |

Your settings are stored in `settings.json` next to the program. The repository itself never contains media, songs or
personal data.

## FFmpeg

GCG uses FFmpeg to write the video and to add the sound. It ships its own copy (via `imageio-ffmpeg`, and bundled in the
executable), so normally you have to do nothing. On start GCG checks that FFmpeg works (see the log or **Help > System**).
If it is missing in the Python version, run `start.bat` again or install FFmpeg from <https://ffmpeg.org> and add it to your `PATH`.
Without FFmpeg you only get a bigger video without sound.

## Tips & safety

- **Preview first** (15 s), then the whole video. The [Live tab](#live-tab) is even faster.
- Use a song of 2 to 3 minutes or more for a proper build-up.
- With many overlays, raise the **CPU cores** in the [Render tab](#render-tab).
- **Strobe, very fast cuts and flashes can trigger seizures** (photosensitive epilepsy). Be careful.

## For developers

```
app/gui.py       interface (thin shell around the logic)
app/main.py      console version
app/gcg/         logic: settings, planner, renderer, effects, overlays, progression,
                 rhythm, analysis, audio, encoder, previews, i18n ...
.github/         exe build (GitHub Actions workflow + PyInstaller spec)
```

The logic in `app/gcg/` knows neither console nor interface. The renderer gets `Settings`, a media list and optionally a
song with beat analysis. German is the source language of the interface texts; English comes from `app/gcg/i18n_en.py`.

**Building the exe yourself:** run the workflow **Build Windows exe** (Actions tab > Run workflow). It builds on a Windows
runner (PyInstaller `onedir`, no UPX, bootloader compiled from source, version info and icon included) and attaches
`GCG-windows.zip` to a release.

## Legal

Only use material you have the rights to or are allowed to use. The downloader fetches content from third-party sites;
you alone are responsible for copyright and the terms of use. License: see `LICENSE`.
