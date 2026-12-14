#!/usr/bin/env python3
"""package.py: the post package, and the adversary's verdict on it, as a record the gate can read (2026-11-11).

JC, 11/11: the process is always to propose a caption, a screen grab and a description, run an adversarial agent
against the proposal, and change it on the feedback; "it should be built in." It was asked for by hand on Days 9, 10
and 11; nothing in the engine produced it and gate check 9 only said
"no caption". This file is the step, and gate.py check 12 refuses a file that has not been through it.

The session still writes the words and builds the cover: that is judgment, and no script here drafts a title. What the
script does is hold the shape (three titles, the words per platform, three cover frames and a pick, the built cover),
hand a fresh reviewer the same fixed brief every day (adversary-brief.md), and keep the verdict against the exact file
and the exact words, so a caption changed after the review is seen.

The words live in the same files the gate and the posting scripts already read, beside the master:
  day-NN-titles.txt            three title candidates, one per line (new with this step)
  day-NN-title.txt             the pick (may be a fourth line the adversary wrote; then say so in revise --note)
  day-NN-description.txt       YouTube
  day-NN-tiktok-caption.txt    TikTok: the line after the title, never the title again (post.py leads with the title)
  <stem>-cover.jpg|png         the built cover
A piece whose words have other names (a Short cut from a day: day-10-short-title.txt) passes them to `start`.

  python3 package.py start FILE [--day N] [--frames T1 T2 T3] [--pick N] [--platforms youtube tiktok]
                               [--titles F --title F --caption F --description F --cover F] [--facts PATH ...]
        write <stem>.package.json, pull three candidate cover frames (<stem>-frame-1..3.jpg) and a side-by-side strip
        (<stem>-frames.jpg). Times default to three spread points; choose them by looking at the sheet and re-run.
        Safe to re-run: verdicts already on record are kept. --pick says which frame the cover is built from.
  python3 package.py brief FILE --platform youtube|tiktok
        print the reviewer's prompt: the fixed brief plus this file's paths, the exact text each platform will show,
        the last days' titles for voice, the transcript and the fact sources. Refuses while the package is incomplete.
        Give the printed text, whole and unchanged, to a fresh agent. Also saved as <stem>.adversary-brief-PLATFORM.txt.
        A client's piece (a file under client/) gets that property's sections of adversary-brief.md and the client's
        standard (CLIENTS below), never the Thirty Videos lines. A file with captions off on purpose where whisper heard next to nothing gets the
        reason on record, not whisper's guesses.
  python3 package.py verdict FILE --platform P --report REPORT.txt [--verdict ship|no-ship] [--reviewer WHO]
        record the reviewer's report against the file, words and cover as they are now. The verdict is read from the
        report's "VERDICT:" line unless given. The report is copied beside the master (<stem>.adversary-P-passN.md).
  python3 package.py revise FILE --platform P --note "took: ...; declined: ... because ..."
        after a SHIP, record what was changed on the reviewer's recommendations (the Day 10 TikTok and Day 11 shape:
        SHIP, suggestions taken, no second pass). After a DO NOT SHIP there is no revise: fix it and run the reviewer again.
  python3 package.py show FILE     the package as JC sees it: titles and the pick, each platform's text, the cover and
                                   frames, each verdict, and what changed. Paste this to him BEFORE asking about posting.
  python3 package.py check FILE    what gate check 12 will say

gate.py check 12 (`package`) calls check(): a fail unless the package is complete and every platform's last verdict is
SHIP for the file, words and cover as they stand. The pass line goes into the gate's evidence line, and from there into
the route (video-ledger.py route).
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
import gate

HERE = Path(__file__).resolve().parent
BRIEF = HERE.parent / "briefs" / "adversary-brief.md"
PLATFORMS = ("youtube", "tiktok")
BUMPER_S = 3.5      # the end bumper: no cover frame comes from it
SHORT = {"youtube": "yt", "tiktok": "tt"}
SPEECH_WPS = 0.5    # whisper words a second below which a captions-off file is treated as having no speech (brief)
# A piece made for a client is briefed against the client's standard, not JC's own-channel template (2026-12-07: ten
# reads of a client's shorts in one day each needed a hand-written preface striking the Thirty Videos, bumper, day-line
# and house-style lines). The property comes from the file's place under the media root (gate.property_of: a file
# under client/ is "client"). adversary-brief.md carries the property's own sections ("client common", "client
# youtube", "client tiktok"); a property with no entry here is briefed as JC's.
# The entries live outside the repo, in ~/.config/shorts/clients.json, keyed by property code:
#   {"client": {"piece": "one line on what the piece is, whose accounts post it and whose yes it needs",
#               "standard": "/path/to/the client's written standard",
#               "read": "which sections of the standard the reviewer reads",
#               "tiktok": "how the TikTok text is put together for this client"}}
def _clients():
    p = Path.home() / ".config" / "shorts" / "clients.json"
    if not p.is_file(): return {}
    try: return json.loads(p.read_text())
    except ValueError as e: raise SystemExit(f"package: {p} is not valid JSON ({e})")


CLIENTS = _clients()
# House reference documents every own-channel brief lists for the reviewer (design beliefs, how a cover is built):
# paths in SHORTS_HOUSE_DOCS, separated by the path separator. None set, none listed.
HOUSE_DOCS = [x for x in os.environ.get("SHORTS_HOUSE_DOCS", "").split(os.pathsep) if x]


# ---------------------------------------------------------------- the record
def pkg_path(f): return Path(f).with_suffix(".package.json")


def load(f):
    p = pkg_path(f)
    try: return json.loads(p.read_text()) if p.is_file() else None
    except ValueError: return None


def save(f, p): pkg_path(f).write_text(json.dumps(p, indent=1) + "\n")


def _abs(f): return Path(f).expanduser().absolute()


def _text(path):
    try: return Path(path).expanduser().read_text().strip() if path else ""
    except OSError: return ""


def words(p):
    """The words as they are on disk now: {'titles': [...], 'title', 'caption', 'description'}."""
    P = p.get("paths", {})
    titles = [l.strip() for l in _text(P.get("titles")).splitlines() if l.strip()]
    return {"titles": titles, "title": _text(P.get("title")), "caption": _text(P.get("caption")),
            "description": _text(P.get("description"))}


def tiktok_text(title, caption):
    """What TikTok shows: post.py leads the caption with the title unless the caption already contains it."""
    if not title or title.lower().rstrip(".!?") in caption.lower(): return caption
    return f"{title.rstrip('.!?')}. {caption}"


def _hash_file(path):
    try: return hashlib.sha256(Path(path).expanduser().read_bytes()).hexdigest()
    except OSError: return ""


def stamp(f, p, platform, W=None):
    """One hash over what a platform's review covered: the file, the title, that platform's words, the cover."""
    W = W or words(p)
    body = W["description"] if platform == "youtube" else W["caption"]
    parts = [gate.sha256(f), W["title"], body, _hash_file(p.get("paths", {}).get("cover"))]
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def last_review(p, platform):
    r = p.get("reviews", {}).get(platform) or []
    return r[-1] if r else None


def current_ok(f, p, platform, W=None):
    """(ok, why): is the platform's last verdict a SHIP that still covers the file, words and cover as they stand?"""
    r = last_review(p, platform)
    if not r: return False, f"no adversary verdict for {platform}"
    if r["verdict"] != "SHIP":
        return False, f"the {platform} adversary said DO NOT SHIP on pass {r['pass']}: fix it and run the reviewer again"
    now_stamp = stamp(f, p, platform, W)
    revs = [v for v in p.get("revisions", {}).get(platform, []) if v["epoch"] >= r["epoch"]]
    if now_stamp == r["stamp"]: return True, ""
    same_file = bool(r.get("sha256")) and r["sha256"] == gate.sha256(f)
    if same_file and revs and now_stamp == revs[-1]["stamp"]: return True, ""
    if not same_file:
        return False, (f"the video file changed after the {platform} verdict (a revision covers words and cover, never a new render): "
                       "run the reviewer again on this file")
    return False, (f"the file, title, {('description' if platform == 'youtube' else 'TikTok caption')} or cover changed after the "
                   f"{platform} verdict: run the reviewer again, or record what was taken with package.py revise")


