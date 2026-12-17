<p align="center"><img src="assets/hero.png" alt="Lyrics file plus audio in, on-beat kinetic type video out. Mean gap between the true beat and a line's first frame: 5.0 ms, measured." width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-191919?style=flat-square" alt="MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12_tested-338ced?style=flat-square" alt="Python 3.12">
  <img src="https://img.shields.io/badge/tests-10_passing-00a888?style=flat-square" alt="10 tests passing">
  <img src="https://img.shields.io/badge/runs_on-CPU-e76624?style=flat-square" alt="CPU only">
</p>

<h1 align="center">🎯 Lines land 5 ms from the beat<br>instead of 36 ms, measured on rendered frames.</h1>

<h3 align="center">Give it a timed lyrics file (LRC or TSV) and an audio file. It finds the beat grid, snaps each line to a beat and renders a kinetic-typography MP4 on the CPU.<br>Measured on 8 generated songs with known beat times and 40 lines, not on music I picked.</h3>

<br>

<table align="center"><tr>
<td align="center" width="33%"><h2>🎯 5.0 ms</h2><b>mean line-onset error vs. the true beat</b><br><sub>60 fps; 35.7 ms with the timestamps as written</sub></td>
<td align="center" width="33%"><h2>🥁 2.4 ms</h2><b>mean beat-position error of the detector</b><br><sub>8 songs, 88 to 144 BPM, max BPM error 0.04</sub></td>
<td align="center" width="33%"><h2>⏱️ 34 fps</h2><b>1080p, including the MP4 encode</b><br><sub>74 fps at 720p, Ryzen 9 7950X3D, no GPU</sub></td>
</tr></table>

<p align="center"><a href="#-install">🚀 Install</a> · <a href="#-results">📊 Results</a> · <a href="#%EF%B8%8F-how-it-works">⚙️ How it works</a> · <a href="#%EF%B8%8F-limits">⚠️ Limits</a> · <a href="README.ko.md">🇰🇷 한국어</a></p>

<p align="center"><img src="assets/results.png" alt="Onset error against the true beat with timestamps as written and snapped to the beat, at 30 and 60 fps" width="100%"></p>

## 🌱 New here?

A lyric video shows the words of a song on screen in time with the music. If the words are timed by hand, they often appear a little too early or too late, so they miss the beat. lyric-pv listens to the song, finds where the beats fall, and nudges each line so it appears exactly on a beat, then draws the words with a letter-by-letter animation and saves a video. It is for people who make lyric videos or music clips. The headline "5 ms" is how far off the beat each line starts, on average: 5 thousandths of a second, far too small to notice. Without the nudge, the same lines were 36 ms off, which is about one video frame, enough to feel slightly loose. All tests used songs made by code, so the true beat times were known.

<p align="center"><img src="assets/demo.gif" alt="Demo: letters of each lyric line arrive one by one, the emphasised word glows, the background pulses on the beat" width="70%"></p>

## Before → After

<p align="center"><img src="assets/before-after.png" alt="Before and after" width="100%"></p>

Left: a plain static lyric frame (white text on black, the whole line at once). Right: the lyric-pv frame of the same line, 0.6 s after it starts. Both are real output; the gap numbers are the measured means on the 40-line test. Regenerate with `python analysis/before_after.py`.

## 🤔 Why

Hand-timed lyrics are written a little early or late. Show them as written and the text lands next to the beat instead of on it. lyric-pv reads the audio, finds the beat grid and moves each line's start and end onto the nearest beat (only if it is within 120 ms, so a deliberate off-beat line stays off-beat). Inside a line every character gets its own entry time.

| Piece | What it does |
|---|---|
| `lyric_pv.lyrics` | parses `[mm:ss.xx]text` (LRC) or `start<TAB>end<TAB>text`; `*word*` marks emphasis; a blank LRC line ends the previous line |
| `lyric_pv.beats` | constant-tempo beat grid from audio: spectral flux in 3 bands, tempo and phase search, linear refit |
| `lyric_pv.render` | frames as numpy arrays: per-character rise/fade/overshoot, glowing emphasis, beat-pulsing gradient, progress bar |
| `lyric_pv.video` | pipes the frames to `ffmpeg` (libx264, AAC) |
| `lyric_pv.synth` | generated test songs with known beats (kick, snare, hats, chord pad) |

## 🚀 Install

