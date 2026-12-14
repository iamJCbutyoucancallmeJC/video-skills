#!/usr/bin/env python3
"""gate.py: the one check between a rendered file and a post (2026-11-10).

Five defect classes
shipped in week 1 and every one was found after the post, when a posted video cannot be replaced. The gate moves the
finding to before the post, where a fix is a re-render.

The pass has two stages (JC's ruling, 11/10: approval locks the file):
  1. measured: checks 1 to 12 below, on the exact file that will post. Its sha256 is recorded.
  2. approved: JC looks and says yes, on the review page or at the console. The approval carries the same sha256, so a
     file that changes by one byte after his yes is no longer approved.
post.py and yt_write.py --upload refuse a file with no gate.json, a sha256 that does not match, a fail, no approval, a
dropped file, words that differ from the approved ones, or a pass older than an hour. `--no-gate "reason"` on either
overrides and writes the reason into the gate.json, where video-ledger.py route picks it up as the route's evidence.
A warn never blocks. Approving posts nothing: it only records the approval the posting scripts ask for.

  python3 gate.py FILE [--day N] [--title T --caption C [--description D]] [--cover IMG] [--others] [--model base]
                              measure checks 1 to 12, print the table, write <out>.gate.json; exit 1 on any fail
                              title, caption and description default to day-NN-title.txt, day-NN-tiktok-caption.txt
                              and day-NN-description.txt beside the file (a client's piece, with no day: the files its
                              post package names); --others says a second voice or face is in it
  python3 gate.py FILE --read       measure, then ask JC the three reads at the console and record his yes
  python3 gate.py FILE --no-captions   skip the whisper pass (check 8 warns that it was skipped)
  python3 gate.py approve FILE [--by jc] [--via "said yes in session 09:12"]    record JC's yes given somewhere else
  python3 gate.py note FILE "text" [--at SECONDS]  |  gate.py drop FILE  |  gate.py status FILE
  python3 gate.py became FILE N "what note N turned into"   a practices rule, a check, a shots.json edit, or "one-off, no rule"
  python3 gate.py notes [--open] [--days 14]    every note on every measured file with what it became; --open lists only
                              the ones with nothing recorded and exits 1 if there are any
  python3 gate.py changed FILE "text"   one line on what is different in this version; shown above the player
  python3 gate.py serve [--port 8767] [--all]    the review page on 127.0.0.1: player, table, strip, words, three buttons

The checks:
   1 resolution  1080x1920 or 1080x1350; a short side under 1080 fails (Day 2's 720p upload copy)
   2 duration    over 3:00 warns, over 10:00 fails
   3 streams     one H.264 video and one AAC audio stream, faststart; anything else fails (Day 6's chapter track)
   4 loudness    within 1 LU of -16 LUFS, true peak under -1 dBTP
   5 sync        audio and video stream lengths within 40 ms (the pre-11/4 loudnorm drift, Days 2 and 3)
   6 size        under 256 MB; under 10 MB warns that it is probably a wrong export
   7 cutcheck    every cut edge of every rendered clip behind the file (the <out>.json manifest's inputs), measured by
                 cutedge.py; a piece with no manifest is measured at its own two edges, and one over 8 s warns that its inner joins
                 were not checked; CLIPPED (and v2 RUNON) fails unless the segment is marked meant
   8 captions    the rendered file transcribed by whisper and compared with the caption text of the clips behind it:
                 a missing run of three or more words fails, a run of two or more words played twice at a join fails
                 (the "and it. And it" echo), any caption word not in the audio is listed, a one-word swap warns
   9 title       non-empty, two sentences at most; the TikTok caption must not repeat the title's opening; the YouTube
                 description carries "Day N of 30" (or thirty) and a site URL
  10 cover       <stem>-cover.png or .jpg beside the master, 1080x1920, newer than the master
  11 ledger      the piece's row in data/routes.json has a subject and a day (a subject outside the twelve warns); a calc
                 piece has a math_check note; with --others the row carries consent. A piece for another property (a
                 client's, client:, 2026-12-07) is not a Thirty Videos day: it needs a row with a subject, and consent with --others

  12 package     the post package (package.py, 2026-11-11): three title candidates, the words per platform, three cover
                 frames with a pick, the built cover, and an adversary's SHIP for each platform on the file, words and
                 cover as they stand. Enforced from Day 13 and on any file with no day number from 11/12; a warn before
                 that, so a day already in flight on 11/11 is not stopped. JC, 11/11: "it should be built in."

Check 8 is `captions_check(file)`, callable on its own (shorts.py qc can use it): it returns a dict with result, detail,
transcript, missing, repeats, not_in_audio and swaps.
"""
import argparse, difflib, hashlib, html, importlib.util, json, re, shutil, subprocess, sys, time
from pathlib import Path
import media

HERE = Path(__file__).resolve().parent
FF = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FP = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
MAX_AGE_S = 3600            # a pass older than this is refused
LUFS, LUFS_TOL, PEAK_MAX = -16.0, 1.0, -1.0
SYNC_MAX = 0.040
SUBJECTS = ("calc", "claude-life", "mail", "consulting", "club", "sites", "plates", "walk", "practice", "archive", "home",
            "money")       # the twelve (clips.py SUBJECTS)
MATH = ("calc", "math", "school")
PACKAGE_FROM_DAY, PACKAGE_FROM_DATE = 13, "2026-11-12"   # check 12 fails from here on; before it, a missing package warns



def _sites():
    """The site domains a YouTube description may carry (check 9): SHORTS_SITES (comma separated), or one a line in
    ~/.config/shorts/sites.txt. With none configured only the manifest's own "url" counts."""
    import os
    raw = os.environ.get("SHORTS_SITES")
    if raw is None:
        p = Path.home() / ".config" / "shorts" / "sites.txt"
        raw = p.read_text() if p.is_file() else ""
    return tuple(s.strip() for s in re.split(r"[,\n]", raw) if s.strip() and not s.strip().startswith("#"))


SITES = _sites()
NAMES = ("resolution", "duration", "streams", "loudness", "sync", "size", "cutcheck", "captions", "title", "cover", "ledger", "package")
READS = ("The strip: face in frame, page legible at phone size, first frame not black, last frame the bumper?",
         "The title and the caption, read once aloud: two short sentences, the second a turn?",
         "One play at phone volume on the desktop speakers: no held word, no echo at a join?")


# ---------------------------------------------------------------- the record
def gate_path(f): return Path(f).with_suffix(".gate.json")


def sha256(f):
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def load(f):
    p = gate_path(f)
    try: return json.loads(p.read_text()) if p.is_file() else None
    except ValueError: return None


def save(f, g):
    g["line"] = line_of(g)
    gate_path(f).write_text(json.dumps(g, indent=1) + "\n")