# ---------------------------------------------------------------- the check the gate calls
def missing(f, p, W=None):
    """What the package still lacks before a reviewer can read it."""
    W = W or words(p); bad = []
    if len(set(W["titles"])) < 3: bad.append(f"{len(set(W['titles']))} title candidate(s) in {Path(p['paths'].get('titles') or 'day-NN-titles.txt').name}, three wanted")
    if not W["title"]: bad.append("no picked title")
    if "youtube" in p["platforms"] and not W["description"]: bad.append("no YouTube description")
    if "tiktok" in p["platforms"] and not W["caption"]: bad.append("no TikTok caption")
    frames = [x for x in p.get("frames", []) if Path(x["file"]).is_file()]
    if len(frames) < 3: bad.append(f"{len(frames)} cover frame(s), three wanted")
    if not p.get("frame_pick"): bad.append("no frame picked (start --pick N)")
    c = p["paths"].get("cover")
    if not c or not Path(c).is_file(): bad.append("no built cover")
    return bad


def check(f, title=None, caption=None, description=None, cover=None):
    """(result, detail, summary) for gate check 12. title, caption and description are the words the gate measured:
    they must be the ones the package holds, or the review was of something else."""
    f = _abs(f); p = load(f)
    if not p: return "fail", f"no post package: python3 package.py start \"{f.name}\" ", None
    W = words(p); bad = missing(f, p, W)
    for name, said in (("title", title), ("caption", caption), ("description", description)):
        if name == "caption" and "tiktok" not in p["platforms"]: continue
        if name == "description" and "youtube" not in p["platforms"]: continue
        if said is not None and said.strip() and W[name] and said.strip() != W[name]:
            bad.append(f"the gate was given a {name} that is not the package's")
    if cover and p["paths"].get("cover") and _abs(cover) != _abs(p["paths"]["cover"]): bad.append("the gate's cover is not the package's cover")
    for pl in p["platforms"]:
        ok, why = current_ok(f, p, pl, W)
        if not ok: bad.append(why)
    if bad: return "fail", "; ".join(bad), None
    bits = []
    for pl in p["platforms"]:
        r = last_review(p, pl); rev = any(v["epoch"] >= r["epoch"] for v in p.get("revisions", {}).get(pl, []))
        bits.append(f"{SHORT.get(pl, pl)} SHIP pass {r['pass']}" + (", revised" if rev else ""))
    summary = "adversary " + "; ".join(bits)
    return "pass", f"3 titles, 3 frames (pick {p['frame_pick']}), cover; {summary}", summary