<p align="center"><img src="assets/terminal.gif" alt="python -m lyric_pv demo, beats and pytest with real output" width="88%"></p>

```sh
git clone https://github.com/Cray5TP/lyric-pv
cd lyric-pv
pip install -r requirements.txt          # numpy, Pillow. ffmpeg must be on PATH
python -m lyric_pv demo -o demo.mp4      # generated 120 BPM song + the bundled original lyrics
python -m lyric_pv render my.lrc song.wav -o out.mp4 --size 1920x1080 --fps 60
```

`render` takes any audio ffmpeg can read (16-bit WAV is read directly). Without audio it uses the timestamps as written. The default font is Inter (SIL OFL), downloaded to `~/.cache/lyric-pv` on first use and never bundled; pass `--font` for any TTF/OTF, for example a CJK font. Other commands: `python -m lyric_pv beats song.wav` (BPM and beat times), `--no-snap`, `--snap-ms`, `--lead-ms`, `--preset`.

Lyrics file (see `examples/demo.lrc`, `examples/demo.tsv`):

```
[00:02.46]Every step keeps *time* with the beat
[00:04.55]Turn it *up*
[00:06.43]
```

## 📊 Results

Measured on 2026-12-16: Ryzen 9 7950X3D (32 threads), Windows 11, Python 3.12.8, numpy 2.4.6, Pillow 13.0.0, ffmpeg N-118175. Everything is in [analysis/results.json](analysis/results.json); `python analysis/evaluate.py` reproduces it in about 7 minutes.

- **Onset vs. the true beat.** 8 generated songs (88 to 144 BPM), 5 lines each, 40 lines. A line's onset is the first rendered frame whose pixels differ from the text-free background (more than 24 levels on at least 40 pixels, 1280x720). At 60 fps the mean error is **5.0 ms** with snapping and **35.7 ms** without; at 30 fps it is 12.6 ms and 36.4 ms. The 95th percentile at 60 fps is 10.5 ms against 83.4 ms. All 40 lines are within 20 ms at 60 fps with snapping (30% without).
- **The "without" numbers use SIMULATED jitter.** I moved each lyric timestamp by a random ±80 ms, like a person tapping along, so the unsnapped error is a property of that assumption.
- **Timestamps as written** (the 10 demo lines, no snapping): the first visible frame comes 15.3 ms after the timestamp at 30 fps (max 30 ms) and 8.7 ms at 60 fps (max 16.7 ms), always within one frame.
- **Beat detector.** BPM error at most 0.04 on 8 songs, mean beat position error 2.4 ms. Tuning songs and test songs use different seeds, tempos and offsets.
- **Speed.** 1080p: 33.5 fps with the x264 encode (runs 31.2, 34.2, 33.6), 24 fps for the renderer alone (runs 23.7 to 38.7, a noisy desktop). 720p: 73.8 fps with encode, 80.9 fps renderer alone. So a 1080p video renders about 1.1x real time.

**How to read these numbers**

- **Onset error (ms).** How far a line's first appearance is from the true beat. Smaller is better. Under about 17 ms (one frame at 60 fps) looks "on the beat" to the eye; 36 ms starts to feel slightly off.
- **BPM error (0.04).** How far the detected tempo is from the true one, in beats per minute. 0.04 is extremely small.
- **Beat position error (2.4 ms).** How close the detector places each beat to where it truly is. Smaller is better.
- **Percentile (95th) and "within 20 ms".** The 95th percentile is the error that 95 of 100 lines stay below. "All 40 within 20 ms" means no line was noticeably late.
- **fps.** Frames per second of the renderer. 34 fps at full HD means a video is made about 1.1 times faster than it plays. Higher is better.
- **Simulated jitter.** The "without snapping" numbers assume a person taps the timing with up to 80 ms of error, so they come from an assumption, not from real lyric files.

The bar chart above is Fig. 1 (onset error, 40 lines); the Before → After frames are Fig. 2.

## ⚙️ How it works