def now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def line_of(g):
    """The one line of evidence: `gate pass 2026-11-07 09:12 sha256:ab12... checks 11/11 read jc`."""
    n = len(g.get("checks", [])); ok = sum(c["result"] != "fail" for c in g.get("checks", []))
    warns = sum(c["result"] == "warn" for c in g.get("checks", []))
    ap = g.get("approval")
    word = "DROPPED" if g.get("dropped") else "FAIL" if ok < n or not n else "pass" if ap else "measured, not approved"
    when = (ap or {}).get("time") or g.get("time", "")
    s = f"gate {word} {when[:16]} sha256:{g.get('sha256', '')[:12]} checks {ok}/{n}"
    if warns: s += f" ({warns} warn)"
    if ap: s += f" read {ap.get('by', '?')}"
    if g.get("package"): s += f"; {g['package']}"
    return s


def evidence(g):
    """What a route's evidence says about the gate: the pass line, or the override with its reason."""
    ov = (g.get("overrides") or [None])[-1]
    ap = g.get("approval")
    if ov and (not ap or ov["time"] >= ap["time"]):
        return f"gate OVERRIDDEN {ov['time'][:16]} by {ov.get('who', '?')}: {ov['reason']} (was: {line_of(g)})"
    return line_of(g)


# ---------------------------------------------------------------- measures
def probe(f):
    j = json.loads(subprocess.run([FP, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(f)],
                                  capture_output=True, text=True, check=True).stdout)
    return j["streams"], j["format"]


def disp_size(v):
    w, h = int(v["width"]), int(v["height"])
    rot = int((v.get("tags") or {}).get("rotate", 0) or next((d.get("rotation", 0) for d in v.get("side_data_list", []) if "rotation" in d), 0))
    return (h, w) if abs(rot) in (90, 270) else (w, h)


def faststart(f):
    """True when the moov atom sits before mdat, so a player can start before the whole file is down."""
    with open(f, "rb") as fh:
        pos = 0; size_total = Path(f).stat().st_size
        while pos + 8 <= size_total:
            fh.seek(pos); head = fh.read(16)
            if len(head) < 8: break
            size = int.from_bytes(head[:4], "big"); kind = head[4:8]
            if size == 1 and len(head) >= 16: size = int.from_bytes(head[8:16], "big")
            if kind == b"moov": return True
            if kind == b"mdat": return False
            if size < 8: break
            pos += size
    return False


def loudness(f):
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(f), "-vn", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    blocks = re.findall(r"\{[^{}]*\}", r.stderr)
    j = json.loads(blocks[-1]) if blocks else {}
    try: return float(j["input_i"]), float(j["input_tp"])
    except (KeyError, ValueError): return None, None


def manifest(f):
    p = Path(f).with_suffix(".json")
    try: return json.loads(p.read_text()) if p.is_file() else None
    except ValueError: return None


_CUTLISTS = {}


def source_of(prop, clip_id):
    """The source file a rendered clip was cut from: the cutlist that holds the clip id names the source."""
    if prop not in _CUTLISTS:
        idx = {}; d = HERE / "data" / prop
        for c in d.glob("*.cutlist.json"):
            try: cl = json.loads(c.read_text())
            except ValueError: continue
            for clip in cl.get("clips", []): idx[clip.get("id")] = cl.get("source") or c.name[:-len(".cutlist.json")]
        try: srcs = json.loads((d / "sources.json").read_text())
        except (OSError, ValueError): srcs = {}
        _CUTLISTS[prop] = (idx, srcs)
    idx, srcs = _CUTLISTS[prop]
    sid = idx.get(clip_id) or idx.get(clip_id.split("--")[0])
    row = srcs.get(sid) if sid else None
    return media.path(row["file"]) if row and row.get("file") else None


def pieces_of(f, depth=0):
    """The pieces behind a file, in play order: [{path, span, manifest}]. A day.py join lists its inputs; a join of joins
    is followed down. A file with no manifest, or a single rendered clip, is its own one piece."""
    m = manifest(f)
    if not m or not isinstance(m.get("inputs"), list) or depth > 3:
        return [{"path": Path(f), "span": None, "manifest": m}]
    out = []; spans = m.get("spans") or []
    for k, inp in enumerate(m["inputs"]):
        p = media.path(inp); sub = manifest(p)
        span = spans[k] if k < len(spans) else None
        if sub and isinstance(sub.get("inputs"), list): out += pieces_of(p, depth + 1)
        else: out.append({"path": p, "span": span, "manifest": sub})
    return out


def cut_edges(f):
    """Check 7. Returns (result, detail). Every cut edge of every rendered clip behind f against its source audio, the
    way shorts.py cutcheck measures it; a piece with no clip manifest at its own two edges."""
    import cutedge
    clipped, tight, measured, skipped, meant, joins = [], 0, 0, [], 0, []
    for pc in pieces_of(f):
        p, m = pc["path"], pc["manifest"]
        if m and isinstance(m.get("segments"), list) and m["segments"]:
            try: prop = media.rel(p).split("/")[0]
            except Exception: prop = "jc"
            src = source_of(prop, m.get("clip") or p.stem)
            if not src or not src.is_file():
                skipped.append(f"{p.stem} (source not on disk)"); continue
            segs = m["segments"]; groups = {}
            for i, r in enumerate(segs): groups.setdefault(r.get("seg", i), []).append(i)
            for idx in groups.values():
                first, last = segs[idx[0]], segs[idx[-1]]
                ci = idx[0] > 0 and abs(segs[idx[0] - 1]["t1"] - first["t0"]) < 0.02
                co = idx[-1] + 1 < len(segs) and abs(segs[idx[-1] + 1]["t0"] - last["t1"]) < 0.02
                for t, side, k, rel in cutedge.check_ranges(src, [(segs[i]["t0"], segs[i]["t1"]) for i in idx], cont_in=ci, cont_out=co,
                                                            horizons=[(segs[i].get("h_in"), segs[i].get("h_out")) for i in idx]):
                    measured += 1
                    own = next((segs[i] for i in idx if segs[i]["t0" if side == "in" else "t1"] == t), first)   # the range that owns this edge
                    if k in cutedge.BAD and own.get("meant"): meant += 1
                    elif k in cutedge.BAD: clipped.append(f"{p.stem} {side} {t:.2f} s ({k}, {rel:.0f} dB)")
                    elif k == "tight": tight += 1
            continue
        if not p.is_file():
            skipped.append(f"{p.name} (not on disk)"); continue
        try:
            streams, fmt = probe(p)
        except subprocess.CalledProcessError:
            skipped.append(f"{p.name} (unreadable)"); continue
        if not any(s["codec_type"] == "audio" for s in streams): continue
        a, b = pc["span"] or (0.0, float(fmt["duration"]))
        if b - a > 8.0:   # built outside shorts.py (Days 10 and 11): only its two ends can be measured
            joins.append(f"{p.name} ({b - a:.0f} s)")
        for t, side, lo, hi in ((a, "in", a, min(b, a + 10)), (b, "out", max(a, b - 10), b + 0.05)):
            env = cutedge.Env(p, lo, hi)
            if not env.ok: continue
            k, rel = env.kind(t, side); measured += 1
            if k in cutedge.BAD: clipped.append(f"{p.stem} {'starts' if side == 'in' else 'ends'} inside a word at {t:.2f} s ({rel:.0f} dB)")
            elif k == "tight": tight += 1
    d = f"{measured} edges measured, {len(clipped)} CLIPPED, {tight} tight" + (f", {meant} meant" if meant else "")
    if clipped: d += ": " + "; ".join(clipped[:8]) + (f"; and {len(clipped) - 8} more" if len(clipped) > 8 else "")
    if skipped: d += ". Not measured: " + ", ".join(skipped[:6]) + (f" and {len(skipped) - 6} more" if len(skipped) > 6 else "")
    if joins: d += ". Inner joins NOT checked (no shorts.py manifest, so the cuts inside are unknown; listen to every join): " + ", ".join(joins[:4])
    return ("fail" if clipped else "warn" if skipped or joins else "pass"), d