# ---------------------------------------------------------------- start
def _duration(f):
    return float(gate.probe(f)[1]["duration"])


def pull_frames(f, times):
    out = []
    for i, t in enumerate(times, 1):
        dst = f.with_name(f"{f.stem}-frame-{i}.jpg")
        subprocess.run([gate.FF, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(f), "-frames:v", "1",
                        "-q:v", "2", str(dst)], check=True)
        out.append({"t": round(t, 2), "file": str(dst)})
    strip = f.with_name(f"{f.stem}-frames.jpg")
    cmd = [gate.FF, "-hide_banner", "-loglevel", "error", "-y"]
    for x in out: cmd += ["-i", x["file"]]
    cmd += ["-filter_complex", "".join(f"[{i}:v]scale=360:-2[v{i}];" for i in range(len(out))) +
            "".join(f"[v{i}]" for i in range(len(out))) + f"hstack=inputs={len(out)}", "-frames:v", "1", "-q:v", "3", str(strip)]
    subprocess.run(cmd, check=True)
    return out, strip


def start(a):
    f = _abs(a.file)
    if not f.is_file(): raise SystemExit(f"package: {f} not found")
    day = a.day if a.day is not None else gate.day_of(f)
    old = load(f) or {}
    P = dict(old.get("paths", {}))
    d = f.parent
    defaults = {"titles": f"day-{day:02d}-titles.txt", "title": f"day-{day:02d}-title.txt",
                "caption": f"day-{day:02d}-tiktok-caption.txt", "description": f"day-{day:02d}-description.txt"} if day is not None else {}
    for k in ("titles", "title", "caption", "description"):
        given = getattr(a, k)
        if given: P[k] = str(_abs(given))
        elif k not in P and k in defaults: P[k] = str(d / defaults[k])
    if a.cover: P["cover"] = str(_abs(a.cover))
    elif not P.get("cover") or not Path(P["cover"]).is_file():
        c = next((p for e in ("png", "jpg", "jpeg") if (p := f.with_name(f"{f.stem}-cover.{e}")).is_file()), None)
        P["cover"] = str(c) if c else str(f.with_name(f"{f.stem}-cover.jpg"))
    p = {"file": f.name, "day": day, "started": old.get("started") or gate.now(),
         "platforms": list(a.platforms or old.get("platforms") or PLATFORMS), "paths": P,
         "frames": old.get("frames", []), "frame_pick": a.pick or old.get("frame_pick"),
         "facts": sorted(set(old.get("facts", []) + [str(_abs(x)) for x in (a.facts or [])])),
         "reviews": old.get("reviews", {}), "revisions": old.get("revisions", {})}
    plan = HERE / "data" / "jc" / f"thirty-day-{day:02d}-plan.md" if day is not None else None
    if plan and plan.is_file() and str(plan) not in p["facts"]: p["facts"].append(str(plan))
    if a.frames or not p["frames"] or not all(Path(x["file"]).is_file() for x in p["frames"]):
        dur = _duration(f); body = max(dur - BUMPER_S, 1.0)
        times = a.frames or [body * k for k in (0.2, 0.5, 0.8)]
        if len(times) != 3: raise SystemExit("package: --frames takes three times in seconds")
        if any(t < 0 or t > dur for t in times): raise SystemExit(f"package: a frame time is outside the file (0 to {dur:.1f} s)")
        p["frames"], strip = pull_frames(f, times)
        print(f"frames at {', '.join(f'{t:.1f} s' for t in times)}: {strip}")
        if not a.frames: print("  (three spread points, not choices: look at the sheet and re-run with --frames T1 T2 T3 --pick N)")
    save(f, p)
    print(f"package  {f.name}  day {day}  platforms {', '.join(p['platforms'])}  ->  {pkg_path(f)}")
    bad = missing(f, p)
    if bad:
        print("still to do before the reviewer reads it:")
        for b in bad: print(f"  - {b}")
        for k in ("titles", "title", "description", "caption", "cover"): print(f"  {k:<12} {P.get(k, '(pass --' + k + ')')}")
    else: print("complete. Next: package.py brief FILE --platform " + " | ".join(p["platforms"]))


