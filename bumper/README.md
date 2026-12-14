---
title: "The projector end bumper: closes every video made for JC"
created: 2026-10-31
status: RULED 2026-10-31 (JC picked the final in the Projector A vs B session). Render to video BUILT 2026-10-31 (engine/bumper.py; shorts.py render --bumper); see "Rendering" below.
description: "The animated projector mark is the end bumper on every video made in support of JC. Same 3.5 s sequence every time; the URL and what is drawn on the glass vary. Before each video, ask JC which version (paper / light gray / blue ink / acetate, which symbol, which URL) with a suggested pick."
---

# The projector end bumper

**Rule (JC, 2026-10-31):** every video made in support of JC ends with this bumper. It plays the same way every time. Two things vary per video: the URL, and what is drawn on the glass (the "transparency message").

**Before making any video, ask JC which version to use**, with a suggested pick. See "The ask" below. Never pick silently.

- The reference page: `projector-bumper.html` in this folder (self-contained; fonts from Google Fonts). It carries the `card()` engine, the timeline and the traced drawing inline.
- Source, as the renderer reads it: `src/engine-a.js` (the `card()` engine and the timeline), `src/a-marks.json` (the traced drawing and the underline), `src/final.template.html` (the page the engine is injected into). The first two are in this repo; the template is not.
- A symbol playground (a sketch tool: type a URL, pick or draw a mark, see it projected) exists as a separate page, not in this repo.

## What it is

An overhead projector draws itself, a hand with a pen comes in from the right, the pen draws a mark on the glass, the lamp comes on, the beam throws the light onto a faint screen, and the URL appears with the drawn mark as its underline.

Draw order is fixed: the whole projector, then the hand, then the pen, then the line, then the light. The line lands before the lamp comes on.

## The sequence (3.5 s, every version)

| Beat | Start | End |
|---|---|---|
| Projector: base | 0.00 | 0.60 |
| Projector: arm | 0.60 | 0.78 |
| Projector: head | 0.78 | 0.95 |
| Hand and pen come in from the right, settle at the line's start | 0.95 | 1.55 |
| The line goes down on the glass; the hand moves with the pen | 1.55 | 1.90 |
| Still | 1.90 | 2.00 |
| Lamp on (on, dip, full) | 2.00 | 2.15 |
| Beam out to the screen; the line lands as the underline | 2.15 | 2.55 |
| URL fades in | 2.55 | 2.85 |
| Hold | 2.85 | 3.50 |

On the acetate version the sheet lands on the glass 0.69 to 0.95 s; every other beat is unchanged.

## The versions

| Version | Ground | Lines | Use it when |
|---|---|---|---|
| **Paper** (the main one) | #f8f7f4 | ink #1a1a1a | The default. Anything ending on his main site. |
| **Light gray** | #e6e4e0 | ink #1a1a1a | The video's last frame is already paper or white, so the bumper needs to read as its own card. |
| **Blue ink** | #f8f7f4 | everything drawn in #2f6fb0 (projector, hand, pen, line, underline); URL stays ink | A video for his consulting practice; a softer, more "drawn" close. |
| **Acetate** | #f8f7f4 | a blue sheet (#8db8e8) on the glass, line in #2f6fb0 | A project video, where the thing drawn on the acetate stands for the project. JC: something simple drawn on the acetate projects into something complex on the screen. |

All lines are the pen's width (no thick strokes anywhere). Sizes: 4:5 (1080 by 1350) is the main card; 16:9 and 9:16 are on the final page.

Dropped and not to be offered: night grounds, mid gray, blue on the line only, a second-typeface treatment and two-color print treatments, the simplified cartoon projector, the other hand entrances.

## What varies

- **The URL.** His main site by default (`example.com` in the examples here). Long URLs shrink to fit.
- **The URL's face, for a sub-identity (JC 2026-11-07).** A piece for one of JC's own sub-identities can close on that identity's lettering: `bumper.py --face NAME` / `day.py --face NAME` puts that project's own logo (an image file, cropped to the lettering at render time) in the beam in place of the URL text, no .com, with the same pen underline. A second kind of face types the URL in the logo's typeface instead; JC found that hard to read the first time, so the logo is the default. Everything else (sequence, projector, hand, pen line) stays the same. Faces live in `bumper.FACES`; with no face the render is unchanged.
- **The mark on the glass.** Default: the drawn underline with a slight lift at the end (A's mark). Other marks (circle, arrow, check, star, wave, heart, or JC's own drawing; projected once, three in a row, or a ring of eight) can be tried in the symbol playground. Only the underline is in the final engine today; a new mark has to be traced into `src/a-marks.json` before it can render. A flat mark projected once becomes the underline; anything else sits in the light above the URL.

## The ask (before every video): RETIRED 2026-12-01 for JC's own videos