# ---------------------------------------------------------------- check 8: captions against the audio
def norm(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("’", "'").replace("'", ""))


def script_for(f):
    """The caption text behind a file: [(piece name, [words], partial)] in play order, or [] when no clip behind it
    carries captions. partial is True when day.py used only a span of the clip, so its head or tail is not expected."""
    out = []
    top = manifest(f)
    if top and top.get("captioned_by") == "caption.py" and top.get("captions"):   # burned on the joined file itself (caption.py)
        return [(Path(f).stem, norm(" ".join(top["captions"])), False)]
    for pc in pieces_of(f):
        m = pc["manifest"]
        if not m or not m.get("captions"): continue
        words = norm(" ".join(m["captions"]))
        partial = bool(pc["span"]) and (pc["span"][0] > 0.05 or pc["span"][1] < float(m.get("duration") or 0) - 0.3)
        if words: out.append((pc["path"].stem, words, partial))
    return out


def transcribe(f, model="base"):
    """Whisper on the rendered file, the engine's own call (shorts.py ingest). Returns [(word, start seconds)], text."""
    import warnings; warnings.filterwarnings("ignore")
    import whisper
    r = whisper.load_model(model).transcribe(str(f), word_timestamps=True, language="en", fp16=False)
    words = []
    for s in r["segments"]:
        for w in s.get("words", []):
            for tok in norm(w["word"]): words.append((tok, float(w["start"])))
    return words, " ".join(s["text"].strip() for s in r["segments"])


def find_repeats(T, S):
    """Runs of two or more words that play twice back to back in the audio and do not appear doubled in the script."""
    toks = [w for w, _ in T]; hits = []; used = set(); script = " " + " ".join(S) + " "
    for n in range(6, 1, -1):
        for i in range(len(toks) - 2 * n + 1):
            if toks[i:i + n] != toks[i + n:i + 2 * n] or used & set(range(i, i + 2 * n)): continue
            if len(set(toks[i:i + n])) == 1: continue                      # "no no no no": one word held, not a join echo
            if S and " " + " ".join(toks[i:i + 2 * n]) + " " in script: continue   # said twice on purpose and captioned so
            used |= set(range(i, i + 2 * n))
            hits.append({"words": " ".join(toks[i:i + n]), "at": round(T[i + n][1], 2)})
    return sorted(hits, key=lambda h: h["at"])


def captions_check(f, script=None, model="base", transcript=None):
    """Check 8, on its own. Transcribes the rendered file and compares it with the caption text of the clips behind it.
    script: [(piece, [words], partial)] to compare against (default: script_for(f)). transcript: ([(word, t)], text) to
    reuse a whisper pass. Returns {result, detail, transcript, missing, repeats, not_in_audio, swaps}."""
    f = Path(f)
    script = script_for(f) if script is None else script
    T, text = transcript or transcribe(f, model)
    S, owner = [], []
    for name, words, partial in script:
        S += words; owner += [(name, partial)] * len(words)
    res = {"transcript": text, "missing": [], "repeats": find_repeats(T, S), "not_in_audio": [], "swaps": [], "model": model}
    if not S:
        res["result"] = "warn"
        res["detail"] = "no script to compare (no cutlist captions behind this file)"
        if res["repeats"]: res["detail"] += "; heard twice in a row: " + "; ".join(f"\"{r['words']}\" at {r['at']} s" for r in res["repeats"])
        return res
    toks = [w for w, _ in T]; soft = []
    at = lambda j: round(T[min(j, len(T) - 1)][1], 2) if T else 0.0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, S, toks, autojunk=False).get_opcodes():
        if tag in ("equal", "insert"): continue
        a, b = S[i1:i2], toks[j1:j2]; name, partial = owner[i1]
        res["not_in_audio"] += [{"word": w, "piece": name} for w in a]
        if len(a) - len(b) >= 3:
            run = {"words": " ".join(a), "piece": name, "near": at(j1)}
            (soft if partial else res["missing"]).append(run)
        elif tag == "replace":
            res["swaps"].append({"caption": " ".join(a), "heard": " ".join(b), "piece": name, "at": at(j1)})
    bits = [f"{len(S)} caption words against {len(toks)} heard ({model})"]
    if res["missing"]: bits.append("MISSING from the audio: " + "; ".join(f"\"{m['words']}\" ({m['piece']}, near {m['near']} s)" for m in res["missing"][:5]))
    if res["repeats"]: bits.append("PLAYED TWICE: " + "; ".join(f"\"{r['words']}\" at {r['at']} s" for r in res["repeats"][:5]))
    if soft: bits.append("not heard, in a clip used in part: " + "; ".join(f"\"{m['words']}\"" for m in soft[:3]))
    if res["swaps"]: bits.append("swaps: " + "; ".join(f"\"{s['caption']}\" heard as \"{s['heard']}\" at {s['at']} s" for s in res["swaps"][:6])
                                 + (f" and {len(res['swaps']) - 6} more" if len(res["swaps"]) > 6 else ""))
    gone = [x["word"] for x in res["not_in_audio"]]
    if gone: bits.append(f"{len(gone)} caption word(s) not in the audio: " + " ".join(gone[:20]) + (" ..." if len(gone) > 20 else ""))
    res["result"] = "fail" if res["missing"] or res["repeats"] else "warn" if (soft or res["swaps"] or gone) else "pass"
    res["detail"] = ". ".join(bits)
    return res


# ---------------------------------------------------------------- words, cover, ledger
def day_of(f):
    m = re.match(r"day-(\d{2})-", Path(f).name)
    return int(m.group(1)) if m else None


def words_beside(f, day):
    """Title, TikTok caption and YouTube description from the day's text files beside the master, when they exist."""
    out = {}
    if day is None:
        # 2026-12-07: a client's piece never has a day number, so its words are the files its post package names
        # (<stem>-title.txt and the like); without this a bare gate run failed check 9 on every client piece.
        if not own_piece(f):
            try:
                import package; p = package.load(f)
                W = package.words(p) if p else {}
            except Exception: W = {}
            out = {k: W[k] for k in ("title", "caption", "description") if W.get(k)}
        return out
    d = Path(f).parent
    for key, name in (("title", f"day-{day:02d}-title.txt"), ("caption", f"day-{day:02d}-tiktok-caption.txt"),
                      ("description", f"day-{day:02d}-description.txt")):
        p = d / name
        if p.is_file(): out[key] = p.read_text().strip()
    return out