# ---------------------------------------------------------------- brief
def _section(text, name):
    m = re.search(rf"^## {name}\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m: raise SystemExit(f"package: adversary-brief.md has no '## {name}' section")
    return m.group(1).strip()


def _voice(f, day, n=3):
    """The picked titles of the last few days beside the master, for voice."""
    out = []
    if day is None: return out
    try: rows = json.loads((HERE / "data" / "routes.json").read_text()).values()
    except (OSError, ValueError): rows = []
    for k in range(day - 1, max(day - 1 - 6, 0), -1):
        t = _text(f.parent / f"day-{k:02d}-title.txt") or next((r["title"] for r in rows if r.get("day") == k and r.get("title")), "")
        if t: out.append(f"Day {k}: {t}")
        if len(out) == n: break
    return out


def brief(a):
    f = _abs(a.file); p = load(f)
    if not p: raise SystemExit("package: no package yet (package.py start FILE)")
    if a.platform not in p["platforms"]: raise SystemExit(f"package: {a.platform} is not one of this package's platforms ({', '.join(p['platforms'])})")
    W = words(p); bad = missing(f, p, W)
    if bad: raise SystemExit("package: not ready for a reviewer:\n  - " + "\n  - ".join(bad))
    try: T = BRIEF.read_text()
    except OSError: raise SystemExit(f"package: the reviewer brief is missing ({BRIEF}); it is a required input")
    P = p["paths"]; day = p.get("day")
    dur = _duration(f); g = gate.load(f) or {}
    prop = gate.property_of(f); client = CLIENTS.get(prop)
    sec = (lambda n: _section(T, f"{prop} {n}")) if client else (lambda n: _section(T, n))
    L = [sec("common"), "", sec(a.platform), "", "## This piece", ""]
    if client:
        L.append(client["piece"])
        L.append(f"- The video: {f}  ({int(dur // 60)}:{dur % 60:04.1f})")
    else:
        L.append(f"\"Thirty Videos\", a video a day in November 2026" + (f": Day {day} of 30." if day else "."))
        L.append(f"- The video: {f}  ({int(dur // 60)}:{dur % 60:04.1f}, the last {BUMPER_S} s is the logo bumper)")
    sheet = next((s for s in (f.with_name(f"{f.stem}-sheet.png"), f.with_name(f"{f.stem}-qc.png")) if s.is_file()), None)
    if sheet: L.append(f"- A frame sheet of it: {sheet}")
    L.append(f"- The cover: {P['cover']}  (built from candidate frame {p['frame_pick']})")
    L.append("- The three candidate frames: " + "; ".join(f"{i}. {x['file']} ({x['t']} s)" for i, x in enumerate(p["frames"], 1)))
    thumb = f.with_name(f"{f.stem}-thumb.jpg")
    if a.platform == "youtube" and thumb.is_file(): L.append(f"- The 16:9 thumbnail: {thumb}")
    L += ["", f"The picked title ({len(W['title'])} characters):", f"  {W['title']}", "", "All the title candidates:"]
    L += [f"  {i}. {t}" for i, t in enumerate(W["titles"], 1)]
    if a.platform == "youtube":
        L += ["", f"The YouTube description ({len(W['description'])} characters), exactly as it will post:", "", W["description"]]
    elif client:
        tt = W["caption"]
        L += ["", f"Exactly what TikTok will show ({len(tt)} characters; {client['tiktok']}):", "", tt]
    else:
        tt = tiktok_text(W["title"], W["caption"])
        L += ["", f"Exactly what TikTok will show ({len(tt)} characters; the title, then the caption):", "", tt]
    v = _voice(f, day)
    if v: L += ["", "Recent titles, for his voice:"] + [f"  {x}" for x in v]
    k, row = gate.ledger_row(f)
    L += ["", f"The ledger row ({k}): subject {row.get('subject', 'none')}; consent: {row.get('consent', 'none recorded')}"]
    if client: L += ["", f"The client's standard (read {client['read']}):", f"  - {client['standard']}"]
    if p["facts"]: L += ["", "Fact sources (read them):"] + [f"  - {x}" for x in p["facts"]]
    if not client:
        L += [f"  - House reference: {x}" for x in HOUSE_DOCS]
    tr = (g.get("captions") or {}).get("transcript")
    fresh = bool(tr) and g.get("sha256") == gate.sha256(f)
    off = (gate.manifest(f) or {}).get("captions_off")
    heard = len(gate.norm(tr)) if fresh else 0
    if off and fresh and heard < SPEECH_WPS * dur:
        # 2026-12-07: captions off on purpose leaves nothing to check whisper against, and where no one speaks it invents
        # words from room sound (one wordless desk short: six words in 27 s, none in it). Speech on record runs
        # 1.8 words a second and up, so a thin pass is withheld; a file with drawn-in subtitles keeps its transcript.
        L += ["", f"Captions are off on purpose (caption.py --off). The reason on record: {off}", "",
              f"Whisper heard {heard} words in {dur:.1f} s of this file, too few to be speech, so they are not printed: "
              "where no one speaks, it invents words from music and room sound. Check the sound yourself before taking "
              "the file as wordless. Where someone does speak, transcribe that stretch (python3, `import whisper`, model "
              "\"base\" or \"large-v3-turbo\", fp16=False, language=\"en\", word_timestamps=True) and give no weight to a "
              "word whisper is unsure of; where words are drawn into the picture, read them from the frames."]
    elif fresh: L += ["", "What is said in the file (whisper on the rendered audio; it mishears names):", "", tr.strip()]
    else: L += ["", "No transcript is on record for this exact file: transcribe it yourself (python3, `import whisper`, model "
                "\"base\" or \"large-v3-turbo\", fp16=False, language=\"en\") before judging the words."]
    L += ["", "## Your report", "", _section(T, "report")]
    text = "\n".join(L) + "\n"
    dst = f.with_name(f"{f.stem}.adversary-brief-{a.platform}.txt"); dst.write_text(text)
    print(text); print(f"(saved: {dst})", file=sys.stderr)


# ---------------------------------------------------------------- verdict, revise
def verdict(a):
    f = _abs(a.file); p = load(f)
    if not p: raise SystemExit("package: no package yet (package.py start FILE)")
    if a.platform not in p["platforms"]: raise SystemExit(f"package: {a.platform} is not one of this package's platforms")
    bad = missing(f, p)
    if bad: raise SystemExit("package: the package is incomplete, so there was nothing whole to review:\n  - " + "\n  - ".join(bad))
    rp = _abs(a.report); text = _text(rp)
    if len(text) < 200: raise SystemExit("package: the report is missing or too short to be a review (save the reviewer's whole report to a file)")
    m = re.search(r"^\W*VERDICT:\s*(DO NOT SHIP|SHIP)\b", text, re.M | re.I)
    said = {"ship": "SHIP", "no-ship": "DO NOT SHIP"}.get(a.verdict) or (m.group(1).upper() if m else None)
    if not said: raise SystemExit("package: the report has no 'VERDICT: SHIP' or 'VERDICT: DO NOT SHIP' line; pass --verdict ship|no-ship")
    if m and a.verdict and said != m.group(1).upper(): raise SystemExit(f"package: --verdict says {said} but the report says {m.group(1).upper()}")
    R = p.setdefault("reviews", {}).setdefault(a.platform, []); n = len(R) + 1
    kept = f.with_name(f"{f.stem}.adversary-{a.platform}-pass{n}.md")
    if rp != kept: shutil.copyfile(rp, kept)
    R.append({"pass": n, "verdict": said, "time": gate.now(), "epoch": int(time.time()), "reviewer": a.reviewer,
              "report": str(kept), "stamp": stamp(f, p, a.platform), "sha256": gate.sha256(f)})
    save(f, p)
    print(f"{a.platform} pass {n}: {said}  ({kept.name})")
    if said != "SHIP": print("Fix the blockers, then: package.py brief ... and a fresh reviewer again. A DO NOT SHIP is never revised away.")
    else: print("If you take any of its recommendations: change the files, then package.py revise FILE --platform "
                f"{a.platform} --note \"took: ...; declined: ... because ...\"")


def revise(a):
    f = _abs(a.file); p = load(f)
    if not p: raise SystemExit("package: no package yet")
    r = last_review(p, a.platform)
    if not r or r["verdict"] != "SHIP":
        raise SystemExit(f"package: revise records changes made after a SHIP. The last {a.platform} verdict is "
                         f"{r['verdict'] if r else 'missing'}: run the reviewer again.")
    if not r.get("sha256") or r["sha256"] != gate.sha256(f):
        raise SystemExit(f"package: the video file differs from the one the {a.platform} SHIP reviewed. revise covers word and cover "
                         "changes only; a re-rendered file needs a fresh reviewer pass")
    if len(a.note.strip()) < 20: raise SystemExit("package: say what was taken and what was declined, and why (the note is what JC reads)")
    p.setdefault("revisions", {}).setdefault(a.platform, []).append(
        {"time": gate.now(), "epoch": int(time.time()), "note": a.note.strip(), "stamp": stamp(f, p, a.platform)})
    save(f, p); print(f"{a.platform}: revision recorded after the pass {r['pass']} SHIP")


# ---------------------------------------------------------------- show
def show(a):
    f = _abs(a.file); p = load(f)
    if not p: raise SystemExit("package: no package yet (package.py start FILE)")
    W = words(p); P = p["paths"]
    print(f"POST PACKAGE  {f.name}" + (f"  (Day {p['day']})" if p.get("day") else ""))
    print("\nTitles (the pick is marked):")
    for i, t in enumerate(W["titles"], 1): print(f"  {'->' if t == W['title'] else '  '} {i}. {t}")
    if W["title"] and W["title"] not in W["titles"]: print(f"  -> picked, written after the review: {W['title']}")
    if "youtube" in p["platforms"]: print(f"\nYouTube description:\n{W['description']}")
    if "tiktok" in p["platforms"]: print(f"\nTikTok, as it will show:\n{tiktok_text(W['title'], W['caption'])}")
    print(f"\nCover: {P.get('cover')}")
    for i, x in enumerate(p.get("frames", []), 1): print(f"  {'->' if i == p.get('frame_pick') else '  '} frame {i} at {x['t']} s  {x['file']}")
    print(f"  side by side: {f.with_name(f.stem + '-frames.jpg')}")
    print("\nThe adversary:")
    for pl in p["platforms"]:
        R = p.get("reviews", {}).get(pl, [])
        if not R: print(f"  {pl}: not run"); continue
        print(f"  {pl}: " + ", then ".join(f"pass {r['pass']} {r['verdict']}" for r in R) + f"  (last report: {R[-1]['report']})")
        for v in p.get("revisions", {}).get(pl, []):
            if v["epoch"] >= R[-1]["epoch"]: print(f"    changed after it: {v['note']}")
    r, d, _ = check(f)
    print(f"\ngate check 12 would say: {r.upper() if r == 'fail' else r}: {d}")
    bad = missing(f, p, W)
    if r == "pass": print("Show JC this, the verdicts and what changed. Only then ask about scheduling.")
    elif bad: print("Not ready to show.")


def main():
    a = argparse.ArgumentParser(description="The post package and the adversary's verdict (gate check 12).")
    s = a.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("start"); x.add_argument("file"); x.add_argument("--day", type=int)
    x.add_argument("--frames", type=float, nargs=3, metavar="T"); x.add_argument("--pick", type=int, choices=(1, 2, 3))
    x.add_argument("--platforms", nargs="+", choices=PLATFORMS)
    for k in ("titles", "title", "caption", "description", "cover"): x.add_argument(f"--{k}", metavar="FILE")
    x.add_argument("--facts", nargs="+", metavar="PATH", help="files the reviewer checks the words against")
    x = s.add_parser("brief"); x.add_argument("file"); x.add_argument("--platform", required=True, choices=PLATFORMS)
    x = s.add_parser("verdict"); x.add_argument("file"); x.add_argument("--platform", required=True, choices=PLATFORMS)
    x.add_argument("--report", required=True); x.add_argument("--verdict", choices=("ship", "no-ship"))
    x.add_argument("--reviewer", default="fresh agent, fixed brief")
    x = s.add_parser("revise"); x.add_argument("file"); x.add_argument("--platform", required=True, choices=PLATFORMS)
    x.add_argument("--note", required=True)
    x = s.add_parser("show"); x.add_argument("file")
    x = s.add_parser("check"); x.add_argument("file")
    args = a.parse_args()
    if args.cmd == "check":
        r, d, _ = check(args.file); print(f"{r.upper() if r == 'fail' else r}: {d}"); sys.exit(1 if r == "fail" else 0)
    {"start": start, "brief": brief, "verdict": verdict, "revise": revise, "show": show}[args.cmd](args)


if __name__ == "__main__":
    main()
