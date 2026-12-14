#!/usr/bin/env python3
"""bumper.py: the projector end bumper (bumper/README.md) as a 3.5 s mp4, for one version, URL and size.

Built 2026-10-31 as the render path for JC's ruled close. It runs the final page's own engine (bumper/src/engine-a.js,
the card() and timeline from projector-bumper.html, with the traced drawing in bumper/src/a-marks.json) in headless
Chromium through Playwright, steps the engine's paused animations on a fixed clock (frame n is t = n/30 s, never the wall
clock), screenshots each of the 105 frames and pipes them to ffmpeg with a silent stereo track, so every render of the
same settings is the same frames. Newsreader comes from Google Fonts, as on the page; a render with the font missing
stops instead of falling back to Georgia.

  python3 bumper.py --version paper --url example.com --size 4x5 --out ~/Movies/shorts/jc/out/bumper-paper.mp4
  [--url URL]     default: $SHORTS_URL, else example.com
  [--face NAME]   the URL in a sub-identity's face, from ~/.config/shorts/faces.json (see FACES below)
  [--sheet]       also writes <out>-sheet.png, one frame per beat (projector, hand, line, lamp and beam, URL)
  [--no-cache]

Versions: paper (default), lightgray (or gray), blue (the all-blue ink: projector, hand, pen, line and underline in
#2f6fb0, the URL stays ink), acetate. Sizes: 4x5 (1080x1350), 16x9 (1920x1080), 9x16 (1080x1920). The mark is the
underline, the only one traced into a-marks.json so far. shorts.py calls render() for an end_card with "mode": "bumper"
or for render --bumper; finished renders are cached in <media root>/bumper/cache/ (media.py) by a hash of the engine, the
drawing and the settings, so a re-run of a clip costs nothing.
"""
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
import media

HERE = Path(__file__).resolve().parent.parent / "bumper"
FF = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FPS, END_MS = 30, 3500
FRAMES = FPS * END_MS // 1000   # 105
SIZES = {"4x5": (1080, 1350), "16x9": (1920, 1080), "9x16": (1080, 1920)}
VERSIONS = {"paper": "paper", "lightgray": "lightgray", "gray": "lightgray", "light-gray": "lightgray",
            "blue": "allblue", "allblue": "allblue", "blue-ink": "allblue", "acetate": "acetate"}
DEFAULT_URL = os.environ.get("SHORTS_URL", "example.com")   # the URL the bumper closes on when none is given


def _faces():
    """Sub-identity faces for the URL (2026-11-07), kept outside the repo in ~/.config/shorts/faces.json. Each entry is
    either a picture shown in place of the URL text, or a local font file (embedded into the page) and its ink:
      {"walk": {"image": "~/some-site/logo.png"},
       "walk-text": {"family": "Swash", "file": "~/Library/Fonts/swashr.ttf", "text": "#007000"}}
    No file, no faces."""
    p = Path.home() / ".config" / "shorts" / "faces.json"
    if not p.is_file(): return {}
    try: return json.loads(p.read_text())
    except ValueError as e: raise SystemExit(f"bumper: {p} is not valid JSON ({e})")


FACES = _faces()
GROUND = {"paper": "#f8f7f4", "lightgray": "#e6e4e0", "allblue": "#f8f7f4", "acetate": "#f8f7f4"}
SHEET_S = (0.30, 0.90, 1.10, 1.45, 1.75, 2.10, 2.40, 3.45)   # base, head, hand coming in, hand at the glass, line, lamp, beam, URL
FONT_CSS = "https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&display=swap"
LAYOUT_SIZE = {"9x16-crop": "9x16", "4x5": "4x5", "16x9": "16x9"}   # shorts.py layouts -> bumper sizes


def theme_of(version):
    if version not in VERSIONS: raise SystemExit(f"bumper: version {version!r} is not one of paper, lightgray, blue, acetate")
    return VERSIONS[version]


def face_css(face):
    if not face: return "", None
    if face not in FACES: raise SystemExit(f"bumper: face {face!r} is not one of {', '.join(FACES)}")
    f = FACES[face]
    if "image" in f:   # a picture in place of the URL text: embedded as a data URL with its aspect
        import base64, io
        from PIL import Image
        png = Path(os.path.expanduser(f["image"]))   # the site repo's own file, so the bumper follows the site
        if not png.is_file(): raise SystemExit(f"bumper: face {face} needs {png} (the image named in faces.json is not on this machine)")
        im = Image.open(png).convert("RGBA"); b = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
        im = im.crop((max(0, b[0] - 6), max(0, b[1] - 6), min(im.width, b[2] + 6), min(im.height, b[3] + 6)))   # to the lettering
        buf = io.BytesIO(); im.save(buf, "PNG")
        return "", {"image": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), "aspect": im.width / im.height}
    ttf = Path(os.path.expanduser(f["file"]))
    if not ttf.is_file(): raise SystemExit(f"bumper: face {face} needs {ttf} (install the font on this machine)")
    import base64
    b64 = base64.b64encode(ttf.read_bytes()).decode()
    css = f"@font-face{{font-family:'{f['family']}';src:url(data:font/ttf;base64,{b64}) format('truetype')}}"
    return css, {"font": f"'{f['family']}', Newsreader, Georgia, serif", "text": f["text"]}