def title_check(title, caption, description, day, url):
    import post
    bad, warn = [], []
    if not title.strip(): bad.append("no title")
    else:
        n = len([s for s in re.split(r"(?<=[.!?])\s+", title.strip()) if s])
        if n > 2: bad.append(f"the title is {n} sentences, two at most")
        if len(title) > 100: bad.append(f"the title is {len(title)} characters, YouTube takes 100")
    if not caption.strip(): bad.append("no caption")
    elif title.strip() and post.repeats_title(title, caption):
        bad.append("the TikTok caption repeats the title's opening, and post.py leads the caption with the title, so TikTok would say it twice")
    desc = description or caption
    if day is None: warn.append("no day number, so the day line was not checked")
    # 31 since 2026-12-01: a 31-day month counts to 31.
    elif not re.search(rf"\bday\s+{day}\s+of\s+(30|31|thirty|thirty-one)\b", desc, re.I): bad.append(f"the YouTube description has no \"Day {day} of 30\" (or 31) line")
    sites = SITES + ((url,) if url else ())
    if not any(s.lower() in desc.lower() for s in sites): bad.append("the YouTube description has no site URL" + ("" if sites else " (no sites configured: set SHORTS_SITES or ~/.config/shorts/sites.txt)"))
    if bad: return "fail", "; ".join(bad)
    lead = "leads with the title" if title.lower().rstrip(".!?") in caption.lower() else "post.py will lead it with the title"
    d = f"\"{title}\"; TikTok caption {lead}; day line and site URL present"
    return ("warn", d + "; " + "; ".join(warn)) if warn else ("pass", d)


def cover_check(f, cover):
    f = Path(f)
    c = Path(cover).expanduser() if cover else next((p for e in ("png", "jpg", "jpeg") if (p := f.with_name(f"{f.stem}-cover.{e}")).is_file()), None)
    if not c or not c.is_file(): return "fail", f"no cover beside the master ({f.stem}-cover.png or .jpg)", None
    try:
        v = next(s for s in probe(c)[0] if s["codec_type"] == "video"); w, h = int(v["width"]), int(v["height"])
    except Exception:
        return "fail", f"{c.name} is not a readable image", str(c)
    bad = []
    if (w, h) != (1080, 1920): bad.append(f"{w}x{h}, not 1080x1920")
    if c.stat().st_mtime < f.stat().st_mtime: bad.append("older than the master, so it may show a frame that is no longer in the file")
    return ("fail", f"{c.name}: " + "; ".join(bad), str(c)) if bad else ("pass", f"{c.name}, 1080x1920, newer than the master", str(c))