**For JC's own videos the session picks, from the table below, and does not ask** (JC, 11/30, yes to "I make the picks (title, cover, bumper) and show you the package once for one yes"; practices rule 44). The pick is named in the package he sees, where he can change it with a word. The ask below still stands for a client's video and for a new kind of close (a new mark, a new face). The old text, for those cases:

Ask once per video (or once per batch from the same source), before rendering, in this form: the choice in words, a suggested pick, and what the other words would do.

> **End bumper for <video>:** paper, underline, example.com? Suggested: **paper**, because <one reason tied to this video>. Other words: **gray** (if the last frame is already light), **blue** (all blue ink), **acetate + <symbol>** (a project close), or a different URL.

Suggested picks to start from:

| Video | Suggested bumper |
|---|---|
| JC's own clips | Paper, underline, his main site |
| Clips from a podcast he hosts | Paper or blue ink, underline, the podcast's page (the URL in that property's brand kit) |
| A project or site video (one of his projects, a client site) | Acetate, a simple symbol for the project, the project's URL. Example from the playground: a small circle that projects as a ring of eight |
| A video for his consulting practice | Blue ink, underline, the practice's site |
| A clip whose last shot is already a light frame | Light gray, underline, the usual URL |

Never "run the bumper" without the ask on a client's video. If JC has already answered for this batch, use that answer and do not ask again.

## Rendering

**Built 2026-10-31.** `engine/bumper.py` renders the bumper to a 3.5 s mp4 (105 frames at 30 fps, silent stereo track) and `engine/shorts.py` closes a clip with it.

```
python3 bumper.py --version paper --url example.com --size 4x5 --out ~/Movies/shorts/jc/out/bumper/bumper-paper-4x5.mp4 --sheet
python3 shorts.py render <source-id> --property jc [clip ...] --bumper paper [--bumper-url example.com/page]
```

- **Versions:** `paper`, `lightgray` (or `gray`), `blue` (the all-blue ink; the engine calls it `allblue`), `acetate`. **Sizes:** `4x5` (1080x1350), `16x9` (1920x1080), `9x16` (1080x1920); in `shorts.py` the clip's layout picks the size (`9x16-crop` -> 9x16). **Mark:** the underline only, until another mark is traced into `src/a-marks.json`.
- **Three ways to choose it in `shorts.py`:** `render --bumper VERSION [--bumper-url URL]` for one run; a clip field in the cutlist, `"bumper": {"version": "blue", "url": "example.com"}`, so the answer to the ask is kept with the cut; or a brand kit default, `"end_card": {"mode": "bumper", "version": "paper", "url": "example.com"}`. With no URL given, the brand end card's `url`, else its `text` when that is an address, else his main site. The brand kits are unchanged on purpose: the version is JC's answer to the ask, so nothing picks it silently. A clip that still closes on the old card prints a note saying so. `"end_card": false` on a clip still drops the close entirely (parts for `assemble.py`).
- **How it renders:** headless Chromium through Playwright loads the engine (`src/engine-a.js`, `src/a-marks.json`) into a bare page at the exact size, waits for Newsreader (from Google Fonts, as on the page; it stops rather than render in a fallback face), then seeks the paused animations to frame n at t = n/30 s and screenshots each frame into ffmpeg. The clock is fixed, so two renders of the same settings are byte-identical (checked 2026-10-31). Finished renders are cached in `<media root>/bumper/cache/` (`media.py`) by a hash of the engine, the drawing, the script and the settings; a re-run costs nothing, and a change to any of those re-renders. A render takes about 6 s.
- **Checked against the page (2026-10-31):** the final frame's SVG matches `projector-bumper.html` for all four versions at 4:5 and paper at 16:9 and 9:16, except the underline's x coordinates, which differ by up to 0.1 px (the page measures the URL inside a 520 px frame, the render at full size). Test renders of the four 4:5 versions, with `--sheet` strips (one frame per beat), are in `~/Movies/shorts/jc/out/bumper/`.
- **Source synced to the page (2026-10-31):** `src/engine-a.js` was a round behind the final page: 4:5 only, light gray #dcd9d3, and `blueline` (blue on the line only, a dropped version) where the page has `allblue` (projector, hand, pen, line and underline in #2f6fb0, the URL in ink). It now carries the page's engine verbatim (the 16:9 and 9:16 specs, #e6e4e0, `allblue`), so the render matches the ruled page. Design and timing are unchanged.

## Provenance

Built 2026-10-31 over three rounds by two parallel sessions (Projector A and Projector B) from two reference boards, then a side-by-side session. The draw order (projector, hand, pen, line, light) came from a viewer's note on an early round. Final: A's drawing, placement, timing and mark; B's squiggle-to-underline idea and its light gray ground; B's all-blue treatment on A's drawing; A's acetate.
