#!/usr/bin/env python3
"""caption.py: captions on a finished file, for a cut that was joined rather than rendered (2026-11-18).

Why it exists. shorts.py captions a clip it renders from one source. day.py joins clips and a voiceover into a day and
has never captioned anything, so every assembled piece (several takes, a memo over picture, a page pan) reached JC with
no captions unless a session remembered to hand-build them. Captioning a joined file is now one discrete step.

What it does. Listens to the file as it will be heard (whisper small, then align.py for word times measured from the
audio), drops the fillers the brand drops, applies the brand's word fixes and this file's own, and burns the same
caption block shorts.py draws (brand/jc.json "caption"), stopping before the bumper. The picture without captions is
kept at src/<name>.clean.mp4, so a second run never burns captions over captions, and the heard words are kept at
<name>.captions.json so a wrong word is fixed without listening again.

  python3 caption.py FILE                         caption FILE in place (the clean picture moves to src/)
  python3 caption.py FILE --fix "nettle fly=Netlify" --fix "cloud code=Claude Code"
                                                  correct what whisper misheard; fixes are remembered for this file
  python3 caption.py FILE --fresh                 listen again (after a re-cut under the same name day.py resets this itself)
  python3 caption.py FILE --bottom 420            lift the block (px from the bottom edge) off a card or a face
  python3 caption.py FILE --off "no speech, music only"
                                                  record that this file carries no captions on purpose, and why
  python3 caption.py FILE --text                  print the caption text with times, burn nothing (read it against the audio)
  python3 caption.py --state FILE                 one line: captioned | off (reason) | carried by its clips | NONE

The file's manifest (<name>.json, written by day.py) gets "captions": [phrases] and "captioned_by": "caption.py";
gate.py check 8 reads them.
"""
import argparse, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FF = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FP = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
BUMPER_S = 3.5   # bumper/README.md: the same 3.5 s every time


def manifest_path(f): return Path(f).with_suffix(".json")


def manifest(f):
    try: return json.loads(manifest_path(f).read_text())
    except (OSError, ValueError): return {}


def state(f):
    """(kind, detail) for a finished file: 'captioned', 'off', 'clips' (its rendered clips carry their own), or 'none'."""
    f = Path(f); m = manifest(f)
    if m.get("captioned_by") == "caption.py" and m.get("captions"): return "captioned", f"{len(m['captions'])} phrases"
    if m.get("captions_off"): return "off", m["captions_off"]
    if m.get("captions") and not m.get("inputs"): return "clips", "a rendered clip with its own captions"
    try:
        import gate
        carried = [pc["path"].stem for pc in gate.pieces_of(f) if (pc["manifest"] or {}).get("captions")]
        total = len(gate.pieces_of(f))
    except Exception:
        carried, total = [], 0
    if carried and len(carried) == total: return "clips", f"all {total} clips carry captions"
    if carried: return "none", f"only {len(carried)} of {total} clips carry captions ({', '.join(carried[:4])})"
    return "none", "no captions on this file or on anything behind it"


def duration(f):
    return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                capture_output=True, text=True, check=True).stdout.strip())


def size(f):
    w, h = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(f)],
                          capture_output=True, text=True, check=True).stdout.strip().split(",")[:2]
    return int(w), int(h)


def listen(src, work, model):
    """Words as heard in the finished file: whisper, then align.py. Returns [{t0, t1, w}]."""
    import warnings; warnings.filterwarnings("ignore")
    import whisper
    wav = work / "a.wav"
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
    print(f"whisper {model}, word timestamps ...")
    r = whisper.load_model(model).transcribe(str(wav), word_timestamps=True, language="en", fp16=False)
    wj = work / "w.whisper.json"; json.dump(r, open(wj, "w")); use = wj
    try:
        import align
        al = work / "w.aligned.json"; align.align(wav, wj, al, quiet=True); use = al
    except SystemExit as e: print(f"align skipped ({e}); captions ride whisper's word times")
    except Exception as e: print(f"align skipped ({type(e).__name__}: {e}); captions ride whisper's word times")
    j = json.load(open(use))
    return [{"t0": round(float(w["start"]), 3), "t1": round(float(w["end"]), 3), "w": w["word"].strip()}
            for s in j["segments"] for w in s.get("words", []) if w["word"].strip()]


