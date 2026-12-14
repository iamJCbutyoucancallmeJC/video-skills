#!/usr/bin/env python3
"""piece.py: one command from a written cut to a finished, captioned day, for a piece assembled from several clips (2026-11-18).

Why it exists. shorts.py cuts one talking take. day.py joins clips that are already the video. Everything in between
(his voice memo over muted picture, a move over a page, a card on a span) was built by hand each day with throwaway
ffmpeg scripts: Days 6, 8, 9, 10, 15 and 19 each have their own, and Day 19's lived in a temp folder, so no day
followed a discrete set of steps. Now the cut is a small
file of beats, kept beside the master, and a round of his notes is an edit to that file and the same command again.

  python3 piece.py CUT.json              build it: every beat, the join, captions, the sheet, the timeline
  python3 piece.py CUT.json --plan       print the beats and their lengths; render nothing
  python3 piece.py CUT.json --phone      also make the phone copy (phone.py) and print its path
  python3 piece.py --example             print a cut file to start from

The cut file (JSON). Times are seconds in the source. "sources" gives short names to files; a path may start with ~.
{
 "day": 19, "slug": "one-point", "suffix": "v6",            name: day-19-one-point-v6.mp4 in the month's project folder
 "bumper": "acetate", "url": "example.com",                 JC's answer to the bumper ask; required, never a default
 "fit": "crop",                                              crop (fill the frame) or pad (paper bars); default crop
 "size": "9x16",                                             the canvas; default 9x16 (before 11/19 day.py guessed it from
                                                               the first clip, so a cut opening on a webcam call came out 16x9)
 "fixes": {"ffmpeg": "FFmpeg"},                              caption corrections, remembered (caption.py --fix)
 "sources": {"walk": "~/Downloads/IMG_5702.MOV", "memo": "~/.../New Recording 41.m4a", "notes": "~/.../notes.pdf"},
 "beats": [
  {"name": "arrival", "clip": ["walk", 0.5, 1.7]},           picture and its own sound, in sync
  {"name": "intro", "voice": ["memo", 0.5, 9.1],              his voice from one file ...
   "picture": [["desk", 4, 4.2], ["drive", 0]]},               ... over muted picture: [source, start, length]; one entry
                                                               may leave the length off and takes what is left of the voice.
                                                               [source, start, end, "slow"] stretches that span to fill instead.
                                                               A source that is an image is held as a still.
  {"name": "the example", "voice": ["talk", 193.28, 218.6],
   "page": {"file": "notes", "page": 6,                       a move over a page of a PDF (or an image), under the voice
            "keys": [[0, 851, 1100, 1700], [6, 420, 640, 800]]}},   [second, centre x, centre y, width] in page pixels at 200 dpi
  {"name": "the proof", "voice": ["memo", 43.75, 56.3], "picture": [["lab", 8, 4.2], ["room", 225]],
   "card": {"text": "Alternating Series Test", "sub": "the proof", "from": 10.4, "y": 1150}}     or {"png": "card.png", ...}
 ]
}
"card" works on any beat ("from"/"to" in the beat's own seconds; "to" defaults to the beat's end). "silent": true on a
clip beat drops its sound (a slot he records against).

What it writes. Built beats go to <project>/src/<name>-beat-NN.mp4 (never a temp folder: the master's record points at
them), and a beat whose lines and sources have not changed is kept, so a round of notes re-renders only what changed. Plain clip beats are handed to day.py as FILE:A-B, so its cut-edge check measures them against the source.
day.py then levels, joins, closes on the bumper, burns captions (caption.py) and writes the sheet. The cut file is
copied to <name>.cut.json beside the master. Last, the numbered timeline JC answers against ("0:14", "line 6").
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import media

FF = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FP = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
W, H, FPS = 1080, 1920, 30
PROJECT = "thirty-videos-2026-11"
DEFAULT_URL = os.environ.get("SHORTS_URL", "example.com")   # the bumper's URL when the cut file names none
STILL = (".png", ".jpg", ".jpeg", ".heic", ".webp")

EXAMPLE = {
 "day": 19, "slug": "one-point", "suffix": "v6", "bumper": "acetate", "url": "example.com", "fit": "crop",
 "fixes": {"ffmpeg": "FFmpeg"},
 "sources": {"walk": "~/Downloads/IMG_5702.MOV", "talk": "~/Downloads/IMG_5710.MOV", "memo": "~/Downloads/memo.m4a",
             "desk": "~/Downloads/IMG_5699.MOV", "notes": "~/Downloads/notes.pdf"},
 "beats": [
  {"name": "intro", "voice": ["memo", 0.5, 9.1], "picture": [["desk", 4]]},
  {"name": "arrival", "clip": ["walk", 0.5, 1.7]},
  {"name": "the example", "voice": ["talk", 193.28, 218.6], "page": {"file": "notes", "page": 6, "keys": [[0, 851, 1100, 1700], [6, 420, 640, 800]]}},
  {"name": "thanks", "clip": ["talk", 231.65, 232.95], "card": {"text": "Thank you", "from": 0.2, "y": 1150}},
 ],
}


def die(msg): raise SystemExit(f"piece: {msg}")


def ff(args): subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def dur(f):
    return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                capture_output=True, text=True, check=True).stdout.strip())


def has_audio(f):
    return bool(subprocess.run([FP, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(f)],
                               capture_output=True, text=True).stdout.strip())


class Cut:
    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        try: self.c = json.loads(self.path.read_text())
        except ValueError as e: die(f"{self.path.name} is not valid JSON ({e})")
        c = self.c
        for k in ("day", "bumper", "beats"):
            if k not in c: die(f"the cut file needs \"{k}\"" + (" (JC's answer to the bumper ask: paper, lightgray, blue, acetate or none)" if k == "bumper" else ""))
        self.fit = c.get("fit", "crop")
        self.name = f"day-{int(c['day']):02d}" + (f"-{c['slug']}" if c.get("slug") else "") + (f"-{c['suffix']}" if c.get("suffix") else "")
        if c.get("out"):
            self.out = Path(c["out"]).expanduser().resolve(); self.proj = self.out.parent
        else:
            self.proj = media.prop_dir("jc") / "projects" / PROJECT; self.out = self.proj / f"{self.name}.mp4"
        self.src_dir = self.proj / "src"

    def src(self, key):
        p = self.c.get("sources", {}).get(key, key)
        p = Path(p).expanduser()
        if not p.is_absolute(): p = self.path.parent / p
        if not p.is_file(): die(f"source \"{key}\" not found at {p}")
        return p

    def vf(self):
        if self.fit == "pad":
            return f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0xf8f7f4,fps={FPS},format=yuv420p,setsar=1"
        return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p,setsar=1"

    # ---- one beat
    def length(self, b):
        span = b.get("voice") or b.get("clip")
        if not span or len(span) != 3: die(f"beat \"{b.get('name', '?')}\" needs \"clip\": [source, start, end] or \"voice\": [source, start, end]")
        if span[2] <= span[1]: die(f"beat \"{b.get('name', '?')}\": the span ends before it starts")
        return float(span[2]) - float(span[1])

    def plain(self, b):
        return "clip" in b and not b.get("card") and not b.get("silent") and not b.get("bleep")

    def picture(self, b, L, work):
        """Video only, exactly L seconds, for a voice beat: muted clips and stills in order, or a move over a page."""
        v = work / "v.mp4"
        if b.get("page"): return self.pan(b["page"], L, v)
        pics = b.get("picture")
        if not pics: die(f"beat \"{b.get('name', '?')}\" has a voice and no \"picture\" or \"page\" to put under it")
        fixed = sum(float(p[2]) for p in pics if len(p) == 3)
        open_ = [p for p in pics if len(p) != 3]
        if len(open_) > 1: die(f"beat \"{b.get('name', '?')}\": only one picture entry may be left open or slow")
        rest = L - fixed
        if open_ and rest <= 0.2: die(f"beat \"{b.get('name', '?')}\": the timed pictures already fill the voice ({fixed:.1f} s of {L:.1f} s)")
        if not open_ and fixed < L - 0.05: die(f"beat \"{b.get('name', '?')}\": the pictures run {fixed:.1f} s under a {L:.1f} s voice; leave one entry's length off")
        ins, fc = [], ""
        for n, p in enumerate(pics):
            f = self.src(p[0]); start = float(p[1]) if len(p) > 1 else 0.0
            slow = len(p) == 4 and p[3] == "slow"
            want = float(p[2]) if len(p) == 3 else rest
            if f.suffix.lower() in STILL:
                ins += ["-loop", "1", "-t", f"{want:.3f}", "-i", f]; fc += f"[{n}:v]{self.vf()},setpts=PTS-STARTPTS[v{n}];"
            elif slow:
                take = float(p[2]) - start
                if take <= 0: die(f"beat \"{b.get('name', '?')}\": a slow picture is [source, start, end, \"slow\"]")
                ins += ["-ss", f"{start:.3f}", "-t", f"{take:.3f}", "-i", f]
                fc += f"[{n}:v]{self.vf()},setpts={want / take:.5f}*(PTS-STARTPTS)[v{n}];"
            else:
                left = dur(f) - start
                if left < want - 0.05: die(f"beat \"{b.get('name', '?')}\": {f.name} has {left:.1f} s after {start:g} s; {want:.1f} s are needed")
                ins += ["-ss", f"{start:.3f}", "-t", f"{want:.3f}", "-i", f]; fc += f"[{n}:v]{self.vf()},setpts=PTS-STARTPTS[v{n}];"
        fc += "".join(f"[v{n}]" for n in range(len(pics))) + f"concat=n={len(pics)}:v=1:a=0,fps={FPS}[v]"
        ff([*ins, "-filter_complex", fc, "-map", "[v]", "-t", f"{L:.3f}", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p", v])
        return v

    def pan(self, pg, L, v):
        """A move over a page: keys are [second, centre x, centre y, width] in page pixels (a PDF page is drawn at 200 dpi)."""
        from PIL import Image
        f = self.src(pg["file"])
        if f.suffix.lower() == ".pdf":
            n = int(pg.get("page", 1)); png = self.src_dir / f"{f.stem}-p{n}.png"
            if not png.exists() or png.stat().st_mtime_ns < f.stat().st_mtime_ns:   # a changed PDF re-extracts its page
                pp = shutil.which("pdftoppm") or "/opt/homebrew/bin/pdftoppm"
                subprocess.run([pp, "-r", "200", "-png", "-f", str(n), "-l", str(n), "-singlefile", str(f), str(png.with_suffix(""))], check=True)
            f = png
        page = Image.open(f).convert("RGB"); pw, ph = page.size
        keys = pg.get("keys") or [[0, pw / 2, ph / 2, pw], [L, pw / 2, ph / 2, pw * 0.94]]
        keys = sorted([float(x) for x in k] for k in keys)
        pad = int(max(pw, ph)); bg = page.getpixel((pw - 20, ph // 2))
        canvas = Image.new("RGB", (pw + 2 * pad, ph + 2 * pad), bg); canvas.paste(page, (pad, pad))
        ease = lambda u: u * u * (3 - 2 * u)
        def at(t):
            if t <= keys[0][0]: return keys[0][1:]
            for (t0, *a), (t1, *z) in zip(keys, keys[1:]):
                if t0 <= t <= t1:
                    u = ease((t - t0) / (t1 - t0)) if t1 > t0 else 0
                    return [x + (y - x) * u for x, y in zip(a, z)]
            return keys[-1][1:]
        p = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                              "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p", str(v)], stdin=subprocess.PIPE)
        for i in range(int(round(L * FPS))):
            cx, cy, w = at(i / FPS); h = w * H / W
            box = (int(cx - w / 2 + pad), int(cy - h / 2 + pad), int(cx + w / 2 + pad), int(cy + h / 2 + pad))
            p.stdin.write(canvas.crop(box).resize((W, H), Image.LANCZOS).tobytes())
        p.stdin.close()
        if p.wait(): die("the page move could not be encoded")
        return v

    def card_png(self, card, work):
        if card.get("png"): return self.src(card["png"])
        if not card.get("text"): die("a card needs \"text\" or \"png\"")
        import shorts
        png = work / "card.png"
        shorts.text_card(shorts.brand("jc"), W, H, card["text"], card.get("sub", ""), png, top=int(card.get("y", 1150)), size=card.get("size"))
        return png

    def build(self, k, b):
        """One built beat: <project>/src/<name>-beat-NN.mp4, picture at the canvas size with its sound. Returns the path."""
        L = self.length(b); out = self.src_dir / f"{self.name}-beat-{k + 1:02d}.mp4"
        # A beat that has not changed since the last build is kept: a round of notes re-renders only what the notes touch.
        keys = source_keys(b)
        stamp = hashlib.sha1(json.dumps([b, self.fit, [(str(self.src(x)), self.src(x).stat().st_mtime_ns) for x in keys]], sort_keys=True).encode()).hexdigest()
        mark = out.with_suffix(".key")
        if out.exists() and mark.exists() and mark.read_text() == stamp: self.kept = True; return out
        self.kept = False; mark.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory(prefix="piece-") as td:
            work = Path(td)
            if "voice" in b:
                v = self.picture(b, L, work); asrc, a0 = self.src(b["voice"][0]), float(b["voice"][1])
                if not has_audio(asrc): die(f"beat \"{b.get('name', '?')}\": {asrc.name} has no sound to use as the voice")
                ins = ["-i", v, "-ss", f"{a0:.3f}", "-t", f"{L:.3f}", "-i", asrc]; vlab, amap = "[0:v]", ["-map", "1:a"]
            else:
                csrc, a0 = self.src(b["clip"][0]), float(b["clip"][1])
                ins = ["-ss", f"{a0:.3f}", "-t", f"{L:.3f}", "-i", csrc]; vlab = "[0:v]"
                amap = ["-map", "0:a"] if has_audio(csrc) and not b.get("silent") else ["-an"]
            # 2026-11-19 (Day 20): the Opal tick. day.py repairs the spans it cuts from a source, but a beat built
            # here reached day.py as its own short file, too short for the tick to be found, so it went out ticking. The
            # repair now runs on the source's own timeline before the beat is built. "detick": "force" on a beat repairs
            # a short source the finder cannot judge (the 16 s Day 5 intro); "detick": false leaves it alone.
            if amap != ["-an"] and b.get("detick", True) is not False:
                asrc = self.src((b.get("voice") or b.get("clip"))[0])
                try:
                    import detick
                    fixed = detick.piece(asrc, a0, a0 + L, dur(asrc), work, tag=f"b{k + 1}")
                    if not fixed and b.get("detick") == "force":
                        m0 = max(0.0, a0 - detick.MARGIN); x = detick.read(asrc, m0, min(dur(asrc), a0 + L + detick.MARGIN))
                        y, _, _ = detick.repair_long(x, detick.scan(x)[0]); wav = work / f"detick-b{k + 1}.wav"; detick.write(wav, y)
                        fixed = (wav, a0 - m0, f"piece: tick repair forced on {asrc.name}")
                    if fixed:
                        wav, at, line = fixed; print(f"beat {k + 1:>2} {line.replace('day: ', '')}")
                        n = ins.count("-i"); ins += ["-ss", f"{at:.3f}", "-t", f"{L:.3f}", "-i", wav]; amap = ["-map", f"{n}:a"]
                except Exception as e: print(f"beat {k + 1:>2} tick check skipped ({type(e).__name__}: {e})")
            fc = f"{vlab}{self.vf()},setpts=PTS-STARTPTS[b]"; last = "[b]"
            card = b.get("card")
            if card:
                png = self.card_png(card, work); n = ins.count("-i")
                c0 = float(card.get("from", 0)); c1 = float(card.get("to", L))
                ins += ["-loop", "1", "-t", f"{L:.3f}", "-i", png]
                y = 0 if not card.get("png") else int(card.get("y", 0))
                fc += (f";[{n}:v]format=rgba,fade=in:st={c0:.2f}:d=0.3:alpha=1[c];"
                       f"[b][c]overlay=0:{y}:enable='between(t,{c0:.2f},{c1:.2f})'[o]"); last = "[o]"
            if b.get("bleep") and amap != ["-an"]:
                # 2026-11-19 (Day 20, JC: "let's bleep"): a 1 kHz tone over each [start, end] (source seconds), the word
                # itself silenced under it. The caption is a "fixes" entry in the cut file (e.g. "word": "&*##*#").
                ai = amap[1].split(":")[0]
                win = "+".join(f"between(t,{float(x) - a0:.3f},{float(y) - a0:.3f})" for x, y in b["bleep"])
                fc += (f";[{ai}:a]asetpts=PTS-STARTPTS,aresample=48000,volume=0:enable='{win}'[am];"
                       f"sine=frequency=1000:sample_rate=48000:duration={L:.3f},volume=0.18,volume=0:enable='not({win})'[tone];"
                       f"[am][tone]amix=inputs=2:normalize=0:duration=first[ab]")
                amap = ["-map", "[ab]"]
            ff([*ins, "-filter_complex", fc, "-map", last, *amap, "-t", f"{L:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out])
        mark.write_text(stamp)
        return out


def source_keys(b):
    """Every source name a beat reads: the clip or voice, its pictures, its page file, and an external card image."""
    card = b.get("card") or {}
    return [(b.get("clip") or b.get("voice"))[0]] + [p[0] for p in b.get("picture", [])] + ([b["page"]["file"]] if b.get("page") else []) + ([card["png"]] if card.get("png") else [])


def timeline(cut, lengths):
    """The numbered list he answers against: start time and the first words of each beat (from the burned captions)."""
    words = []
    try: words = json.loads(cut.out.with_name(cut.out.stem + ".captions.json").read_text()).get("words", [])
    except (OSError, ValueError, AttributeError): pass
    t = 0.0; rows = []
    for k, (b, L) in enumerate(zip(cut.c["beats"], lengths)):
        said = " ".join(w["w"] for w in words if isinstance(w, dict) and "w" in w and "t0" in w and t - 0.05 <= w["t0"] < t + L - 0.05)
        said = (said[:58].rsplit(" ", 1)[0] + " ...") if len(said) > 58 else said
        kind = "voice over a page" if b.get("page") else "voice over picture" if "voice" in b else "to camera" + (" + card" if b.get("card") else "")
        rows.append(f"{k + 1:>2}. {int(t // 60)}:{t % 60:04.1f}  {b.get('name', ''):<16} {kind:<19} {said}")
        t += L
    return rows, t


def main():
    a = argparse.ArgumentParser(description="A piece assembled from several clips, from a written cut to a captioned day.")
    a.add_argument("cut", nargs="?"); a.add_argument("--plan", action="store_true"); a.add_argument("--phone", action="store_true")
    a.add_argument("--example", action="store_true")
    a = a.parse_args()
    if a.example: print(json.dumps(EXAMPLE, indent=1)); return
    if not a.cut: die("give the cut file (python3 piece.py --example prints one to start from)")
    cut = Cut(a.cut); beats = cut.c["beats"]
    lengths = [cut.length(b) for b in beats]
    for b in beats:   # every source is found before anything renders
        for key in source_keys(b): cut.src(key)
    if a.plan:
        rows, total = timeline(cut, lengths)
        print("\n".join(rows)); print(f"{len(beats)} beats, {total:.1f} s before the bumper -> {cut.out}"); return
    cut.src_dir.mkdir(parents=True, exist_ok=True)
    args = []
    for k, b in enumerate(beats):
        # 2026-11-19: clip times typed from a transcript land inside words (whisper's edges run early). Snap each clip
        # edge into silence the way shorts.py does (cutedge, within 0.4 s), plain or carded, so the first cut he sees has
        # no clipped word. "snap": false in the cut file, or on one beat, keeps the typed times.
        if "clip" in b and b.get("snap", cut.c.get("snap", True)):
            f = cut.src(b["clip"][0]); s0, s1 = float(b["clip"][1]), float(b["clip"][2])
            try:
                import cutedge
                (r,), rep = cutedge.snap_ranges(str(f), [], [(s0, s1)])
                if abs(r[0] - s0) > 0.004 or abs(r[1] - s1) > 0.004:
                    print(f"beat {k + 1:>2} snapped {s0:.2f}-{s1:.2f} -> {r[0]:.2f}-{r[1]:.2f} ({rep[0][3]}/{rep[-1][3]})")
                b["clip"] = [b["clip"][0], round(r[0], 3), round(r[1], 3)] + list(b["clip"][3:])
                lengths[k] = r[1] - r[0]   # the timeline he answers against uses the snapped length
            except Exception as e: print(f"beat {k + 1:>2} not snapped ({type(e).__name__}: {e})")
    for k, b in enumerate(beats):
        if cut.plain(b):
            f = cut.src(b["clip"][0]); args.append(f"{f}:{float(b['clip'][1]):.3f}-{float(b['clip'][2]):.3f}")
        else:
            f = cut.build(k, b); args.append(str(f)); print(f"beat {k + 1:>2} {'kept ' if cut.kept else 'built'}: {f.name} ({lengths[k]:.1f} s)")
    cmd = ["python3", str(HERE / "day.py"), str(int(cut.c["day"])), *args, "--bumper", cut.c["bumper"], "--url", cut.c.get("url", DEFAULT_URL),
           "--fit", cut.fit, "--size", cut.c.get("size", "9x16"), "--sheet", "--no-captions", "piece.py captions it next"]
    if cut.c.get("out"): cmd += ["--out", str(cut.out)]
    else: cmd += (["--slug", cut.c["slug"]] if cut.c.get("slug") else []) + (["--suffix", cut.c["suffix"]] if cut.c.get("suffix") else [])
    subprocess.run(cmd, check=True)
    if cut.c.get("captions", True) is False:
        subprocess.run(["python3", str(HERE / "caption.py"), str(cut.out), "--off", cut.c.get("captions_off", "the cut file says no captions")], check=True)
    else:
        cap = ["python3", str(HERE / "caption.py"), str(cut.out), "--fresh"]
        for h, s in (cut.c.get("fixes") or {}).items(): cap += ["--fix", f"{h}={s}"]
        if cut.c.get("caption_bottom"): cap += ["--bottom", str(cut.c["caption_bottom"])]
        subprocess.run(cap, check=True)
    keep = cut.out.with_name(cut.out.stem + ".cut.json")
    if keep != cut.path: shutil.copy2(cut.path, keep)
    rows, total = timeline(cut, lengths)
    print(f"\n{cut.out.name}: {dur(cut.out):.1f} s with the bumper\n" + "\n".join(rows))
    print(f"the cut is kept at {keep}; a note from him is an edit there and this command again")
    if a.phone: subprocess.run(["python3", str(HERE / "phone.py"), str(cut.out)], check=True)


if __name__ == "__main__":
    main()
