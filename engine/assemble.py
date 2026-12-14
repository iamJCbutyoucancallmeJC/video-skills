#!/usr/bin/env python3
"""assemble.py: stitch rendered clips into one essay with chapter cards, quote cards and a narration track.

Built 2026-10-14 for long video essays cut from recorded conversations.
Spec (JSON):
{
  "id": "piece-a-rough", "property": "jc", "voice": "Samantha",
  "sections": [
    {"card": "1. Before", "sub": "March to October 2025",
     "narration": "A year ago this looked different.",
     "items": [
        {"clip": "a01-before-jc"},                                   # rendered clip in <media root>/<property>/out/
        {"quote": "A line that exists only as audio ...", "who": "JC", "date": "May 8, 2026"}   # audio-only line: card + TTS
     ]}
  ],
  "close": {"card": "example.com", "sub": "", "narration": "..."}
}
Every card shows for the length of its narration plus a beat (min 2.5 s). Output: <media root>/<property>/out/<id>.mp4 (media.py)
and <id>.edl.md (the running order with timecodes, for JC's review notes). Scratch TTS via macOS `say`; JC's own read
replaces it by dropping a WAV per section into tmp/<id>/narration/<n>.wav before re-running.
Shorts (2026-10-31): "canvas": [1080, 1350] sets the frame (default 1920x1080), and a section with no "card" and no
"narration" emits no card, so a short is just its 4:5 parts back to back (render the parts with "end_card": false
except the last).
"""
import json, os, subprocess, sys, textwrap, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import media

os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ.get("PATH", "")
HERE = Path(__file__).resolve().parent
W, H, FPS = 1920, 1080, 24


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise SystemExit(f"FAILED: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


def dur(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(r.stdout.strip() or 0)


def font(brand, px, variation=None):
    f = ImageFont.truetype(str(media.path(brand["font"])), px)
    try:
        f.set_variation_by_name(variation or brand.get("font_variation", "Regular"))
    except Exception:
        pass
    return f


def wrap(draw, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= max_w:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def card_png(brand, path, title, sub="", quote=None, who="", date=""):
    paper = brand["colors"]["paper"]; ink = brand["colors"]["text"]; accent = brand["colors"]["accent"]
    im = Image.new("RGB", (W, H), paper); d = ImageDraw.Draw(im)
    if quote:
        f = font(brand, 56, "Regular"); lines = wrap(d, "“" + quote + "”", f, W - 360)
        lh = 74; y = (H - lh * len(lines)) // 2 - 40
        for ln in lines:
            d.text((180, y), ln, font=f, fill=ink); y += lh
        fs = font(brand, 36, "SemiBold")
        d.text((180, y + 30), f"{who}, {date}", font=fs, fill=accent)
    else:
        f = font(brand, 96, "SemiBold"); lines = wrap(d, title, f, W - 360)
        lh = 118; y = (H - lh * len(lines)) // 2 - (40 if sub else 0)
        for ln in lines:
            d.text((180, y), ln, font=f, fill=ink); y += lh
        if sub:
            d.text((180, y + 18), sub, font=font(brand, 40, "Regular"), fill=accent)
    im.save(path)


def tts(text, voice, wav):
    aiff = str(wav) + ".aiff"
    run(["say", "-v", voice, "-r", "165", "-o", aiff, text])
    run(["ffmpeg", "-y", "-v", "error", "-i", aiff, "-ar", "48000", "-ac", "2", str(wav)])
    os.remove(aiff)


def card_mp4(png, wav, out, min_s=2.5, tail=0.7):
    d = (dur(wav) + tail) if wav and Path(wav).exists() else min_s
    d = max(d, min_s)
    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", str(png)]
    if wav and Path(wav).exists():
        cmd += ["-i", str(wav), "-filter_complex", f"[1:a]apad[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v", "-map", "1:a"]
    cmd += ["-t", f"{d:.2f}", "-r", str(FPS), "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", str(out)]
    run(cmd)
    return d


def main():
    global W, H
    spec = json.load(open(sys.argv[1]))
    W, H = spec.get("canvas", [W, H])
    prop = spec.get("property", "jc"); brand = json.load(open(HERE / "brand" / f"{prop}.json"))
    base = media.dirs(prop); out_dir = base["out"]; tmp = base["tmp"] / spec["id"]
    (tmp / "narration").mkdir(parents=True, exist_ok=True)
    voice = spec.get("voice", "Samantha")
    parts, edl, t = [], [], 0.0
    n = 0

    def add(path, label):
        nonlocal t
        d = dur(path); edl.append((t, d, label)); parts.append(path); t += d

    def narr_wav(key, text):
        wav = tmp / "narration" / f"{key}.wav"
        if text and not wav.exists():
            tts(text, voice, wav)
        return wav if text else None

    sections = list(spec.get("sections", []))
    if spec.get("open"):
        sections.insert(0, dict(spec["open"], items=[]))
    if spec.get("close"):
        sections.append(dict(spec["close"], items=[]))
    for si, sec in enumerate(sections):
        key = f"{si:02d}"
        if sec.get("card") or sec.get("narration"):
            png = tmp / f"card-{key}.png"; card_png(brand, png, sec.get("card", ""), sec.get("sub", ""))
            wav = narr_wav(key, sec.get("narration", ""))
            mp4 = tmp / f"card-{key}.mp4"; card_mp4(png, wav, mp4)
            add(mp4, f"CARD {sec.get('card','')} | {sec.get('narration','')[:80]}")
        for ii, it in enumerate(sec.get("items", [])):
            if "clip" in it:
                p = out_dir / f"{it['clip']}.mp4"
                if not p.exists():
                    print(f"MISSING clip {it['clip']}, skipped"); continue
                add(p, f"CLIP {it['clip']}")
            elif "quote" in it:
                qk = f"{key}-q{ii}"; qpng = tmp / f"quote-{qk}.png"
                card_png(brand, qpng, "", quote=it["quote"], who=it.get("who", "JC"), date=it.get("date", ""))
                qwav = narr_wav(qk, it["quote"]) if it.get("read", True) else None
                qmp4 = tmp / f"quote-{qk}.mp4"; card_mp4(qpng, qwav, qmp4, min_s=max(3.0, 0.3 * len(it["quote"].split())))
                add(qmp4, f"QUOTE {it.get('who','JC')} {it.get('date','')} | {it['quote'][:80]}")
    # concat with full re-encode so mixed sources never mismatch
    inputs = []
    for p in parts:
        inputs += ["-i", str(p)]
    fc = "".join(f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={FPS},format=yuv420p[v{i}];"
                 f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{i}];" for i in range(len(parts)))
    fc += "".join(f"[v{i}][a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=1[v][a]"
    out = out_dir / f"{spec['id']}.mp4"
    run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    with open(out_dir / f"{spec['id']}.edl.md", "w") as f:
        f.write(f"# {spec['id']} running order ({t/60:.1f} min)\n\n")
        for t0, d, label in edl:
            f.write(f"- {int(t0//60):02d}:{int(t0%60):02d} ({d:.0f}s) {label}\n")
    print(f"wrote {out} ({t/60:.1f} min), EDL beside it")


if __name__ == "__main__":
    main()