def key(w): return re.sub(r"[^a-z0-9']", "", w.lower())


def fixed(words, brand_fixes, own):
    """Brand word_fixes (regex, one or two words) and this file's own fixes ({"normalised word[ word]": "Replacement"})."""
    ws = [dict(w) for w in words]
    pats = [(re.compile(p, re.I), r) for p, r in brand_fixes]
    for k in range(len(ws) - 1):
        pair = ws[k]["w"] + " " + ws[k + 1]["w"]
        for pat, rep in pats:
            if " " in pat.pattern and pat.search(pair):
                new = pat.sub(rep, pair).split(" ", 1); ws[k]["w"] = new[0]; ws[k + 1]["w"] = new[1] if len(new) > 1 else ""
        kk = key(ws[k]["w"]) + " " + key(ws[k + 1]["w"])
        if kk in own:
            tail = re.search(r"[.,?!;:]*$", ws[k + 1]["w"]).group()
            new = own[kk].split(" ", 1); ws[k]["w"] = new[0]
            ws[k + 1]["w"] = (new[1] + ("" if re.search(r"[.,?!;:]$", new[1]) else tail)) if len(new) > 1 else ""
            if len(new) == 1 and tail and not re.search(r"[.,?!;:]$", ws[k]["w"]): ws[k]["w"] += tail
    ws = [w for w in ws if w["w"]]
    for w in ws:
        t = w["w"]
        for pat, rep in pats:
            if " " not in pat.pattern: t = pat.sub(rep, t)
        rep = own.get(key(t))
        if rep is not None and not re.search(r"[.,?!;:]$", rep): rep += re.search(r"[.,?!;:]*$", t).group()
        w["w"] = rep if rep is not None else t
    return [w for w in ws if w["w"]]


