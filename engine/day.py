#!/usr/bin/env python3
"""day.py: one command from a phone clip to a finished Thirty Videos day (November 2026).

Built 2026-11-01 for the daily path. JC shoots the clip; this does the grunt work: keeps the original, trims the head and tail if asked, fits the frame to
the nearest canvas (9:16, 4:5, 16:9), sets loudness to -16 LUFS, closes on the projector bumper (bumper.py) and writes
the day to <media root>/jc/projects/thirty-videos-2026-11/, where video-ledger.py already looks. Long-form cuts stay
with shorts.py; this is the path for a clip that is already the video, and for a day joined from several takes.
Since 2026-11-18 the joined file is captioned here too (caption.py), unless its clips already carry captions.

  python3 day.py 2 ~/Downloads/IMG_1234.MOV --bumper paper --slug log-flashcard
  python3 day.py 6 ~/Downloads/IMG_1240.MOV ~/Movies/shorts/club/out/club-s1-idea-printer.mp4 --bumper none --slug guest
                         several files play in order (a lead-in, then the moment); each may carry its own span as
                         FILE:A-B, and each is levelled on its own so a phone voice and a call recording match
  [--trim 1.2-58.0]      keep only this span of a single source, in seconds (either side may be empty: "1.2-" or "-58")
  [--size 9x16|4x5|16x9] the canvas; default: the nearest one to the clip's own shape
  [--fit pad|crop]       pad (default) scales each piece to fit inside the canvas and pads with paper; crop scales it to
                         cover the canvas and crops the middle (a 9:16 phone clip into the 4:5 master, JC's call 11/1)
  [--url example.com]    the bumper's URL (default: $SHORTS_URL, else example.com)
  [--suffix S]           append -S to the day's name (`--size 4x5 --suffix 4x5` writes day-NN-slug-4x5.mp4 beside the
                         9:16 master, JC's call 11/1: both shapes every day, 9:16 for the Shorts channels, 4:5 for LinkedIn)
  [--out FILE]           write somewhere else (a test); the originals are not copied
  [--sheet]              also a four-frame strip beside the output
  [--no-detick]          the Opal camera's own microphone ticks 3.75 times a second and the levelling here lifts it
                         (JC heard it 11/19). Every voiced span is checked on its source's own timeline and repaired
                         when the tick is there (detick.py); a source without it is never touched. This turns that off.
  [--no-captions "why"]  captions are burned by default (caption.py, 2026-11-18: a joined cut used to reach JC bare);
                         this leaves them off and puts the reason on the file's record. A join whose clips all carry
                         their own captions (shorts.py renders) is left alone. Fix a misheard word afterwards with
                         python3 caption.py FILE --fix "heard=Shown"
  [--post --title T --caption C [--category 27|22] [--channels ...] [--draft] [--cover COVER.jpg]]
      channels default from the piece's subject: the math lane to YouTube + TikTok, everything else
      YouTube only (JC 2026-11-03). Instagram is highlights, always by hand.
                         then hand the 9:16 day to post.py: Blob upload, one Buffer post each to YouTube and TikTok
                         (JC's Buffer). Without --draft it publishes now, so only on JC's yes.
                         The gate runs first (gate.py, 2026-11-10): checks 1 to 12 on the joined file, then JC's three
                         reads at the console; a fail or a no stops before anything is uploaded. --no-gate "reason"
                         posts anyway and puts the reason on the record.

--bumper is required on purpose: the version is JC's answer to the bumper ask (bumper/README.md), never a default.
"none" leaves the bumper off (a piece that already ends on one, like a club cut). Sources are copied, never moved,
except those already under the media root; a second run of the same day overwrites the day's mp4 and keeps the first
copy of each source.
"""
import argparse, json, re, shutil, subprocess, tempfile, time
from pathlib import Path
import media, bumper, post