def page_html(theme, url, size, face=None):
    w, h = SIZES[size]
    engine = (HERE / "src/engine-a.js").read_text(); marks = (HERE / "src/a-marks.json").read_text()
    fcss, fopt = face_css(face)
    o = {"url": url, "size": size, "theme": theme, "label": f"Projector end bumper, {url}"}
    if fopt: o["face"] = fopt
    opts = json.dumps(o)
    fam = FACES[face].get("family", "Newsreader") if face else "Newsreader"
    return f"""<!doctype html><meta charset="utf-8">
<link href="{FONT_CSS}" rel="stylesheet">
<style>{fcss}html,body{{margin:0;background:{GROUND[theme]}}}#host{{width:{w}px;height:{h}px;line-height:0}}#host svg{{display:block;width:{w}px;height:{h}px}}</style>
<div id="host"></div>
<script id="marks" type="application/json">{marks}</script>
<script>
const NS = 'http://www.w3.org/2000/svg';
const WAAPI = !!Element.prototype.animate;
const MA = JSON.parse(document.getElementById('marks').textContent);
{engine}
window.__ready = (async () => {{
  await document.fonts.load('400 92px Newsreader'); await document.fonts.load("400 92px '{fam}'");
  const font = document.fonts.check('400 92px Newsreader') && document.fonts.check("400 92px '{fam}'");
  window.__card = ProjA.card(document.getElementById('host'), {opts});
  await document.fonts.ready;
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  return {{ font, waapi: WAAPI, end: ProjA.TL.end }};
}})();
</script>"""


def key_of(theme, url, size, face=None):
    h = hashlib.sha256()
    for part in ((HERE / "src/engine-a.js").read_bytes(), (HERE / "src/a-marks.json").read_bytes(), Path(__file__).read_bytes(),
                 (f"{theme}|{url}|{size}" + (f"|{face}" if face else "")).encode()):
        h.update(part)
    return h.hexdigest()[:16]


def frames_to_mp4(theme, url, size, out, face=None):
    from playwright.sync_api import sync_playwright
    w, h = SIZES[size]
    work = Path(tempfile.mkdtemp(prefix="bumper-")); page_f = work / "bumper.html"; page_f.write_text(page_html(theme, url, size, face))
    ff = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
                           "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{END_MS / 1000:.3f}",
                           "-vf", "format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "medium", "-crf", "14",
                           "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest", "-video_track_timescale", "90000",
                           "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg.goto(page_f.as_uri()); st = pg.evaluate("window.__ready")
            if not st["font"]: raise SystemExit("bumper: Newsreader did not load (no network?); not rendering with a fallback face")
            if not st["waapi"] or st["end"] != END_MS: raise SystemExit(f"bumper: engine state unexpected: {st}")
            for n in range(FRAMES):
                pg.evaluate("t => new Promise(r => { __card.seek(t); requestAnimationFrame(() => r()); })", n * 1000 / FPS)
                ff.stdin.write(pg.screenshot(type="png"))
            br.close()
    finally:
        ff.stdin.close(); rc = ff.wait(); shutil.rmtree(work, ignore_errors=True)
    if rc: raise SystemExit(f"bumper: ffmpeg failed ({rc})")


def render(version="paper", url=DEFAULT_URL, size="4x5", out=None, cache=True, face=None):
    """Render (or reuse) the bumper; returns the mp4 path (out when given, else the cache file)."""
    theme = theme_of(version)
    if size not in SIZES: raise SystemExit(f"bumper: size {size!r} is not one of {', '.join(SIZES)}")
    cache = media.root() / "bumper/cache"; cache.mkdir(parents=True, exist_ok=True)
    cached = cache / f"{theme}-{size}{'-' + face if face else ''}-{key_of(theme, url, size, face)}.mp4"
    if not (cache and cached.is_file() and cached.stat().st_size):
        tmp = cached.with_suffix(".part.mp4"); frames_to_mp4(theme, url, size, tmp, face); tmp.replace(cached)
    if out is None: return cached
    out = media.guard(Path(os.path.expanduser(str(out))).absolute()); out.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(cached, out)
    return out


def sheet(mp4):
    png = mp4.with_name(mp4.stem + "-sheet.png")
    sel = "+".join(f"eq(n,{round(s * FPS)})" for s in SHEET_S)
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp4), "-vf", f"select='{sel}',scale=360:-1,tile={len(SHEET_S)}x1",
                    "-fps_mode", "vfr", "-frames:v", "1", str(png)], check=True)
    return png


def main():
    a = argparse.ArgumentParser(description="Render the projector end bumper to mp4.")
    a.add_argument("--version", default="paper", help="paper | lightgray | blue | acetate")
    a.add_argument("--url", default=DEFAULT_URL); a.add_argument("--size", default="4x5", choices=list(SIZES))
    a.add_argument("--out", required=True); a.add_argument("--sheet", action="store_true"); a.add_argument("--no-cache", action="store_true")
    a.add_argument("--face", choices=list(FACES), help="the URL in a sub-identity's face: a key of ~/.config/shorts/faces.json")
    a = a.parse_args()
    out = render(a.version, a.url, a.size, a.out, cache=not a.no_cache, face=a.face)
    print(f"wrote {out} ({END_MS / 1000:.1f}s, {FRAMES} frames at {FPS} fps, {a.version}, {a.size}, {a.url})")
    if a.sheet: print(f"sheet {sheet(out)}")


if __name__ == "__main__":
    main()