def _ledger():
    spec = importlib.util.spec_from_file_location("video_ledger", HERE / "video-ledger.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def property_of(f):
    """The property a file belongs to: the first part of its stored path (jc, client, club); "" outside the media root."""
    try: return media.rel(f).split("/")[0]
    except Exception: return "jc"


def own_piece(f):
    """True for a piece on JC's own channels (jc:, or a file outside the media root), where the Thirty Videos rules hold."""
    return property_of(f) in ("jc", "")


def ledger_key(f):
    return f"{property_of(f)}:{_ledger().version_of(Path(f).stem)[0]}"


def ledger_row(f):
    try: routes = json.loads((HERE / "data" / "routes.json").read_text())
    except (OSError, ValueError): routes = {}
    k = ledger_key(f); return k, routes.get(k) or {}


def ledger_check(f, day, others):
    k, row = ledger_row(f); bad = []
    subj = row.get("subject")
    if not own_piece(f):
        # 2026-12-07: a piece for another property (a client's, client:) is not one of the Thirty Videos. It has no day
        # number and its subject is its own line, not one of the twelve, so this check failed every client short. What applies:
        # a row with a subject, and consent when a second voice or face is in the file.
        if not subj: bad.append("no subject")
        if others and not row.get("consent"): bad.append("a second voice or face is in the file and the row has no consent")
        if bad: return "fail", f"{k}: " + "; ".join(bad) + ". Set with video-ledger.py tag"
        s = subj if len(subj) <= 60 else subj[:57].rstrip() + "..."
        return "pass", (f"{k}: subject \"{s}\"" + (", consent on record" if others else "")
                        + "; not a Thirty Videos piece, so no day or subject of the twelve asked")
    if not subj: bad.append("no subject")
    odd = f"; subject \"{subj}\" is not one of the twelve in clips.py" if subj and subj not in SUBJECTS else ""
    if not row.get("day"): bad.append("no day")
    elif day is not None and int(row["day"]) != day: bad.append(f"the row says day {row['day']}, the file says day {day}")
    if subj in MATH and not row.get("math_check"): bad.append("a calc piece with no math_check note (the sympy pass)")
    if others and not row.get("consent"): bad.append("a second voice or face is in the file and the row has no consent")
    if bad: return "fail", f"{k}: " + "; ".join(bad) + odd + ". Set with video-ledger.py tag"
    return ("warn" if odd else "pass"), f"{k}: subject {subj}, day {row['day']}" + odd + (", math_check on record" if subj in MATH else "") + (", consent on record" if others else "")


# ---------------------------------------------------------------- the run
def run(f, day=None, title=None, caption=None, description=None, cover=None, others=False, model="base", captions=True, quiet=False):
    """Measure checks 1 to 12 on f, print the table, write <out>.gate.json. Returns the gate record."""
    f = Path(f).expanduser().absolute()
    if not f.is_file(): raise SystemExit(f"gate: {f} not found")
    day = day if day is not None else day_of(f)
    beside = words_beside(f, day)
    title = title if title is not None else beside.get("title", "")
    caption = caption if caption is not None else beside.get("caption", beside.get("description", ""))
    description = description if description is not None else beside.get("description", caption)
    m = manifest(f) or {}
    C = []
    def add(result, detail): C.append({"n": len(C) + 1, "name": NAMES[len(C)], "result": result, "detail": detail})

    streams, fmt = probe(f)
    vs = [s for s in streams if s["codec_type"] == "video"]; aus = [s for s in streams if s["codec_type"] == "audio"]
    w, h = disp_size(vs[0]) if vs else (0, 0)
    if (w, h) in ((1080, 1920), (1080, 1350)): add("pass", f"{w}x{h} ({'9:16' if h == 1920 else '4:5'})")
    elif min(w, h) < 1080: add("fail", f"{w}x{h}: the short side is under 1080 (a phone or upload copy, not the master)")
    else: add("warn", f"{w}x{h}: not 1080x1920 or 1080x1350")
    dur = float(fmt["duration"]); ms = f"{int(dur // 60)}:{dur % 60:04.1f}"
    add("fail" if dur > 600 else "warn" if dur > 180 else "pass",
        ms + (" (over 10:00)" if dur > 600 else " (over 3:00: past the Shorts cap and TikTok's own cut-off)" if dur > 180 else ""))
    bad = []
    if len(vs) != 1 or len(aus) != 1 or len(streams) != 2:
        bad.append("streams are " + ", ".join(f"{s['codec_type']}/{s.get('codec_name', '?')}" for s in streams) + ", not one video and one audio")
    if vs and vs[0].get("codec_name") != "h264": bad.append(f"video is {vs[0].get('codec_name')}, not H.264")
    if aus and aus[0].get("codec_name") != "aac": bad.append(f"audio is {aus[0].get('codec_name')}, not AAC")
    if not faststart(f): bad.append("not faststart (moov after mdat)")
    add("fail" if bad else "pass", "; ".join(bad) or "one H.264 video, one AAC audio, faststart")
    li, tp = loudness(f) if aus else (None, None)
    if li is None: add("fail", "loudness could not be measured (no audio stream, or silence)")
    else:
        bad = ([f"{li:.1f} LUFS is {abs(li - LUFS):.1f} LU off {LUFS:.0f}"] if abs(li - LUFS) > LUFS_TOL else []) + \
              ([f"true peak {tp:.1f} dBTP is over {PEAK_MAX:.0f}"] if tp >= PEAK_MAX else [])
        add("fail" if bad else "pass", "; ".join(bad) or f"{li:.1f} LUFS, true peak {tp:.1f} dBTP")
    if vs and aus and vs[0].get("duration") and aus[0].get("duration"):
        gap = float(aus[0]["duration"]) - float(vs[0]["duration"])
        add("fail" if abs(gap) > SYNC_MAX else "pass", f"audio {'longer' if gap >= 0 else 'shorter'} than picture by {abs(gap) * 1000:.0f} ms"
            + (" (limit 40 ms: the join drift)" if abs(gap) > SYNC_MAX else ""))
    else: add("fail", "stream lengths could not be read")
    mb = f.stat().st_size / 1048576
    add("fail" if mb >= 256 else "warn" if mb < 10 else "pass", f"{mb:.1f} MB" + (" (256 MB or more)" if mb >= 256 else " (under 10 MB: probably a wrong export)" if mb < 10 else ""))
    try: add(*cut_edges(f))
    except Exception as e: add("warn", f"cut edges could not be measured: {e}")
    cap = None
    if not captions: add("warn", "skipped (--no-captions): the rendered audio was not compared with the captions")
    elif not aus: add("warn", "no audio stream to transcribe")
    else:
        try:
            cap = captions_check(f, model=model)
            off = (manifest(f) or {}).get("captions_off")
            spoken = len(norm(cap.get("transcript") or ""))
            if "no script to compare" in cap["detail"] and spoken >= 12 and not off:
                # 2026-11-18: a joined cut with speech and no captions used to pass here with a warning (Day 19)
                cap["result"] = "fail"
                cap["detail"] = (f"NO CAPTIONS: {spoken} words are spoken and nothing behind this file carries captions. "
                                 "Run caption.py FILE, or caption.py FILE --off 'why'")
            elif off and "no script to compare" in cap["detail"]:
                cap["detail"] = f"no captions on purpose: {off}"
            add(cap["result"], cap["detail"])
        except Exception as e: add("warn", f"whisper could not run: {e}")
    add(*title_check(title, caption, description, day, m.get("url")))
    cr, cd, cover_file = cover_check(f, cover); add(cr, cd)
    add(*ledger_check(f, day, others))
    pkg = None   # check 12: the post package and the adversary's verdict (package.py)
    try:
        import package; pr, pd, pkg = package.check(f, title, caption, description, cover_file)
    except Exception as e: pr, pd = "fail", f"the package check could not run: {e}"
    enforced = day >= PACKAGE_FROM_DAY if day is not None else time.strftime("%Y-%m-%d") >= PACKAGE_FROM_DATE
    if pr == "fail" and not enforced: pr, pd = "warn", pd + f" (a warn only: enforced from Day {PACKAGE_FROM_DAY})"
    add(pr, pd)

    old = load(f) or {}
    g = {"file": f.name, "sha256": sha256(f), "time": now(), "epoch": int(time.time()), "day": day,
         "title": title, "caption": caption, "description": description, "cover": cover_file, "others": bool(others),
         "checks": C, "fails": sum(c["result"] == "fail" for c in C), "warns": sum(c["result"] == "warn" for c in C),
         "approval": None, "notes": old.get("notes", []), "overrides": old.get("overrides", [])}
    if old.get("changed") and old.get("sha256") == g["sha256"]: g["changed"] = old["changed"]   # the line describes one render
    if pkg: g["package"] = pkg
    if cap: g["captions"] = {k: cap[k] for k in ("transcript", "missing", "repeats", "not_in_audio", "swaps", "model")}
    ap = old.get("approval")   # a yes survives a re-measure only when nothing he approved has changed
    if ap and not g["fails"] and ap.get("sha256") == g["sha256"] and all(old.get(k) == g[k] for k in ("title", "caption", "description")):
        g["approval"] = ap
    if old.get("posted"): g["posted"] = old["posted"]
    save(f, g)
    if not quiet: print_table(f, g, cap)
    return g


def print_table(f, g, cap=None):
    print(f"gate  {g['file']}  sha256:{g['sha256'][:12]}  {g['time'][:16]}")
    print(f" {'#':>2}  {'check':<11} {'result':<6}  detail")
    for c in g["checks"]:
        print(f" {c['n']:>2}  {c['name']:<11} {c['result'].upper() if c['result'] == 'fail' else c['result']:<6}  {c['detail']}")
    if cap and not (cap.get("missing") or cap.get("swaps") or cap.get("not_in_audio")) and "no script" in cap.get("detail", ""):
        print(f"\ntranscript ({cap['model']}):\n{cap['transcript']}\n")
    print(f"{g['line']}  ->  {gate_path(f)}")
    if g["fails"]: print(f"{g['fails']} fail(s): fix and re-render, or post with --no-gate \"reason\".")
    elif not g.get("approval"): print("Measured. Not approved yet: gate.py serve (the page), or gate.py FILE --read.")


# ---------------------------------------------------------------- approval, notes, drop
def approve(f, by="jc", via="console"):
    """Record JC's yes. Refused when a check failed, the file is dropped, or the file is not the one that was measured."""
    f = Path(f).expanduser().absolute(); g = load(f)
    if not g: return False, "no gate.json: measure it first (gate.py FILE)"
    if g.get("dropped"): return False, "dropped; measure it again to bring it back"
    if g.get("fails"): return False, f"{g['fails']} check(s) failed: " + ", ".join(c["name"] for c in g["checks"] if c["result"] == "fail")
    if not f.is_file(): return False, "the file is gone"
    if sha256(f) != g["sha256"]: return False, "the file changed after it was measured; measure it again"
    g["approval"] = {"by": by, "via": via, "time": now(), "epoch": int(time.time()), "sha256": g["sha256"]}
    save(f, g); return True, g["line"]


def mmss(s):
    s = max(0.0, float(s)); return f"{int(s // 60)}:{int(s % 60):02d}"


def note(f, text, at=None):
    """Keep a note against the file. `at` is the second of the video the note is about (the review page sends it)."""
    f = Path(f).expanduser().absolute(); g = load(f)
    if not g: return False, "no gate.json"
    if not text.strip(): return False, "an empty note"
    n = {"time": now(), "text": text.strip()}
    try:
        if at is not None and float(at) >= 0: n["at"] = round(float(at), 1)
    except (TypeError, ValueError): pass
    g.setdefault("notes", []).append(n); save(f, g)
    return True, f"note {len(g['notes'])} kept" + (f" at {mmss(n['at'])}" if "at" in n else "")


def became(f, n, text):
    """Record what note n (1-based) turned into: a rule, a check, a shot-chart edit, or 'one-off, no rule'."""
    f = Path(f).expanduser().absolute(); g = load(f)
    if not g: return False, "no gate.json"
    notes = g.get("notes", [])
    if not 1 <= n <= len(notes): return False, f"no note {n}: this file has {len(notes)}"
    if not text.strip(): return False, "say what it became"
    notes[n - 1]["became"] = {"time": now(), "text": text.strip()}; save(f, g)
    return True, f"note {n} became: {text.strip()}"


def changed(f, text):
    f = Path(f).expanduser().absolute(); g = load(f)
    if not g: return False, "no gate.json"
    g["changed"] = text.strip(); save(f, g)
    return True, "kept"


def notes_report(open_only=False, days=14):
    """Every note on every measured file from the last `days` days, with what it became. Returns the number still open."""
    since = time.strftime("%Y-%m-%d", time.localtime(time.time() - days * 86400)); left = shown = 0
    for r in sorted(waiting(True), key=lambda r: r["gate"].get("epoch", 0)):
        rows = [(i, n) for i, n in enumerate(r["gate"].get("notes", []), 1) if n.get("time", "")[:10] >= since]
        left += sum(1 for _, n in rows if not n.get("became"))
        if open_only: rows = [(i, n) for i, n in rows if not n.get("became")]
        if not rows: continue
        print(r["file"]); shown += len(rows)
        for i, n in rows:
            at = f" at {mmss(n['at'])}" if "at" in n else ""
            print(f"  {i}. {n['time'][:16]}{at}  {n['text']}")
            print(f"       -> {n['became']['text']}" if n.get("became") else "       -> nothing recorded")
    if not shown: print("No open notes." if open_only else f"No notes in the last {days} days.")
    elif left: print(f"\n{left} note(s) with nothing recorded. gate.py became FILE N \"what it turned into\"")
    return left


def drop(f):
    f = Path(f).expanduser().absolute(); g = load(f)
    if not g: return False, "no gate.json"
    g["dropped"] = {"time": now()}; g["approval"] = None; save(f, g)
    return True, "dropped: off the page, and the posting scripts refuse it"


def mark_posted(f, where):
    g = load(f)
    if g: g["posted"] = {"time": now(), "where": where}; save(f, g)


def read_console(f, by="jc"):
    """The three reads as yes or no at the console. Only a person at a terminal can answer."""
    if not sys.stdin.isatty(): raise SystemExit("gate: --read asks JC at a terminal. From a session, use the page (gate.py serve) or gate.py approve FILE --via \"where he said yes\".")
    g = load(f)
    if g: print(f"\ntitle:   {g.get('title')}\ncaption: {g.get('caption')}\n")
    for q in READS:
        if input(f"{q} [y/N] ").strip().lower() not in ("y", "yes"): print("Not approved."); return False
    ok, text = approve(f, by=by, via="console read"); print(text); return ok


# ---------------------------------------------------------------- what the posting scripts ask
def verdict(f, title=None, caption=None, description=None):
    """(ok, text): may this file post? text is the pass line, or the reason it may not."""
    f = Path(f).expanduser().absolute(); g = load(f)
    if not g: return False, "no gate.json beside it (never measured)"
    if g.get("dropped"): return False, f"dropped on {g['dropped']['time'][:16]}"
    if sha256(f) != g.get("sha256"): return False, "the file changed after it was measured (sha256 does not match)"
    if g.get("fails"): return False, "failed " + ", ".join(c["name"] for c in g["checks"] if c["result"] == "fail")
    ap = g.get("approval")
    if not ap: return False, "measured but not approved (JC's read is not on record)"
    if ap.get("sha256") != g["sha256"]: return False, "the approval is for a different file (sha256 does not match)"
    age = time.time() - ap.get("epoch", 0)
    if age > MAX_AGE_S: return False, f"the pass is {age / 60:.0f} minutes old (limit {MAX_AGE_S // 60}); approve it again"
    for name, said in (("title", title), ("caption", caption), ("description", description)):
        if said is not None and g.get(name) and said.strip() != g[name].strip():
            return False, f"the {name} is not the one that was approved (\"{said.strip()[:50]}\" against \"{g[name].strip()[:50]}\")"
    return True, g["line"]


def clear(f, no_gate=None, who="post", **words):
    """Called by post.py and yt_write.py before anything leaves the machine. Returns the evidence line, or stops.
    no_gate is the reason given with --no-gate: the override is written into the gate.json so it reaches the route."""
    f = Path(f).expanduser().absolute()
    ok, text = verdict(f, **words)
    if ok: print(text); return text
    if no_gate is not None and no_gate.strip():
        g = load(f) or {"file": f.name, "sha256": sha256(f), "time": now(), "epoch": int(time.time()), "checks": [], "fails": 0,
                        "warns": 0, "approval": None, "notes": [], "overrides": []}
        g.setdefault("overrides", []).append({"time": now(), "who": who, "reason": no_gate.strip(), "refusal": text, "sha256": sha256(f)})
        save(f, g); ev = evidence(g); print(f"{who}: {ev}"); return ev
    raise SystemExit(f"{who}: refused, nothing was sent. {f.name}: {text}.\n  measure: python3 gate.py \"{f}\"\n  approve: python3 gate.py serve   "
                     f"(or gate.py FILE --read)\n  override, on the record: --no-gate \"reason\"")


# ---------------------------------------------------------------- the review page
def waiting(show_all=False):
    """Files with a gate.json, newest first. Posted and dropped ones are left out unless show_all."""
    try: routes = json.loads((HERE / "data" / "routes.json").read_text())
    except (OSError, ValueError): routes = {}
    rows = []; root = media.root()
    for gp in list(root.glob("*/projects/*/*.gate.json")) + list(root.glob("*/out/*.gate.json")):
        try: g = json.loads(gp.read_text())
        except ValueError: continue
        f = gp.with_name(g.get("file") or gp.name[:-len(".gate.json")] + ".mp4")
        try: row = routes.get(ledger_key(f)) or {}
        except Exception: row = {}
        # posted: the posting script stamped it, or the ledger holds a route dated on or after the day this file was written
        # (a re-render made after the route is a new cut and shows again)
        made = time.strftime("%Y-%m-%d", time.localtime(f.stat().st_mtime)) if f.is_file() else "9999"
        posted = bool(g.get("posted")) or any((r.get("date") or "") >= made for r in row.get("routes", []))
        if not show_all and (posted or g.get("dropped")): continue
        rows.append({"id": hashlib.sha1(str(f).encode()).hexdigest()[:10], "file": f, "gate": g, "posted": posted})
    return sorted(rows, key=lambda r: r["gate"].get("epoch", 0), reverse=True)


PAGE_CSS = """
.vid { display:grid; grid-template-columns:minmax(200px,270px) 1fr; gap:18px; align-items:start; background:var(--surface);
  border:1px solid var(--hair); padding:14px; margin:16px 0; }
@media (max-width:640px) { .vid { grid-template-columns:1fr; } }
.vid video { width:100%; background:#000; display:block; }
.vid img { max-width:100%; border:1px solid var(--hair); display:block; margin-top:8px; }
table { border-collapse:collapse; width:100%; font-size:13px; margin:8px 0; }
td { padding:3px 8px 3px 0; border-bottom:1px solid var(--hair2); vertical-align:top; }
td.n, td.r { font-family:var(--mono); font-size:11px; color:var(--muted); white-space:nowrap; }
td.fail { color:#b03a2f; font-weight:bold; } td.warn { color:#9a6a00; } td.pass { color:var(--good); }
.words { font-size:14px; margin:8px 0; } .words b { font-family:var(--mono); font-size:10px; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); font-weight:normal; display:block; margin-top:8px; }
.words div { white-space:pre-wrap; }
textarea { width:100%; min-height:54px; font:inherit; font-size:14px; background:var(--paper); color:var(--ink); border:1px solid var(--hair); padding:6px; margin-top:10px; }
.state { font-family:var(--mono); font-size:11px; color:var(--muted); } .state.ok { color:var(--good); } .state.no { color:#b03a2f; }
.notes { font-size:13px; color:var(--muted); margin:6px 0; } .notes span { font-family:var(--mono); font-size:11px; }
.notes a { font-family:var(--mono); font-size:11px; color:var(--ink); } .notes i { display:block; margin-left:14px; font-style:normal; }
.at { font-family:var(--mono); font-size:11px; color:var(--muted); margin-top:4px; min-height:14px; } .at a { color:var(--ink); }
.changed { font-size:13px; margin:0 0 8px; } .changed b { font-family:var(--mono); font-size:10px; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); font-weight:normal; display:block; }
.modtog[disabled] { opacity:.35; cursor:not-allowed; }
"""


def page_html(rows, show_all):
    import ideas
    H = html.escape; cards = []
    for r in rows:
        g, f, i = r["gate"], r["file"], r["id"]
        sheet = f.with_name(f.stem + "-sheet.png")
        ap = g.get("approval"); fails = g.get("fails", 0)
        state = ("dropped " + g["dropped"]["time"][:16] if g.get("dropped") else f"approved by {ap.get('by')} {ap['time'][:16]}" if ap
                 else f"{fails} check(s) failed: approval is closed" if fails else "measured, waiting on your read")
        cls = "state ok" if ap and not g.get("dropped") else "state no" if fails or g.get("dropped") else "state"
        trs = "".join(f"<tr><td class='n'>{c['n']}</td><td class='n'>{H(c['name'])}</td><td class='r {c['result']}'>{c['result']}</td>"
                      f"<td>{H(c['detail'])}</td></tr>" for c in g.get("checks", []))
        notes = "".join(
            f"<div><span>{H(n['time'][:16])}</span> "
            + (f"<a href='#' onclick=\"return seek('{i}',{n['at']})\">{mmss(n['at'])}</a> " if "at" in n else "")
            + H(n["text"]) + (f"<i>became: {H(n['became']['text'])}</i>" if n.get("became") else "") + "</div>"
            for n in g.get("notes", []))
        cards.append(f"""<div class="vid" id="v{i}"><div>
{f'<div class="changed"><b>What changed in this version</b>{H(g["changed"])}</div>' if g.get("changed") else ''}
<video controls preload="metadata" playsinline src="/media/{i}/video"></video>
{f'<img src="/media/{i}/sheet" alt="frame strip">' if sheet.is_file() else '<div class="state">no frame strip beside the file (day.py --sheet)</div>'}
{f'<img src="/media/{i}/cover" alt="cover" style="max-width:120px">' if g.get('cover') else ''}
</div><div>
<div class="t">{H(g.get('file', f.name))}</div>
<div class="who">sha256 {H(g.get('sha256', '')[:12])} · measured {H(g.get('time', '')[:16])}{' · posted' if r['posted'] else ''}</div>
<div class="{cls}">{H(state)}</div>
<table>{trs}</table>
<div class="words"><b>Title</b><div>{H(g.get('title') or '(none)')}</div><b>Caption (TikTok)</b><div>{H(g.get('caption') or '(none)')}</div>
{f"<b>Description (YouTube)</b><div>{H(g['description'])}</div>" if g.get('description') and g.get('description') != g.get('caption') else ''}</div>
<div class="notes" id="l{i}">{notes}</div>
<textarea id="n{i}" placeholder="A note on this cut. Typing pauses the video and pins the note to that second." oninput="pin('{i}')"></textarea>
<div class="at" id="a{i}"></div>
<div class="btns"><button class="modtog" {'disabled title="a check failed"' if fails or g.get('dropped') else ''} onclick="act('{i}','approve')">Approve</button>
<button class="link" onclick="act('{i}','note')">Send a note</button><button class="link" onclick="act('{i}','drop')">Drop</button></div>
</div></div>""")
    js = """<script>
const AT={};
function mmss(s){s=Math.max(0,s);return Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');}
function vid(id){return document.querySelector('#v'+id+' video');}
function seek(id,s){const v=vid(id);v.currentTime=s;v.pause();v.scrollIntoView({block:'nearest'});return false;}
function showAt(id){const e=document.getElementById('a'+id);e.textContent='';if(AT[id]==null)return;
 e.append('pinned at '+mmss(AT[id])+' ');const a=document.createElement('a');a.href='#';a.textContent='unpin';
 a.onclick=()=>{AT[id]=null;AT['off'+id]=1;showAt(id);return false;};e.append(a);}
function pin(id){const t=document.getElementById('n'+id);
 if(!t.value.trim()){AT[id]=null;AT['off'+id]=0;showAt(id);return;}
 if(AT[id]!=null||AT['off'+id])return;const v=vid(id);if(!v||!(v.currentTime>0))return;
 v.pause();AT[id]=Math.round(v.currentTime*10)/10;showAt(id);}
async function act(id,what){const ta=document.getElementById('n'+id),t=ta.value,at=AT[id];
if(what==='drop'&&!confirm('Drop this cut from the page? The file stays on disk.'))return;
const r=await fetch('/api/gate/'+what,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,text:t,at:at})});
const m=await r.text();if(!r.ok){alert(m);return;}
if(what!=='note'){location.reload();return;}
const d=document.createElement('div'),s=document.createElement('span');s.textContent='just now';d.append(s,' ');
if(at!=null){const a=document.createElement('a');a.href='#';a.textContent=mmss(at);a.onclick=()=>seek(id,at);d.append(a,' ');}
d.append(t.trim());document.getElementById('l'+id).append(d);ta.value='';AT[id]=null;AT['off'+id]=0;showAt(id);}
</script>"""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gate</title><style>{ideas.CSS}{PAGE_CSS}</style></head><body>
<div class="mk-head"><div class="mk-date">The gate, {time.strftime('%A, %B %-d')}</div>
<div class="mk-counts"><b>{sum(1 for r in rows if not r['gate'].get('fails') and not r['gate'].get('approval'))} waiting on your read</b> · {sum(1 for r in rows if r['gate'].get('fails'))} with a failed check · {sum(1 for r in rows if r['gate'].get('approval'))} approved</div></div>
<p class="sub">Look at the strip, read the title and the caption aloud, play it once at phone volume. Approve records your yes for this exact file; it posts nothing.{' Showing posted and dropped files too.' if show_all else ''}</p>
{''.join(cards) or '<p class="sub">Nothing is waiting. Measure a file with gate.py FILE and it appears here.</p>'}
{js}</body></html>"""


def serve(port, show_all=False):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def _send(self, code, body, ctype="text/html; charset=utf-8"):
            body = body.encode() if isinstance(body, str) else body
            self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

        def _local(self):   # only this machine's own page may talk to it: no other host name, no other site's script
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or origin.split("//")[-1] in hosts)

        def _file(self, p):
            """A file with byte ranges, which a browser's video player needs to seek."""
            if not p or not p.is_file(): return self._send(404, "no such file")
            size = p.stat().st_size; a, b = 0, size - 1
            m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            if m and (m.group(1) or m.group(2)):
                if m.group(1): a = int(m.group(1)); b = min(int(m.group(2)), b) if m.group(2) else b
                else: a = max(0, size - int(m.group(2)))
                if a > b or a >= size: self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.end_headers(); return
            ctype = {".mp4": "video/mp4", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(p.suffix.lower(), "application/octet-stream")
            self.send_response(206 if m else 200); self.send_header("Content-Type", ctype); self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(b - a + 1))
            if m: self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            self.end_headers()
            try:
                with open(p, "rb") as fh:
                    fh.seek(a); left = b - a + 1
                    while left > 0:
                        chunk = fh.read(min(1 << 18, left))
                        if not chunk: break
                        self.wfile.write(chunk); left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError): pass

        def do_GET(self):
            if not self._local(): return self._send(403, "local only")
            rows = waiting(True)
            m = re.fullmatch(r"/media/([0-9a-f]{10})/(video|sheet|cover)", self.path.split("?")[0])
            if m:   # only files that have a gate.json are served, looked up by id, never by a path from the request
                r = next((x for x in rows if x["id"] == m.group(1)), None)
                if not r: return self._send(404, "no such file")
                f = r["file"]
                return self._file({"video": f, "sheet": f.with_name(f.stem + "-sheet.png"),
                                   "cover": Path(r["gate"]["cover"]) if r["gate"].get("cover") else None}[m.group(2)])
            if self.path.startswith("/api/gate"):
                return self._send(200, json.dumps([{"id": r["id"], "path": str(r["file"]), "posted": r["posted"], **r["gate"]}
                                                   for r in waiting(show_all)]), "application/json")
            if self.path.split("?")[0] != "/": return self._send(404, "no")
            return self._send(200, page_html(waiting(show_all), show_all))

        def do_POST(self):
            if not self._local(): return self._send(403, "local only")
            m = re.fullmatch(r"/api/gate/(approve|note|drop)", self.path)
            if not m: return self._send(404, "no")
            if "application/json" not in (self.headers.get("Content-Type") or ""): return self._send(415, "json only")
            try: body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError: return self._send(400, "bad json")
            r = next((x for x in waiting(True) if x["id"] == body.get("id")), None)
            if not r: return self._send(404, "no such file")
            what = m.group(1)
            if what == "approve":
                if (body.get("text") or "").strip(): note(r["file"], body["text"], body.get("at"))
                ok, text = approve(r["file"], by="jc", via="review page")
            elif what == "note": ok, text = note(r["file"], body.get("text") or "", body.get("at"))
            else: ok, text = drop(r["file"])
            return self._send(200 if ok else 409, text, "text/plain; charset=utf-8")

    print(f"gate page on http://127.0.0.1:{port}/  (ctrl-c stops it)")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