FF = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FP = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
PROJECT = "thirty-videos-2026-11"
CANVAS = {"9x16": (1080, 1920), "4x5": (1080, 1350), "16x9": (1920, 1080)}


def probe(f):
    j = json.loads(subprocess.run([FP, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(f)],
                                  capture_output=True, text=True, check=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    w, h = int(v["width"]), int(v["height"])
    rot = int((v.get("tags") or {}).get("rotate", 0) or next((d.get("rotation", 0) for d in v.get("side_data_list", []) if "rotation" in d), 0))
    if abs(rot) in (90, 270): w, h = h, w   # phone portrait clips are often stored landscape plus a rotation
    has_audio = any(s["codec_type"] == "audio" for s in j["streams"])
    dur = float(v.get("duration") or j["format"]["duration"])   # the picture's length; a render's audio may run longer
    return w, h, dur, has_audio


FADE = 0.03   # de-click at each piece's edges (was 0.15 until 2026-11-06; see the join loop)


def edge_check(pieces):
    """Warn when a voiced piece starts or ends inside a word: the join cannot fix that, the cut can (shorts.py snaps
    its own cuts; a hand-typed FILE:A-B span or a phone clip's --trim is checked only here). cutedge.py has the measure."""
    try:
        import cutedge
    except ImportError:
        return
    for k, (src, w, h, t0, t1, has_audio) in enumerate(pieces):
        if not has_audio: continue
        env = cutedge.Env(src, t0, t1 + 0.05)
        if not env.ok: continue
        for t, side, what in ((t0, "in", "starts"), (t1, "out", "ends")):
            kind, rel = env.kind(t, side)
            if kind in cutedge.BAD:
                print(f"WARNING day: piece {k + 1} ({src.name}) {what} inside a word at {t:.2f} s ({rel:.0f} dB under the voice): "
                      f"the word is heard cut {'in' if side == 'in' else 'off'}. Move the span{' or re-render the clip' if src.parent.name == 'out' else ''}.")


def nearest(w, h):
    return min(CANVAS, key=lambda k: abs(CANVAS[k][0] / CANVAS[k][1] - w / h))


def _subject_of(n, slug=""):
    """The day's subject tag from data/routes.json, which is where every piece records one.
    Decides the channels (post.channels_for). Nothing found -> None -> YouTube only, the safe
    side of JC's 11/3 ruling."""
    try:
        routes = json.loads((Path(__file__).resolve().parent / "data" / "routes.json").read_text())
    except (OSError, ValueError):
        return None
    want = f"jc:day-{int(n):02d}-"
    best = None
    for k, v in routes.items():
        if not k.startswith(want) or not isinstance(v, dict):
            continue
        if v.get("status") in ("dropped", "superseded"):
            continue
        if slug and slug in k:
            return v.get("subject")
        if v.get("subject") and best is None:
            best = v.get("subject")
    return best


def main():
    a = argparse.ArgumentParser(description="A phone clip to a finished Thirty Videos day, closed on the bumper.")
    a.add_argument("n", type=int, help="day number, 1 to 30"); a.add_argument("files", nargs="+", help="FILE or FILE:A-B, in play order")
    a.add_argument("--face", default=None, help="the bumper URL in a sub-identity's face (a key of bumper.FACES, ~/.config/shorts/faces.json)")
    a.add_argument("--bumper", required=True, help="paper | lightgray | blue | acetate | none (JC's answer to the ask)")
    a.add_argument("--url", default=bumper.DEFAULT_URL); a.add_argument("--slug", default="")
    a.add_argument("--trim", default=""); a.add_argument("--size", choices=list(CANVAS)); a.add_argument("--out")
    a.add_argument("--fit", choices=["pad", "crop"], default="pad", help="pad (default) or crop each piece to the canvas")
    a.add_argument("--suffix", default="", help="append -SUFFIX to the output name (a second shape of the same day)")
    a.add_argument("--sheet", action="store_true")
    a.add_argument("--no-detick", action="store_true", help="leave the camera-tick repair off (detick.py)")
    a.add_argument("--no-captions", metavar="REASON", dest="no_captions", help="leave captions off; the reason goes on the record")
    a.add_argument("--post", action="store_true",
                   help="post the result through post.py (channels from the subject: see --channels)")
    a.add_argument("--subject", help="override the subject tag that picks the channels (calc -> +TikTok)")
    a.add_argument("--title", default=""); a.add_argument("--caption", default="")
    a.add_argument("--category", default="22", help="27 Education (class videos) or 22 People and Blogs")
    a.add_argument("--draft", action="store_true", help="with --post: Buffer drafts only, nothing publishes")
    a.add_argument("--channels", default=None,
                   help="with --post: override the channel rule. Default comes from the piece's subject "
                        "(post.channels_for): the math lane goes to YouTube and TikTok, everything else to "
                        "YouTube only (JC 2026-11-03). Instagram is highlights only and always by hand.")
    a.add_argument("--cover", help="with --post: the YouTube cover, set through yt_write.py")
    a.add_argument("--no-gate", metavar="REASON", help="with --post: post without a gate pass; the reason goes on the record")
    a = a.parse_args()
    if a.post and not (a.title and a.caption): raise SystemExit("day: --post needs --title and --caption")

    if a.trim and len(a.files) > 1: raise SystemExit("day: --trim is for one file; give each file its span as FILE:A-B")
    pieces = []
    for f in a.files:
        m = re.fullmatch(r"(.+):([\d.]*-[\d.]*)", f)
        path, span = (m.group(1), m.group(2)) if m else (f, a.trim)
        src = Path(path).expanduser()
        if not src.is_file(): raise SystemExit(f"day: {src} not found")
        w, h, dur, has_audio = probe(src)
        t0, _, t1 = span.partition("-")
        t0 = float(t0) if t0 else 0.0; t1 = float(t1) if t1 else dur
        if not 0 <= t0 < t1 <= dur + 0.05: raise SystemExit(f"day: span {span} is outside {src.name} (0 to {dur:.1f} s)")
        pieces.append((src, w, h, t0, t1, has_audio))
    size = a.size or nearest(pieces[0][1], pieces[0][2]); cw, ch = CANVAS[size]

    name = f"day-{a.n:02d}" + (f"-{a.slug}" if a.slug else "") + (f"-{a.suffix}" if a.suffix else "")
    if a.out:
        out = Path(a.out).expanduser().absolute(); out.parent.mkdir(parents=True, exist_ok=True)
    else:
        proj = media.prop_dir("jc") / "projects" / PROJECT
        (proj / "src").mkdir(parents=True, exist_ok=True)
        for k, (src, *_) in enumerate(pieces):
            if src.resolve().is_relative_to(media.root().resolve()): continue   # already filed
            keep = proj / "src" / f"{name}{'' if k == 0 else f'-{k + 1}'}{src.suffix.lower()}"
            if not keep.exists(): shutil.copy2(src, keep)
        out = proj / f"{name}.mp4"

    # Each piece: fit inside the canvas and pad with paper (or cover it and crop the middle), 30 fps; audio to 48k stereo at -16 LUFS.
    if a.fit == "crop":
        vf = f"scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},fps=30,format=yuv420p,setsar=1"
    else:
        vf = (f"scale={cw}:{ch}:force_original_aspect_ratio=decrease,pad={cw}:{ch}:(ow-iw)/2:(oh-ih)/2:color=0xf8f7f4,"
              f"fps=30,format=yuv420p,setsar=1")
    edge_check(pieces)
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-y"]; fc = []; i = 0; labels = []
    tickdir = tempfile.mkdtemp(prefix="day-detick-"); deticked = []
    for k, (src, w, h, t0, t1, has_audio) in enumerate(pieces):
        # The span is cut in the filter graph by length, not with an input -to. An input -to stops the audio by
        # timestamp, and a render whose audio stamps run ahead of its sample count (a concat join, AAC priming) lost
        # its last 45 to 90 ms to it: the Day 6 v4 join replaced the end of "make." and "type." with apad silence
        # (measured 2026-11-06: -14 dB of voice in the piece, -119 dB in the day). -ss before -i is still exact.
        cmd += (["-ss", f"{t0:.3f}"] if t0 > 0 else []) + ["-i", str(src)]; vi = i; i += 1
        d = t1 - t0
        if has_audio:
            ai = f"{vi}:a"
            fixed = None
            if not a.no_detick:
                try:
                    import detick
                    fixed = detick.piece(src, t0, t1, probe(src)[2], tickdir, tag=str(k))
                except Exception as e:      # the repair is a nicety: a day still renders without it, and says so
                    print(f"day: tick check skipped on {src.name} ({type(e).__name__}: {e})")
            if fixed:
                wav, at, line = fixed
                if src.name not in deticked: print(line)
                deticked.append(src.name)
                cmd += ["-ss", f"{at:.3f}", "-i", str(wav)]; ai = f"{i}:a"; i += 1
        else:
            cmd += ["-f", "lavfi", "-t", f"{d:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]; ai = f"{i}:a"; i += 1
        # loudnorm on pure silence gives NaN. A voiced piece's audio is trimmed to its picture (a Riverside render's audio
        # can run a few hundred ms past the last frame and would play under the next card) and gets a 30 ms fade at
        # both ends: a de-click only. It was 150 ms (reviewer, 2026-11-02, so a piece cut mid-word would not step in or
        # out at full level); 150 ms of fade over a piece that ends 20 ms after its last word takes that word's last
        # syllable with it, which is what JC heard on Day 6. A piece that starts or ends inside a word is now a
        # warning (edge_check, above) to fix at the cut, not something to fade over.
        # loudnorm's lookahead delays its output by about 47 ms, and atrim measures from the incoming timestamps, so
        # without the asetpts/apad pair each piece's audio comes out ~1.4 frames SHORT of its picture. concat then
        # advances each stream by its own length and the audio runs steadily ahead: -0.6 s by the twelfth join on the
        # 11/4 campus day, which is what JC heard at the end. asetpts=N/SR/TB rebuilds the stamps from the sample
        # count, apad supplies the missing tail, atrim cuts to the picture's length exactly. Verified 2026-11-04:
        # 21.353 s -> 21.400 s on a 21.400 s picture, and the measured join drift goes to zero.
        level = (f"asetpts=N/SR/TB,atrim=end_sample={round(d * 48000)},"
                 f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,asetpts=N/SR/TB,apad,atrim=duration={d:.3f},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:st=0:d={FADE},afade=t=out:st={max(d - FADE, 0):.3f}:d={FADE}") if has_audio else "anull"
        fc.append(f"[{vi}:v]trim=duration={d:.3f},setpts=PTS-STARTPTS,{vf}[v{k}];[{ai}]aresample=48000,aformat=channel_layouts=stereo,{level}[a{k}]")
        labels.append(f"[v{k}][a{k}]")
    if a.bumper != "none":
        b = bumper.render(a.bumper, a.url, size, face=a.face); k = len(pieces)
        cmd += ["-i", str(b)]
        fc.append(f"[{i}:v]fps=30,format=yuv420p,setsar=1[v{k}];[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{k}]")
        labels.append(f"[v{k}][a{k}]")
    fc.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=1[v][a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k", "-map_chapters", "-1", "-movflags", "+faststart", str(out)]   # no chapters: a Zoom source's "Sharing Stopped" chapter rode into Day 6 as a text track and TikTok refused the file (11/6)
    subprocess.run(cmd, check=True)
    shutil.rmtree(tickdir, ignore_errors=True)

    # Declare what went in, the way an assemble.py essay spec does. video-ledger.py reads "inputs" and stops
    # counting each joined beat as a finished piece of its own: before this, Day 2's seven rendered beats showed
    # up in the weekly report as seven pieces that had gone nowhere (2026-11-04).
    manifest = out.with_suffix(".json")
    manifest.write_text(json.dumps({
        "piece": out.stem, "built": time.strftime("%Y-%m-%d"), "size": size, "fit": a.fit,
        "bumper": a.bumper, "url": a.url, "deticked": sorted(set(deticked)), "duration": round(sum(t1 - t0 for _, _, _, t0, t1, _ in pieces) + (0 if a.bumper == "none" else 3.5), 2),
        "inputs": [media.rel(src) if src.resolve().is_relative_to(media.root().resolve()) else str(src) for src, *_ in pieces],
        "spans": [[round(t0, 3), round(t1, 3)] for _, _, _, t0, t1, _ in pieces],   # gate.py: which part of each input plays
    }, indent=1) + "\n")

    # Captions, before anyone sees it. A failure here never loses the render: it is said loudly.
    capper = str(Path(__file__).with_name("caption.py"))
    try:
        import caption
        if a.no_captions:
            subprocess.run(["python3", capper, str(out), "--off", a.no_captions], check=True)
        elif caption.state(out)[0] == "none" and any(p[5] for p in pieces):
            subprocess.run(["python3", capper, str(out)], check=True)
        kind, detail = caption.state(out)
        print(f"captions: {'NONE' if kind == 'none' else kind} ({detail})")
        if kind == "none": print(f"WARNING day: this file has NO CAPTIONS. Run python3 caption.py '{out}' before it goes to JC.")
    except (Exception, SystemExit) as e:
        print(f"WARNING day: captions were not burned ({type(e).__name__}: {e}). Run python3 caption.py '{out}' before it goes to JC.")

    ow, oh, odur, _ = probe(out)
    print(f"wrote {out} ({odur:.1f} s, {ow}x{oh}, {size}, {a.fit}, bumper {a.bumper}{'' if a.bumper == 'none' else ' ' + a.url})")
    if a.sheet:
        png = out.with_name(out.stem + "-sheet.png")
        # Four frames at 2, 33, 66 and 97 percent of the runtime, picked by decoded time in one pass (the first frame at or
        # after each mark). Read the strip knowing each 4:5 tile is 270x338: a clip that is mostly one color can fill two tiles.
        marks = [odur * f for f in (0.02, 0.33, 0.66, 0.97)]
        sel = "+".join(f"(lt(prev_t,{t:.3f})*gte(t,{t:.3f}))" for t in marks)
        subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(out), "-vf",
                        f"select='{sel}',scale=270:-1,tile=4x1", "-fps_mode", "passthrough", "-frames:v", "1", str(png)], check=True)
        print(f"sheet {png}")
    if a.post:
        if size != "9x16": raise SystemExit(f"day: --post is for the 9:16 master; this is {size}")
        subj = a.subject or _subject_of(a.n, a.slug)
        chans = tuple(a.channels.split(",")) if a.channels else post.channels_for(subj)
        if not a.channels:
            print(f"channels from subject {subj or '(none)'}: {', '.join(chans)}")
        if not a.no_gate:   # the one-command day is the gate plus the post
            import gate
            g = gate.run(out, day=a.n, title=a.title, caption=a.caption, cover=a.cover)
            if g["fails"]: raise SystemExit(f"day: the gate failed {g['fails']} check(s); nothing was posted. Fix and re-run, or --no-gate \"reason\".")
            if not g.get("approval") and not gate.read_console(out): raise SystemExit("day: not approved; nothing was posted.")
        post.post(out, a.title, a.caption, a.category, chans, draft=a.draft, cover=a.cover, no_gate=a.no_gate)
    if not a.out:
        print(f"log it once posted: python3 video-ledger.py route jc:{name} --to \"<where>\" --url <link>")


if __name__ == "__main__":
    main()