- **Beat grid.** Short-time spectral flux (1024-point FFT, 10 ms hop) is computed per band (below 200 Hz, 200 to 2000 Hz, above), each band scaled by its own 98th percentile so broadband hats cannot drown the kick. Tempo (70 to 180 BPM) and phase come from scoring candidate grids on that envelope; if alternate pulses are weak, the tempo is halved. A line fit through the envelope peaks gives the final BPM and offset.
- **Snapping.** A line start or end within `--snap-ms` (120) of a beat moves onto it. Lines never overlap.
- **Per character.** Each visible character enters `stagger` seconds after the previous one (at most 30 ms, less on short lines), rises with an ease-out-back overshoot and fades in over 0.22 s; the line leaves in the last 0.25 s. Emphasised characters are gold with a glow.
- **Latency lead.** The text animation starts `--lead-ms` (16) early, because the first frames of a fade-in are too faint to read as "on the beat". I picked 16 ms from the as-written test above; the beat-sync test uses other lines and songs.
- **Frames.** Glyphs are cut out once per line and composited as cropped alpha masks into a numpy frame; the background is a pre-built gradient scaled by a beat pulse.

## 🛠️ Customize

Colors, timings and palettes are constants at the top of `lyric_pv/render.py` (`IN`, `OUT`, `PALETTES`, `ACCENT`). `Renderer(lines, grid, size, fps, font, snap_ms, lead_ms)` returns RGB frames via `frame(t)`, so you can feed them to any encoder.

## ⚠️ Limits

- **Constant tempo only.** The grid is one BPM and one offset. Songs with tempo changes or rubato need a different tracker.
- **Tested on generated songs only.** No real music is used in this repo, so I have no number for real recordings. The detector relies on percussive onsets; sparse or ambient audio may fail or pick half or double tempo.
- **One-frame floor.** Frames are discrete, so some error always remains (33.3 ms at 30 fps, 16.7 ms at 60 fps). The measured onset depends on my visibility threshold.
- **Simulated jitter.** The ±80 ms hand-timing error behind the "35.7 ms" figure is an assumption, not data from real lyric files.
- **Look.** One line on screen at a time, centered, at most two rows. Default font Inter has no CJK glyphs. I did not check audio/video sync in a player, only the frame times.
- **Speed is noisy.** Renderer-only 1080p runs ranged from 24 to 39 fps on this machine.

## 📖 Words used here

- **Lyric video / PV.** A video that shows the song's words on screen. PV stands for promotional video, the Japanese name for a music clip.
- **Kinetic typography.** Text that moves and animates, with letters arriving one by one.
- **LRC / TSV.** Two simple text formats for timed lyrics: `[mm:ss.xx]text` lines, or start, end and text separated by tabs.
- **Beat / BPM / tempo.** One pulse of the music, and how many pulses there are per minute (the speed of the song).
- **Beat grid.** The list of the times when each beat lands.
- **Snap.** Moving a line's start or end to the nearest beat.
- **Onset.** The moment something first appears or starts. Here, the first frame in which the line is visible.
- **Spectral flux / FFT.** A way to measure how fast the sound changes in different pitch ranges, which reveals drum hits.
- **Percussive.** Sounds that start sharply, like drums.
- **Hop / band.** The small time step between measurements, and a pitch range (low, middle, high).
- **Percentile.** The value that a given share of results stay below.
- **Offset / phase.** Where in time the beat pattern starts.
- **Rubato.** Music that speeds up and slows down on purpose; this tool assumes a steady tempo.
- **Easing / overshoot.** A motion that slows toward the end, and one that goes slightly past the target and settles back.
- **Alpha mask / composite.** A see-through cut-out of each letter, and the act of laying it over the background.
- **Frame / fps.** One still picture of a video, and frames per second.
- **1080p / 720p.** Video sizes of 1920x1080 and 1280x720 pixels.
- **MP4 / x264 / AAC / ffmpeg.** A common video file type, its video and audio coding methods, and the free program that does the encoding.
- **Encode.** Turning frames into a compact video file.
- **CPU / GPU.** The main chip and the graphics chip. No GPU is needed.
- **numpy / Pillow.** Free Python tools for number crunching and for images and text.
- **Font / OFL / CJK.** A typeface, the free font licence (SIL Open Font License), and the group of Chinese, Japanese and Korean scripts, which need a font with those glyphs.
- **Latency lead.** Starting the animation a few milliseconds early so it reads as on time.
- **MIT license.** You may use and change the code for free.
- **Tests (pytest).** Small programs that check the code still works.

## ⭐ If this helped

Star the repo so others find it, and open an issue with a timing problem you hit.

## 📄 License

MIT. Fonts and tools used for the README images are listed in [CREDITS.md](CREDITS.md).