# ---------------------------------------------------------------- command line
def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "serve":
        a = argparse.ArgumentParser(prog="gate.py serve"); a.add_argument("--port", type=int, default=8767)
        a.add_argument("--all", action="store_true", help="also show posted and dropped files")
        a = a.parse_args(sys.argv[2:]); return serve(a.port, a.all)
    if cmd == "notes":
        a = argparse.ArgumentParser(prog="gate.py notes"); a.add_argument("--open", action="store_true", help="only notes with nothing recorded; exit 1 if any")
        a.add_argument("--days", type=int, default=14); a = a.parse_args(sys.argv[2:])
        left = notes_report(a.open, a.days); sys.exit(1 if a.open and left else 0)
    if cmd in ("became", "changed"):
        a = argparse.ArgumentParser(prog=f"gate.py {cmd}"); a.add_argument("file")
        if cmd == "became": a.add_argument("n", type=int, help="the note's number, as gate.py notes prints it")
        a.add_argument("text"); a = a.parse_args(sys.argv[2:])
        ok, text = became(a.file, a.n, a.text) if cmd == "became" else changed(a.file, a.text)
        print(text); sys.exit(0 if ok else 1)
    if cmd in ("approve", "note", "drop", "status"):
        a = argparse.ArgumentParser(prog=f"gate.py {cmd}"); a.add_argument("file")
        if cmd == "note": a.add_argument("text"); a.add_argument("--at", type=float, help="the second of the video the note is about")
        if cmd == "approve":
            a.add_argument("--by", default="jc"); a.add_argument("--via", default="console", help="where JC said yes")
        a = a.parse_args(sys.argv[2:])
        if cmd == "status":
            g = load(Path(a.file).expanduser())
            if not g: raise SystemExit(f"gate: no gate.json beside {a.file}")
            print_table(a.file, g); ok, text = verdict(a.file); print(("may post: " if ok else "may not post: ") + text); return
        ok, text = approve(a.file, a.by, a.via) if cmd == "approve" else note(a.file, a.text, a.at) if cmd == "note" else drop(a.file)
        print(text); sys.exit(0 if ok else 1)
    a = argparse.ArgumentParser(description="Measure a rendered file before it posts (checks 1 to 12), write <out>.gate.json.")
    a.add_argument("file"); a.add_argument("--day", type=int); a.add_argument("--title"); a.add_argument("--caption")
    a.add_argument("--description", help="the YouTube description when it differs from the caption")
    a.add_argument("--cover", help="the cover image (default: <stem>-cover.png or .jpg beside the file)")
    a.add_argument("--others", action="store_true", help="a second voice or face is in the file: the ledger row must carry consent")
    a.add_argument("--model", default="base", help="the whisper model for check 8")
    a.add_argument("--no-captions", action="store_true", help="skip the whisper pass")
    a.add_argument("--read", action="store_true", help="after a clean measure, ask JC the three reads at the console")
    a.add_argument("--by", default="jc")
    a = a.parse_args()
    g = run(a.file, a.day, a.title, a.caption, a.description, a.cover, a.others, a.model, captions=not a.no_captions)
    if g["fails"]: sys.exit(1)
    if a.read and not read_console(Path(a.file).expanduser().absolute(), a.by): sys.exit(2)


if __name__ == "__main__":
    main()