def main():
    a = argparse.ArgumentParser(description="Captions on a finished, joined file.")
    a.add_argument("file", nargs="?"); a.add_argument("--state", metavar="FILE")
    a.add_argument("--property", default="jc"); a.add_argument("--model", default="small")
    a.add_argument("--fix", action="append", default=[], metavar="heard=Shown")
    a.add_argument("--fresh", action="store_true"); a.add_argument("--bottom", type=int)
    a.add_argument("--until", type=float, help="stop captions at this second (default: the start of the bumper)")
    a.add_argument("--off", metavar="REASON"); a.add_argument("--text", action="store_true")
    a = a.parse_args()
    if a.state:
        kind, detail = state(a.state); print(f"{'NONE' if kind == 'none' else kind}: {detail}"); sys.exit(1 if kind == "none" else 0)
    if not a.file: raise SystemExit("caption: give the file")
    f = Path(a.file).expanduser().resolve()
    if not f.is_file(): raise SystemExit(f"caption: {f} not found")
    m = manifest(f)
    if a.off:
        m.pop("captions", None); m.pop("captioned_by", None); m["captions_off"] = a.off
        manifest_path(f).write_text(json.dumps(m, indent=1) + "\n"); print(f"recorded: no captions on {f.name} ({a.off})"); return

    sys.path.insert(0, str(HERE)); import shorts
    b = shorts.brand(a.property); cap = dict(b["caption"])
    if a.bottom is not None: cap["bottom_margin_px"] = a.bottom

    srcdir = f.parent / "src"; srcdir.mkdir(exist_ok=True)
    clean = srcdir / f"{f.stem}.clean.mp4"; store = f.with_name(f.stem + ".captions.json")
    burned = m.get("captioned_by") == "caption.py" and clean.exists()
    if not burned:   # first pass, or day.py wrote a new cut under this name (its manifest carries no caption keys)
        if not a.text: shutil.copy2(f, clean)
        if store.exists() and store.stat().st_mtime < f.stat().st_mtime: a.fresh = True   # the words are from an older cut
    pic = clean if (burned or not a.text) else f
    try: prev = json.loads(store.read_text()) if store.exists() else {}
    except ValueError: prev = {}
    own = dict(prev.get("fixes", {}))                      # corrections outlive a re-listen
    saved = {} if a.fresh else prev
    for fx in a.fix:
        if "=" not in fx: raise SystemExit(f"caption: --fix wants heard=Shown, got {fx!r}")
        h, s = fx.split("=", 1); own[" ".join(key(x) for x in h.split())] = s.strip()

    with tempfile.TemporaryDirectory(prefix="caption-") as td:
        work = Path(td)
        words = saved.get("words") or listen(pic, work, a.model)
        total = duration(pic)
        until = a.until if a.until is not None else (total - BUMPER_S if m.get("bumper", "none") != "none" else total)
        store.write_text(json.dumps({"file": f.name, "until": round(until, 2), "fixes": own, "words": words}, indent=0) + "\n")
        shown = [{"t0": w["t0"], "t1": w["t1"], "w": w["w"], "n": key(w["w"])} for w in fixed(words, b.get("word_fixes", []), own) if w["t0"] < until - 0.05]
        W, H = size(pic)
        phrases = shorts.phrase_words(b, W, cap, shown)
        lines = [" ".join(w["w"] for w in ph) for ph in phrases]
        if a.text:
            for ph, ln in zip(phrases, lines): print(f"{ph[0]['t0']:6.2f}  {ln}")
            print(f"{len(lines)} phrases, {sum(len(p) for p in phrases)} words, captions end {until:.1f} s of {total:.1f} s"); return
        if not phrases: raise SystemExit("caption: no words heard. If that is right, record it: caption.py FILE --off \"why\"")
        inputs = ["-i", str(pic)]; chain = []; idx = 1
        for pi, ph in enumerate(phrases):
            texts = [w["w"] for w in ph]
            nxt = phrases[pi + 1][0]["t0"] if pi + 1 < len(phrases) else float("inf")
            for k, w in enumerate(ph):
                png = work / f"cap{pi:03d}_{k}.png"; shorts.caption_png(b, W, H, cap, texts, k, png)
                t0 = w["t0"] if k else ph[0]["t0"]
                t1 = ph[k + 1]["t0"] if k + 1 < len(ph) else min(ph[-1]["t1"] + 0.25, nxt - 0.02, until)
                if t1 <= t0: continue
                inputs += ["-i", str(png)]; chain.append((idx, t0, t1)); idx += 1
        # One ffmpeg call per BATCH caption images (2026-11-25): a 5-minute piece has 800+ word images, and one
        # filtergraph with that many png inputs fails ("Resource temporarily unavailable"). Each pass reads the last one;
        # passes before the final are near-lossless (crf 10) so the picture is encoded at crf 18 once in effect.
        BATCH = 300
        pngs = inputs[2:][1::2]
        groups = [chain[k:k + BATCH] for k in range(0, len(chain), BATCH)]
        src = pic; tmp = f.with_name(f.stem + ".captioning.mp4")
        for g, group in enumerate(groups):
            last = g == len(groups) - 1
            ins = ["-i", str(src)]; fc = ""; prev = "[0:v]"
            for j, (i, t0, t1) in enumerate(group):
                ins += ["-i", pngs[i - 1]]
                fc += f"{prev}[{j + 1}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1:.3f})'[v{j}];"; prev = f"[v{j}]"
            out = tmp if last else work / f"pass{g}.mp4"
            r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y"] + ins + ["-filter_complex", fc.rstrip(";"), "-map", prev, "-map", "0:a?",
                                "-c:v", "libx264", "-preset", "medium", "-crf", "18" if last else "10", "-pix_fmt", "yuv420p", "-c:a", "copy",
                                "-map_chapters", "-1", "-movflags", "+faststart", str(out)], capture_output=True, text=True)
            if r.returncode:
                tmp.unlink(missing_ok=True)
                raise SystemExit(f"caption: ffmpeg failed ({r.returncode}) on pass {g + 1} of {len(groups)}; {f.name} is untouched. {r.stderr.strip()[-600:]}")
            src = out
        tmp.replace(f)
    m["captions"] = lines; m["captioned_by"] = "caption.py"; m.pop("captions_off", None)
    manifest_path(f).write_text(json.dumps(m, indent=1) + "\n")
    print(f"captioned {f} ({len(lines)} phrases, to {until:.1f} s of {total:.1f} s); clean picture at {clean}")
    print(f"read it against the audio: python3 caption.py {f.name} --text   (fix a word: --fix \"heard=Shown\")")


if __name__ == "__main__":
    main()
