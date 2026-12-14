#!/usr/bin/env python3
"""shorts: raw long-form -> branded vertical clips. One engine, one brand kit per property.

  shorts.py ingest  FILE --property client --id workshop-2026-09-19 --title "..." [--people "..."] [--date YYYY-MM-DD] [--align]
  shorts.py align   ID --property client        # word times from the audio (align.py): writes transcripts/ID.aligned.json, which
                                                # render and cutcheck then prefer over whisper's own word times
  shorts.py umpass  ID --property jc            # prompted whisper pass that keeps ums (transcripts/ID.verbatim.json); ingest
                                                # runs it on JC's own takes; cut_fillers reads it
  shorts.py propose ID --property client        # prints the transcript with times + frame sheet paths; writes a cutlist skeleton
  shorts.py render  ID --property client [CLIP ...] # renders every clip in the cutlist (or the named ones)
  shorts.py qc      ID --property client [CLIP ...] # contact sheet + duration + loudness per output, then cutcheck
  shorts.py cutcheck ID --property client [CLIP|MANIFEST.json ...]  # every cut edge measured in the audio; exit 1 if one is inside a word
  shorts.py review  ID --property client        # writes out/INDEX.md (the option set)

Media lives under the media root (media.py: ~/.config/shorts/media-root, else ~/Movies/shorts), one folder per
property (src, gen, tmp, frames, transcripts, out). Paths in the data are relative to that root ("jc/src/x.mp4").
The repo holds only brand/<property>.json, data/<property>/sources.json and data/<property>/<id>.cutlist.json.
  shorts.py doctor --property jc [--relativize [--write]]   # every stored path resolves; no stale twin of a source

Cutlist clip fields:
  id, title, hook (on-screen text for the first 2 s; "hook_s" holds it longer), layout ("9x16-crop" | "4x5" | "16x9"),
  segments: [{"t0": s, "t1": s, "window": [x, y, w, h] | {"cx": px} | "center", "fill": "#FFFFFF", "anchor": "top"|"center"}],
  (a window that is not the canvas shape is scaled to fit and padded with fill; the white pad reads as the paper continuing)
  per segment: "pan_to": [x1, y1] moves the window there linearly across the segment; "pan": [[source_t, x, y], ...] keyframes
  the window position (follow a pen line by line: pan to the line end, then a key 0.05 s later back at the next line start);
  "stack": {"top": [x,y,w,h], "bottom": [x,y,w,h], "split": 0.5}: overview panel on top and a close-up panel below, both full bleed;
  each panel's crop is scaled to cover its band and then cropped to it (a crop wider than the band loses its sides, not its height);
  the answer for a hand-lettered line wider than the 9:16 window; split must be inside (0, 1);
  "freeze_at": source seconds inside the stack block freezes the top panel on that frame (a finished line held still);
  or "panels": [{"from": "live"|"freeze", "crop": [x,y,w,h], "h": px}, ...] for any number of bands summing to the canvas height
  (a blank-paper band from the frozen frame between a held headline and the live writing reads as one tall pad); "captions": false leaves the
  spoken words off screen for that segment (use it when the words are already on screen, e.g. hand-lettering)
  caption (optional override of the brand caption block; "box_border": ["#9a948d", 3] draws a hairline round the pill), zoom (default true; per segment "zoom": false), pause_cut (default 0.35),
  pause_pad (default 0.12: seconds of air kept either side of a pause cut),
  snap (default true: every cut edge, authored t0/t1, pause cut and filler cut alike, is moved to the nearest silence in the
  source audio: an end forward to where the word really stops (whisper ends run 50-300 ms early), a start back to where it
  really begins; a pause or filler cut that can only be made inside a word is not made; an edge with no silence in reach
  prints WARNING and fails cutcheck. cutedge.py has the measure. false = cut exactly at the numbers, for a deliberate mid-word cut;
  per segment "snap_out": false keeps only that segment's t1 exact, for a gap too narrow to snap into),
  card_tail (default true: a clip over 14 s shows the name card again for its last 4.5 s; false drops that return),
  logo (default true when the brand kit has a logo block: a persistent corner logo),
  site (the demoer's site, e.g. "example.app": the second line of the lower-third name tag, shown at the start and
  again before the end; the end card names the session, the builder and the site under the room's name),
  cut_words (clip-level words cut from the captions on top of the brand fillers, e.g. ["like"]; cut from the audio too only
  when cut_fillers is true),
  per segment: "speaker": [NAME, SUB] (a lower-third for whoever is on screen in that segment, e.g. the host when Zoom
  flips to him: ["Host Name", "Company"]; the builder's own card is kept off those seconds),
  per segment: "broll": {"file": PATH, "at": s, "window": [x,y,w,h] | {"cx": px} | "center", "speed": 1.0} (a cutaway: the
  picture comes from PATH starting at "at" seconds, in its displayed orientation, while the source's audio plays on; the
  cuts of a Short that should not read as one take),
  per segment: "pop": "WORD" | {"text", "at": s | "p:<phrase>", "for": s, "y": px, "size": px, "tilt": deg} (a tilted accent
  sticker with the word the line turns on, from that word, or the segment start, to the segment end),
  per segment: "image": PATH (a tall page screenshot; the cut's video is a slow scroll down it, audio stays the
  source's: B-roll of the builder's site; make the screenshot with shorts.py siteshot URL --property P --name NAME)
  cut_fillers (true: the brand's audio list (its "cut_fillers" when that is a list, e.g. ["um", "uh", "like"];
  else its drop_fillers) and the clip's cut_words are cut out of the audio too, not just the captions;
  filler entries are one or two words, longer ones are rejected at load; the default is the brand kit's "cut_fillers" on a
  source whose people are only the brand's own name or empty, i.e. JC's own takes; guests keep theirs; the ums come from
  the umpass file; "like" is cut only where like_is_filler says so, and render prints every filler cut and kept),
  per segment "meant": true (edge rule v2: a hard cut inside a word that is deliberate; it passes render, cutcheck and the
  gate, and each one is counted and printed so the count can be watched),
  audio (an ffmpeg filter chain applied before loudnorm; the brand kit's "audio" is the default),
  comma_breaks (optional [[t0, t1], ...] in output seconds: inside a span every comma ends a caption and the span opens on
  its own, so a list reads one beat at a time: "left," / "right," / "up the hill,"),
  caption_text (optional {"<normalised word>": "Replacement"} fixes for this clip only; a two-word key ("write a": "Rite of") spans adjacent words),
  music ({"file": PATH, "gain_db": -16, "fade_out_s": 1.5, "at": 0.0, "duck": false}: a music bed under the whole cut,
  from the media root, leveled against the -16 LUFS source audio; duck true sidechains it under the voice; score.py composes one),
  end_sub (replaces the brand end card's sub line for this clip, e.g. "example.com/class"),
  end_card (default true; false drops the brand end card, for a part that assemble.py stitches into a multi-voice short),
  bumper ({"version": "paper"|"lightgray"|"blue"|"acetate", "url": "example.com"}: close on the projector end bumper,
  bumper.py, in place of the brand's old card; a brand kit can make it the default with "end_card": {"mode": "bumper", ...},
  and render --bumper VERSION [--bumper-url URL] sets it for one run; bumper/README.md),
  stamp (true: card_sub, e.g. "October 17, 2025", as a persistent top-right date badge, year large; the lower-third then
  carries the name only; a then-and-now clock for clips cut from archive footage),
  card_bottom (px from the top for the name card's bottom edge; use it with a moved caption box),
  logos (default true when the brand has "mention_logos": a company named in the captions gets its mark inline in the
  caption, just before its name, per brand/logos/logos.json), logos_skip (keys from that file to leave off this clip, e.g. ["claude"])
Times are source seconds; "p:<phrase>" is accepted for t0/t1 and resolved to the first/last word of that phrase.
"""
import argparse, json, os, re, shutil, subprocess, sys, textwrap, time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import media, cutedge

HERE = Path(__file__).resolve().parent
LAYOUTS = {"9x16-crop": (1080, 1920, 9 / 16), "4x5": (1080, 1350, 4 / 5), "16x9": (1920, 1080, 16 / 9)}
FPS = 30

def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode != 0:
        print(" ".join(str(c) for c in cmd)); print(r.stderr[-3000:]); raise SystemExit(1)
    return r

def paths(prop):
    d = media.dirs(prop)
    d["data"] = HERE / "data" / prop; d["data"].mkdir(parents=True, exist_ok=True)
    return d

def setting(name):
    """An account-specific value that is not kept in the code: $SHORTS_<NAME> in the environment, else the one line in
    ~/.config/shorts/<name> ("bumper-url": the URL on the end bumper when the brand kit names none; "session-url": the
    third line of a demo clip's end card when the brand kit's end card has no "url")."""
    v = os.environ.get("SHORTS_" + name.upper().replace("-", "_"), "").strip()
    f = Path.home() / ".config/shorts" / name
    if not v and f.is_file(): v = f.read_text().strip()
    if not v: raise SystemExit(f"shorts: no {name} set. Put it in {f} (one line) or in $SHORTS_{name.upper().replace('-', '_')}.")
    return v

def bumper_props():
    """Properties whose clips should close on the projector bumper (render prints a note when one closes on the old
    end card): $SHORTS_BUMPER_PROPERTIES, comma separated, default "jc"."""
    return [p.strip() for p in os.environ.get("SHORTS_BUMPER_PROPERTIES", "jc").split(",") if p.strip()]

def brand(prop, name=None):
    """The property's kit, or a named variant kit (brand/<name>.json) when a sitting compares looks."""
    b = json.load(open(HERE / "brand" / f"{name or prop}.json"))
    b["font"] = str(media.path(b["font"]))
    return b

def sources(prop):
    f = paths(prop)["data"] / "sources.json"
    return json.load(open(f)) if f.exists() else {}

def save_sources(prop, s):
    json.dump(s, open(paths(prop)["data"] / "sources.json", "w"), indent=1)

def rotation(s):
    """Display rotation in degrees from an ffprobe stream: the side-data matrix, else the legacy rotate tag."""
    # Malformed ffprobe output degrades to 0 (treated as upright) rather than raising.
    try:
        for sd in s.get("side_data_list", []):
            if "rotation" in sd: return int(float(sd["rotation"]))
        return int(float((s.get("tags") or {}).get("rotate", 0) or 0))
    except (TypeError, ValueError):
        return 0

def probe(f):
    # A phone clip is stored landscape with a rotation matrix and DECODES portrait, because ffmpeg autorotates
    # before the filter chain. Everything downstream (window_for, crop, the punch-in) works in those decoded
    # pixels, so width and height here must be the DISPLAYED size. Storing the raw size cropped a 608x1080
    # slice out of the middle of a portrait frame and took the top of the speaker's head off (found 2026-11-04).
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,r_frame_rate,codec_name:stream_tags=rotate:stream_side_data=rotation:format=duration",
             "-of", "json", f])
    j = json.loads(r.stdout); s = j["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    w, h = s["width"], s["height"]
    if abs(rotation(s)) in (90, 270): w, h = h, w
    return {"width": w, "height": h, "fps": round(int(num) / int(den), 3), "codec": s["codec_name"], "duration": round(float(j["format"]["duration"]), 2)}

# ---------------------------------------------------------------- ingest
def ingest(a):
    P = paths(a.property); src = Path(a.file).expanduser().resolve()
    dst = P["src"] / f"{a.id}{src.suffix.lower()}"
    if src != dst and not dst.exists(): shutil.copy2(src, dst)
    meta = probe(dst)
    wav = P["tmp"] / f"{a.id}.wav"
    if not wav.exists():
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", dst, "-vn", "-ac", "1", "-ar", "16000", wav])
    wj = P["transcripts"] / f"{a.id}.whisper.json"
    if not wj.exists():
        import whisper, warnings; warnings.filterwarnings("ignore")
        print("whisper small, word timestamps ...")
        m = whisper.load_model(a.model); r = m.transcribe(str(wav), word_timestamps=True, language="en", fp16=False)
        json.dump(r, open(wj, "w"))
        (P["transcripts"] / f"{a.id}.txt").write_text("\n".join(f"[{s['start']:7.2f}-{s['end']:7.2f}] {s['text'].strip()}" for s in r["segments"]))
    sheet = P["frames"] / f"{a.id}-sheet.png"
    if not sheet.exists():
        every = max(2, int(meta["duration"] / 80))
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", dst, "-vf", f"fps=1/{every},scale=320:-1,tile=8x10", "-frames:v", "1", sheet])
    s = sources(a.property)
    s[a.id] = {"file": media.rel(dst), "title": a.title, "people": a.people, "date": a.date, **meta,
               "transcript": media.rel(wj), "sheet": media.rel(sheet), "origin": a.origin}
    save_sources(a.property, s)
    people = [x.strip() for x in (a.people or "").split(",") if x.strip()]
    if not getattr(a, "no_umpass", False) and all(x == brand(a.property).get("name") for x in people):   # his own take
        try: umpass(a)
        except Exception as e: print(f"umpass skipped ({e}); run shorts.py umpass {a.id} --property {a.property} later")
    print(f"ingested {a.id}: {meta['width']}x{meta['height']} {meta['fps']}fps {meta['duration']}s")
    if getattr(a, "align", False): align_cmd(a)

def aligned_path(wj):
    """transcripts/<id>.aligned.json beside transcripts/<id>.whisper.json."""
    wj = Path(wj); return wj.with_name(re.sub(r"(\.whisper)?\.json$", "", wj.name) + ".aligned.json")

def align_cmd(a):
    """Force-align the whisper transcript's text to the source audio (align.py) and write <id>.aligned.json beside it.
    The whisper file is read, never written."""
    s = sources(a.property)
    if a.id not in s: raise SystemExit(f"no source {a.id} in data/{a.property}/sources.json")
    wj = media.path(s[a.id]["transcript"]); src = media.path(s[a.id]["file"])
    for f in (wj, src):
        if not f.exists(): raise SystemExit(f"missing {f}")
    import align
    align.align(src, wj, aligned_path(wj))

# ---------------------------------------------------------------- transcript helpers
def transcript_for(prop, sid):
    """The word list a source is cut and captioned from: the aligned file (shorts.py align) when it exists and is not older
    than the whisper file, else the whisper file. SHORTS_WORDS=whisper in the environment forces the whisper file."""
    wj = media.path(sources(prop)[sid]["transcript"]); al = aligned_path(wj)
    if os.environ.get("SHORTS_WORDS") != "whisper" and al.exists() and (not wj.exists() or al.stat().st_mtime >= wj.stat().st_mtime):
        return al
    return wj

def words_of(prop, sid):
    j = json.load(open(transcript_for(prop, sid)))
    out = []
    for seg in j["segments"]:
        for w in seg.get("words", []):
            out.append({"t0": w["start"], "t1": w["end"], "w": w["word"].strip(), "n": re.sub(r"[^a-z0-9']", "", w["word"].lower())})
    return out

def verbatim_path(prop, sid):
    """transcripts/<id>.verbatim.json: the prompted whisper pass that keeps ums and uhs (shorts.py umpass)."""
    wj = media.path(sources(prop)[sid]["transcript"])
    return wj.with_name(re.sub(r"(\.whisper)?\.json$", "", wj.name) + ".verbatim.json")

def verbatim_of(prop, sid):
    f = verbatim_path(prop, sid)
    if not f.exists(): return []
    return [{"t0": w["start"], "t1": w["end"], "w": w["word"].strip(), "n": re.sub(r"[^a-z0-9']", "", w["word"].lower())}
            for seg in json.load(open(f))["segments"] for w in seg.get("words", [])]

UM_PROMPT = "Um, so, uh, I was, like, you know, thinking. Umm, okay. Uh, yeah, um, so."

def umpass(a):
    """A second whisper pass with a filler-keeping prompt, so the ums are in a word list (one take held 30 that the plain
    pass dropped). Writes transcripts/<id>.verbatim.json; the plain transcript and the captions are untouched. Needs the
    Python that has whisper (/opt/homebrew/bin/python3). About a minute per three minutes of take."""
    P = paths(a.property); s = sources(a.property)
    if a.id not in s: raise SystemExit(f"no source {a.id} in data/{a.property}/sources.json")
    out = verbatim_path(a.property, a.id)
    if out.exists() and not getattr(a, "force", False): print(f"umpass: {out.name} exists"); return
    wav = P["tmp"] / f"{a.id}.verbatim.wav"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", media.path(s[a.id]["file"]), "-vn", "-ac", "1", "-ar", "16000", wav])
    import whisper, warnings; warnings.filterwarnings("ignore")
    m = whisper.load_model(getattr(a, "model", "small"))
    r = m.transcribe(str(wav), word_timestamps=True, language="en", fp16=False, initial_prompt=UM_PROMPT, condition_on_previous_text=True)
    json.dump(r, open(out, "w")); wav.unlink(missing_ok=True)
    n = sum(fnorm(w["word"]) in ("um", "uh") for seg in r["segments"] for w in seg.get("words", []))
    print(f"umpass {a.id}: {n} um/uh found -> {media.rel(out)}")

def resolve_t(words, v, which):
    if isinstance(v, (int, float)): return float(v)
    if isinstance(v, str) and v.startswith("p:"):
        import difflib
        ph = [re.sub(r"[^a-z0-9']", "", t.lower()) for t in v[2:].split()]; n = len(ph)
        toks = [w["n"] for w in words]; best = (0, None)
        for k in range(len(toks) - n + 1):
            sc = difflib.SequenceMatcher(None, " ".join(ph), " ".join(toks[k:k + n])).ratio()
            if sc > best[0]: best = (sc, k)
        if best[1] is None or best[0] < 0.6: raise SystemExit(f"phrase not found: {v}")
        k = best[1]
        return max(0.0, words[k]["t0"] - 0.08) if which == "t0" else words[k + n - 1]["t1"] + 0.14
    raise SystemExit(f"bad time {v}")

def propose(a):
    P = paths(a.property); s = sources(a.property)[a.id]
    txt = media.path(s["transcript"]).with_suffix("").with_suffix(".txt")
    print(txt.read_text() if txt.exists() else "")
    held = [w for w in words_of(a.property, a.id) if w["t1"] - w["t0"] > 1.0]   # a held word ("how" for 3 s) is one long word to every step
    if held: print("\nheld words (over 1 s; whisper also stretches a word over the pause before it, so listen): " +
                   ", ".join(f"\"{w['w']}\" {w['t0']:.2f}-{w['t1']:.2f}" for w in held))
    print(f"\nframe sheet: {s['sheet']}")
    cl = P["data"] / f"{a.id}.cutlist.json"
    if not cl.exists():
        json.dump({"source": a.id, "clips": []}, open(cl, "w"), indent=1)
        print(f"wrote skeleton {cl}")
    else:
        print(f"cutlist: {cl}")

# ---------------------------------------------------------------- render
def font(b, px, bold=True):
    f = ImageFont.truetype(b["font"], px, index=b.get("font_index", 0))
    if b.get("font_variation") and bold:
        try: f.set_variation_by_name(b["font_variation"])
        except Exception: pass
    return f

def hexrgb(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

TAG = re.compile(r"\x01([^\x02]*)\x02")   # a caption word carrying a company mark: "\x01netlify\x02Netlify"
_marks = {}

def split_mark(w):
    m = TAG.match(w); return (m.group(1), w[m.end():]) if m else (None, w)

def mark_img(key, px):
    if (key, px) not in _marks:
        reg = json.load(open(HERE / "brand" / "logos" / "logos.json"))["logos"]
        _marks[(key, px)] = Image.open(HERE / "brand" / "logos" / reg[key.lower()]["mark"]).convert("RGBA").resize((px, px), Image.LANCZOS)
    return _marks[(key, px)]

def word_w(d, f, w):
    """Measured width of a caption word, its mark (a square the size of the type, plus a gap) included."""
    key, t = split_mark(w); return d.textlength(t, font=f) + (f.size * 1.2 if key else 0)

def wrap_words(d, f, words, maxw, max_lines):
    """Greedy lines by measured width; returns lines (lists of words) or None if it needs more than max_lines."""
    sp = d.textlength(" ", font=f); lines, cur, cw = [], [], 0
    for w in words:
        ww = word_w(d, f, w)
        if cur and cw + sp + ww > maxw:
            lines.append(cur); cur, cw = [w], ww
        else:
            cur.append(w); cw = cw + sp + ww if cur[:-1] else ww
    if cur: lines.append(cur)
    return lines if len(lines) <= max_lines else None

UM = re.compile(r"^(u+m+|u+h+m+|u+h+|e+r+m+|h+m+)$")   # um, umm, uh, uhh, uhm, erm, hmm

def fnorm(w):
    """A word as the filler lists match it: lower case, letters only, any um / uh / hmm spelling folded to um or uh."""
    n = re.sub(r"[^a-z']", "", TAG.sub("", w).lower())
    if UM.match(n): return "uh" if re.fullmatch(r"u+h+", n) else "um"
    return n

# 'like' as a filler, not the verb or the comparison. The rule: "no likes or um". Cut by default with a real-word
# guard, and every one cut is printed at render so the editor can hear whether a real one went.
LIKE_VERB_BEFORE = {"i", "you", "we", "they", "he", "she", "people", "kids", "folks", "would", "look", "looks", "looked",
                    "looking", "sound", "sounds", "sounded", "feel", "feels", "felt", "feeling", "seem", "seems", "seemed",
                    "just", "something", "anything", "nothing", "everything", "more", "much", "less", "things", "stuff",
                    "don't", "didn't", "doesn't", "do", "does", "did", "really", "also", "exactly", "not", "what", "lot",
                    "most", "kind", "sort", "would've"}   # "I like", "looks like", "something like": the verb or the comparison
LIKE_OBJ_AFTER = {"this", "that", "these", "those", "him", "her", "them", "me", "us", "it", "you", "to", "what", "how",
                  "when", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "twenty",
                  "thirty", "fifty", "hundred", "thousand", "million"}   # "like this", "like to", "like 20"
LIKE_DET_AFTER = {"a", "an", "the", "my", "your", "his", "our", "their"}
LIKE_LINK_BEFORE = {"and", "so", "then", "but", "or", "because"}   # "and then like the whole room": filler before a noun

def like_is_filler(words, i):
    """True when words[i] ('like') is a filler. Cut: "like," ; a clause-opening "Like I said"; "was like really good";
    "and then like the whole room". Kept: "I like", "would like", "looks like", "something like", "like this", "like to",
    "like 20", "it's like a tool" (a comparison: be + like + a noun stays)."""
    w = words[i]["w"].rstrip(); prev = words[i - 1]["w"].rstrip() if i > 0 else ""
    if w.endswith(","): return True
    nxt = words[i + 1]["w"].strip() if i + 1 < len(words) else ""; n = fnorm(nxt)
    if n in LIKE_OBJ_AFTER or re.match(r"[$\d]", nxt): return False
    if nxt[:1].isupper() and n != "i": return False   # "places like Paris and Rome": an example before a name
    if not prev or prev.endswith((",", ".", "?", "!")): return True
    p = fnorm(prev)
    if p in LIKE_VERB_BEFORE or p.endswith("'d"): return False
    if n in LIKE_DET_AFTER: return p in LIKE_LINK_BEFORE
    return True

def is_filler(words, i, singles):
    """The one-word half of the caption drop and the audio cut, shared so the two always agree."""
    nw = fnorm(words[i]["w"])
    if nw == "like": return ("like" in singles and like_is_filler(words, i)) or words[i]["w"].rstrip().endswith(",")
    return nw in singles

def drop_fillers(words, fillers):
    """Drop caption fillers (audio untouched): single tokens and two-word phrases from the brand list; 'like' by
    like_is_filler when it is on the list, else only when it ends a comma clause."""
    if not fillers: return words
    norm = fnorm
    singles = {norm(f) for f in fillers if " " not in f}; pairs = {tuple(norm(x) for x in f.split()) for f in fillers if " " in f}
    out, i = [], 0
    while i < len(words):
        w = words[i]; nw = norm(w["w"])
        if i + 1 < len(words) and (nw, norm(words[i + 1]["w"])) in pairs:
            i += 2; continue
        if is_filler(words, i, singles):
            i += 1; continue
        if out and nw and norm(out[-1]["w"]) == nw and not out[-1]["w"].rstrip().endswith((".", "?", "!")):   # stutter: "it's it's", "I I"; never across a sentence end ("through it. It allows")
            out[-1] = {**out[-1], "t1": w["t1"], "w": w["w"]}; i += 1; continue
        out.append(w); i += 1
    return out

def check_fillers(entries, where):
    """Filler entries are one- or two-word phrases (that is all drop_fillers and filler_spans match); a longer one would be accepted and never cut."""
    for f in entries or []:
        if not isinstance(f, str) or not f.split() or len(f.split()) > 2:
            raise SystemExit(f"{where}: filler entry {f!r} must be one or two words")

def phrase_words(b, W, cap, out_words):
    """Group timed words into caption phrases that fit max_lines at the brand size (measured, not counted)."""
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8))); f = font(b, cap["size_px"]); maxw = W - 2 * cap.get("side_margin_px", 70) - 70
    up = cap.get("case") == "upper"; n = cap["words_per_line"] * cap["max_lines"]
    out_words = drop_fillers(out_words, list(cap.get("drop_fillers", [])) + list(cap.get("_cut_words", [])))
    spans = [tuple(x) for x in cap.get("_comma_breaks", [])]
    inspan = lambda t: any(a <= t <= z for a, z in spans)
    phrases, cur = [], []
    for ow in out_words:
        t = ow["w"].upper() if up else ow["w"]
        if cur and spans and inspan(ow["t0"]) and not inspan(cur[-1][0]["t0"]):   # a comma_breaks span opens on its own caption
            phrases.append([x[0] for x in cur]); cur = []
        if cur and (len(cur) >= n or wrap_words(d, f, [x[1] for x in cur] + [t], maxw, cap["max_lines"]) is None):
            phrases.append([x[0] for x in cur]); cur = []
        cur.append((ow, t))
        end = ow["w"].rstrip().endswith((".", "?", "!")) or ((len(cur) >= cap["words_per_line"] or inspan(ow["t0"])) and ow["w"].rstrip().endswith(","))
        if end:
            phrases.append([x[0] for x in cur]); cur = []
    if cur: phrases.append([x[0] for x in cur])
    return phrases

def caption_png(b, W, H, cap, phrase, hi, path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    f = font(b, cap["size_px"]); lh = cap["line_height_px"]
    ws = [w.upper() if cap.get("case") == "upper" else w for w in phrase]
    lines = wrap_words(d, f, ws, W - 2 * cap.get("side_margin_px", 70) - 70, cap["max_lines"]) or [ws]
    sp = d.textlength(" ", font=f)
    widths = [[word_w(d, f, w) for w in ln] for ln in lines]
    bw = int(max(sum(wd) + sp * (len(wd) - 1) for wd in widths) + 70); bh = int(lh * len(lines) + 34)
    x0 = (W - bw) // 2; y0 = H - cap["bottom_margin_px"] - bh
    if cap.get("box"):
        # box_border [hex, px]: a hairline around the pill so it holds on a white page
        bdr = cap.get("box_border")
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=22, fill=tuple(b["colors"]["box"]),
                            outline=hexrgb(bdr[0]) if bdr else None, width=int(bdr[1]) if bdr else 0)
    acc = hexrgb(b["colors"][cap.get("highlight", "accent")]); txt = hexrgb(b["colors"]["text"])
    k = 0
    for li, (ln, wd) in enumerate(zip(lines, widths)):
        x = (W - (sum(wd) + sp * (len(wd) - 1))) / 2; y = y0 + 17 + li * lh
        for w, ww in zip(ln, wd):
            key, t = split_mark(w); x1 = x + ww + sp
            if key:   # the company's mark sits in the line just before its name, centred on the capitals
                px = f.size; top, bot = f.getbbox("H")[1], f.getbbox("H")[3]
                img.alpha_composite(mark_img(key, px), (int(x), int(y + (top + bot - px) / 2))); x += px * 1.2
            d.text((x, y), t, font=f, fill=acc + (255,) if k == hi else txt + (255,)); x = x1; k += 1
    img.save(path)

def pop_png(b, W, H, text, path, y=520, size=150, color="text", bg="accent", tilt=-4):
    """A one-word sticker: big type on a tilted accent block, for the word the line turns on (punchier Shorts)."""
    d0 = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    while True:   # whole words only; shrink the type until the widest line fits the canvas
        f = font(b, size); lines = textwrap.wrap(text.upper(), width=max(6, int(W / (0.62 * size))), break_long_words=False)
        if max(d0.textlength(ln, font=f) for ln in lines) <= W - 200 or size <= 60: break
        size -= 6
    lh = int(size * 1.08); tw = int(max(d0.textlength(ln, font=f) for ln in lines)); th = lh * len(lines)
    tile = Image.new("RGBA", (tw + 90, th + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(tile)
    d.rounded_rectangle([0, 0, tile.width - 1, tile.height - 1], radius=26, fill=hexrgb(b["colors"][bg]) + (255,))
    for i, ln in enumerate(lines):
        d.text(((tile.width - d.textlength(ln, font=f)) / 2, 22 + i * lh), ln, font=f, fill=hexrgb(b["colors"][color]) + (255,))
    tile = tile.rotate(tilt, resample=Image.BICUBIC, expand=True)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); img.alpha_composite(tile, ((W - tile.width) // 2, int(y)))
    img.save(path)

def broll_meta(f):
    """Displayed size of a B-roll file: phone clips carry a rotation tag that ffmpeg applies on decode.
    Same rule as probe(); 2026-11-04 this also learned 270 and the legacy rotate tag, which it had missed."""
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height:stream_tags=rotate:stream_side_data=rotation", "-of", "json", f])
    s = json.loads(r.stdout)["streams"][0]
    w, h = s["width"], s["height"]
    return {"width": h, "height": w} if abs(rotation(s)) in (90, 270) else {"width": w, "height": h}

def text_card(b, W, H, text, sub, path, top=None, size=None, color="text", bg=None):
    img = Image.new("RGBA", (W, H), bg or (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    f = font(b, size or b["hook"]["size_px"]); col = hexrgb(b["colors"][color])
    lines = textwrap.wrap(text, width=max(8, int(W / (0.55 * f.size))))
    lh = int(f.size * 1.18); th = lh * len(lines)
    y = top if top is not None else (H - th) // 2
    for i, ln in enumerate(lines):
        lw = d.textlength(ln, font=f)
        if bg is None: d.rounded_rectangle([(W - lw) / 2 - 26, y + i * lh - 8, (W + lw) / 2 + 26, y + (i + 1) * lh + 2], radius=18, fill=tuple(b["colors"]["box"]))
        d.text(((W - lw) / 2, y + i * lh), ln, font=f, fill=col + (255,))
    if sub:
        f2 = font(b, int(f.size * 0.45), bold=False); lw = d.textlength(sub, font=f2); ys = y + th + 30
        if bg is None:  # name card over video: the sub gets its own pill, or it vanishes on a light frame
            d.rounded_rectangle([(W - lw) / 2 - 18, ys - 6, (W + lw) / 2 + 18, ys + int(f2.size * 1.25)], radius=14, fill=tuple(b["colors"]["box"]))
        d.text(((W - lw) / 2, ys), sub, font=f2, fill=hexrgb(b["colors"]["text_dim"]) + (255,))
    img.save(path)

def sketch_order(im, width, corner="bottom-left", last=()):
    """Ink pixels in the order a hand would draw them: one continuous pen path. Ink is grouped into small cells,
    the pen starts at the cell nearest the chosen corner and always moves to the nearest unvisited cell, preferring
    to keep its direction, so each line is traced end to end instead of every line filling in at once.
    `last` is a list of regions ([x0, y0, x1, y1] as fractions of the drawing, with an optional 5th entry naming
    the start corner) drawn after everything else, in order: the hand and pen go on last, ending on the pen tip.
    Returns (w, h, order array, n, LA array, pixel time array in 0..1 with pen lifts and per-stroke easing)."""
    import numpy as np
    im = im.convert("LA"); im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    L = np.array(im)[:, :, 0].astype(int); A = np.array(im)[:, :, 1].astype(int)
    ink = (A > 60) & (L < 150); h, w = ink.shape
    cs = 4; cells = {}
    ys, xs = np.nonzero(ink)
    for y, x in zip(ys.tolist(), xs.tolist()):
        cells.setdefault((y // cs, x // cs), []).append((y, x))
    keys = list(cells)
    if not keys:   # no ink (blank or too light a drawing): nothing to trace, the card shows its background only
        return w, h, np.full((h, w), -1, dtype=np.int32), 0, np.array(im), np.zeros(0)
    pts = np.array([(k[1] * cs + cs / 2, k[0] * cs + cs / 2) for k in keys], dtype=float)  # (x, y)
    # groups: 0 = everything not in a `last` region; i = the i-th `last` region (later regions win)
    group = np.zeros(len(keys), dtype=int)
    for gi, reg in enumerate(last, 1):
        x0, y0, x1, y1 = reg[:4]
        inside = (pts[:, 0] >= x0 * w) & (pts[:, 0] <= x1 * w) & (pts[:, 1] >= y0 * h) & (pts[:, 1] <= y1 * h)
        group[inside] = gi
    def start_xy(c):
        return (0 if "left" in c else w, h if "bottom" in c else 0)
    path, jumps, gids = [], [], []
    for gi in range(len(last) + 1):
        idx = np.nonzero(group == gi)[0]
        if len(idx) == 0: continue
        c = corner if gi == 0 else (last[gi - 1][4] if len(last[gi - 1]) > 4 else "right")
        cx, cy = start_xy(c)
        if gi > 0 and c == "right": cx, cy = w, pts[idx, 1].mean()
        unvisited = np.ones(len(idx), dtype=bool); sub = pts[idx]
        cur = int(np.argmin((sub[:, 0] - cx) ** 2 + (sub[:, 1] - cy) ** 2)); d = np.array([0.0, 0.0]); first = True
        for _ in range(len(idx)):
            path.append(int(idx[cur])); gids.append(gi); unvisited[cur] = False
            if not unvisited.any(): break
            v = sub - sub[cur]; dist = np.sqrt((v ** 2).sum(1)); dist[~unvisited] = 1e9
            if np.linalg.norm(d) > 0:   # straight-ahead bias within reach: a pen keeps going along the line it is on
                cosang = (v @ d) / (np.linalg.norm(d) * np.maximum(dist, 1e-6)); score = dist * (1.25 - 0.5 * np.clip(cosang, -1, 1))
            else: score = dist.copy()
            score[~unvisited] = 1e9; nxt = int(np.argmin(score))
            jumps.append(float(dist[nxt]) if dist[nxt] < 1e8 else 0.0)
            if dist[nxt] < cs * 3: d = 0.6 * d + 0.4 * (sub[nxt] - sub[cur])
            else: d = np.array([0.0, 0.0])
            cur = nxt
        jumps.append(0.0)
    # timing: one unit per cell, a pen lift (pause) when the pen jumps to another line, a longer lift between groups,
    # and each group eased (slow in, quick through the middle, slow out) like a hand working a stroke
    cost = np.ones(len(path))
    for i, j in enumerate(jumps[:len(path)]):
        if j > cs * 3: cost[i] += min(14.0, j / cs)
    for i in range(1, len(path)):
        if gids[i] != gids[i - 1]: cost[i] += 40.0
    gids = np.array(gids); tcell = np.zeros(len(path))
    totals = {g: cost[gids == g].sum() for g in set(gids.tolist())}; total = sum(totals.values()); t0 = 0.0
    for g in sorted(totals):
        m = gids == g; cum = np.cumsum(cost[m]) / totals[g]
        eased = cum * cum * (3 - 2 * cum)   # smoothstep
        tcell[m] = t0 + eased * (totals[g] / total); t0 += totals[g] / total
    order = np.full((h, w), -1, dtype=np.int32); n = 0; tpix = []
    for pi, ci in enumerate(path):
        for (y, x) in sorted(cells[keys[ci]]): order[y, x] = n; n += 1; tpix.append(tcell[pi])
    return w, h, order, n, np.array(im), np.array(tpix)

def sketch_card_frames(b, W, H, ec, outdir):
    """End card as a frame sequence: the brand drawing sketches itself on over sketch_s, then text and sub appear."""
    import numpy as np
    D = ec["drawing"]; src = Image.open(media.path(D["file"]))
    w, h, order, n, la, tpix = sketch_order(src, D.get("width_px", 600), D.get("corner", "bottom-left"), D.get("last", ()))
    ink = hexrgb(b["colors"].get(D.get("color", "text"))); bg = hexrgb(b["colors"][ec.get("bg", "accent")])
    dur = ec["duration_s"]; sk = D.get("sketch_s", 2.0); text_at = D.get("text_at_s", sk * 0.85)
    size = ec.get("size_px", int(b["hook"]["size_px"] * 0.9)); d0 = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    while size > 30 and d0.textlength(ec["text"], font=font(b, size)) > W - 140: size -= 2  # fit the URL inside the frame
    f = font(b, size); f2 = font(b, int(f.size * 0.45), bold=False)
    col = hexrgb(b["colors"][ec.get("color", "text")]); dim = hexrgb(b["colors"]["text_dim"])
    x0 = (W - w) // 2; y0 = D.get("top_px", 150)
    frames = int(round(dur * FPS)); outdir.mkdir(parents=True, exist_ok=True)
    for i in range(frames):
        t = i / FPS; p = min(1.0, t / sk)
        img = Image.new("RGB", (W, H), bg)
        done = np.zeros(n + 1, dtype=bool); done[:n] = tpix <= p + 1e-9
        alpha = np.where((order >= 0) & done[np.clip(order, 0, n)], la[:, :, 1], 0).astype(np.uint8)
        layer = Image.new("RGBA", (w, h), ink + (0,)); layer.putalpha(Image.fromarray(alpha))
        img.paste(layer, (x0, y0), layer)
        if t >= text_at:
            d = ImageDraw.Draw(img); y = y0 + h + D.get("gap_px", 60)
            lw = d.textlength(ec["text"], font=f); d.text(((W - lw) / 2, y), ec["text"], font=f, fill=col)
            yy = y + int(f.size * 1.18) + 24
            for k2, line in enumerate([ec.get("sub"), ec.get("sub2")]):
                if not line: continue
                f3 = f2 if k2 == 0 else font(b, int(f2.size * 0.9), bold=False); col2 = col if k2 == 0 else dim
                for ln in textwrap.wrap(line, width=max(10, int((W - 140) / (0.52 * f3.size)))):
                    lw = d.textlength(ln, font=f3); d.text(((W - lw) / 2, yy), ln, font=f3, fill=col2); yy += int(f3.size * 1.3)
                yy += 10
        img.save(outdir / f"{i:04d}.png")
    return frames

def pill_text_png(b, W, H, lines, path, x=60, y=None, sizes=(54, 36), colors=("text", "text_dim"), bottom=None):
    """Left-aligned pill with one or two lines (name over site), at (x, y) or with its bottom edge at `bottom`."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    fs = [font(b, sizes[i], bold=(i == 0)) for i in range(len(lines))]
    lhs = [int(f.size * 1.22) for f in fs]; tw = max(d.textlength(t, font=f) for t, f in zip(lines, fs))
    pad = 26; bw = int(tw + 2 * pad); bh = int(sum(lhs) + 2 * 16)
    if y is None: y = (bottom - bh) if bottom is not None else 70
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=20, fill=tuple(b["colors"]["box"]))
    yy = y + 14
    for t, f, lh, c in zip(lines, fs, lhs, colors):
        d.text((x + pad, yy), t, font=f, fill=hexrgb(b["colors"][c]) + (255,)); yy += lh
    img.save(path)

def stamp_png(b, W, H, when, path, x_right=60, y=60):
    """The date as a badge, top-right, for the whole clip: the year large over the month and day, paper on the accent.
    `when` is a card_sub like "October 17, 2025"; anything that does not parse is drawn as one line."""
    import datetime
    try: dt = datetime.datetime.strptime(when, "%B %d, %Y"); lines = [str(dt.year), dt.strftime("%b %-d")]
    except ValueError: lines = [when]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    fs = [font(b, 84), font(b, 40, bold=False)][:len(lines)]
    tw = max(d.textlength(t, font=f) for t, f in zip(lines, fs)); lhs = [int(f.size * 1.1) for f in fs]
    pad = 28; bw = int(tw + 2 * pad); bh = int(sum(lhs) + 2 * 18); x = W - x_right - bw
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=20, fill=hexrgb(b["colors"]["accent"]) + (240,))
    yy = y + 14
    for t, f, lh in zip(lines, fs, lhs):
        d.text((x + (bw - d.textlength(t, font=f)) / 2, yy), t, font=f, fill=hexrgb(b["colors"]["paper"]) + (255,)); yy += lh
    img.save(path)

def mention_tags(words, skip=()):
    """Mark each company named in the timed caption words (brand/logos/logos.json): the first word of every mention
    gets the company's key, so the caption draws its mark inline where the name is read."""
    reg = json.load(open(HERE / "brand" / "logos" / "logos.json"))["logos"]
    text, starts = "", []
    for w in words:
        starts.append(len(text)); text += re.sub(r"[^a-z0-9' -]", "", w["w"].lower()) + " "
    tags = {}
    for key, lg in reg.items():
        if key in skip: continue
        for p in lg["match"]:
            for m in re.finditer(p, text):
                tags.setdefault(max(i for i, st in enumerate(starts) if st <= m.start()), key)
    return tags

def caption_top(b, W, H, cap):
    """Top edge of the caption box, for placing a lower third above it."""
    return H - cap["bottom_margin_px"] - (cap["line_height_px"] * cap["max_lines"] + 34)

def logo_img(b, width):
    im = Image.open(media.path(b["logo"]["file"])).convert("RGBA")
    return im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)

def logo_png(b, W, H, path):
    """Persistent corner logo on a soft white pill so it reads on busy frames and vanishes into white ones."""
    L = b["logo"]; img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    lg = logo_img(b, L.get("width_px", 300)); x, y = L.get("x", 60), L.get("y", 70); pad = 18
    d.rounded_rectangle([x - pad, y - pad, x + lg.width + pad, y + lg.height + pad], radius=20, fill=(255, 255, 255, int(255 * L.get("pill_opacity", 0.82))))
    if L.get("opacity", 1.0) < 1.0:
        a = lg.getchannel("A").point(lambda v: int(v * L["opacity"])); lg.putalpha(a)
    img.alpha_composite(lg, (x, y)); img.save(path)

def logo_card(b, W, H, sub, path):
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255)); d = ImageDraw.Draw(img)
    lg = logo_img(b, int(W * 0.72)); y = (H - lg.height) // 2 - 60
    img.alpha_composite(lg, ((W - lg.width) // 2, y))
    if sub:
        f2 = font(b, 52, bold=False); lw = d.textlength(sub, font=f2)
        d.text(((W - lw) / 2, y + lg.height + 70), sub, font=f2, fill=hexrgb(b["colors"]["accent2"]) + (255,))
    img.save(path)

def window_for(seg, meta, ratio):
    sw, sh = meta["width"], meta["height"]
    w = seg.get("window", "center")
    if isinstance(w, list): return [int(v) for v in w]
    h = sh; ww = int(round(h * ratio))
    if ww > sw: ww = sw; h = int(round(sw / ratio))
    cx = sw / 2 if w == "center" else float(w["cx"])
    cy = sh / 2 if not isinstance(w, dict) else float(w.get("cy", sh / 2))
    x = int(min(max(0, cx - ww / 2), sw - ww)); y = int(min(max(0, cy - h / 2), sh - h))
    return [x, y, ww, h]

def pan_expr(keys, k, a):
    """ffmpeg expression for coordinate k (1 = x, 2 = y) of a keyframed pan, piecewise linear, for a cut starting at source time a."""
    keys = sorted(keys); T = f"({a:.3f}+t)"
    def seg_expr(i):
        (ta, *pa), (tb, *pb) = keys[i], keys[i + 1]; va, vb = pa[k - 1], pb[k - 1]
        if tb <= ta: return f"{vb}"
        return f"({va}+({vb}-{va})*({T}-{ta:.3f})/{tb - ta:.3f})"
    expr = f"{keys[-1][k]}"
    for i in range(len(keys) - 2, -1, -1):
        expr = f"if(lt({T},{keys[i + 1][0]:.3f}),{seg_expr(i)},{expr})"
    return f"'{expr}'"

def filler_spans(words, fillers, verbatim=(), env=None):
    """Source-time spans of filler words (the caption drop's list and 'like' rule), for cutting them out of the audio too.
    verbatim: the prompted pass's words (<id>.verbatim.json, shorts.py umpass); the plain transcript holds almost no ums
    (2 in 5,527 words, 11/11), so the um and uh tokens come from there. env: a cutedge.Env over the stretch; under edge
    rule v2 each span is then measured from the audio between its neighbours (Env.extent), and a filler that runs into
    a neighbouring word, or that does not sound at all, is left in (words win). Returns [(a, b, label)] sorted."""
    norm = fnorm
    singles = {norm(f) for f in fillers if " " not in f}; pairs = {tuple(norm(x) for x in f.split()) for f in fillers if " " in f}
    measure = env is not None and cutedge.V2 and env.ok
    def span(ws, i0, i1):
        a = ws[i0]["t0"]; b = ws[i1]["t1"]
        if measure:
            lo = (ws[i0 - 1]["t0"] + ws[i0 - 1]["t1"]) / 2 if i0 > 0 else a - 0.3
            hi = (ws[i1 + 1]["t0"] + ws[i1 + 1]["t1"]) / 2 if i1 + 1 < len(ws) else b + 0.3
            lo, hi = max(lo, a - 0.3), min(hi, b + 0.3)
            x = env.extent(a, b, lo, hi)
            if x is None or x[0] <= lo + cutedge.HOP or x[1] >= hi - cutedge.HOP: return None
            a, b = x
        else:   # whisper word ends overlap the next word's start, so never cut into a neighbour
            if i0 > 0: a = max(a, ws[i0 - 1]["t1"])
            if i1 + 1 < len(ws): b = min(b, ws[i1 + 1]["t0"] - 0.04)
        return (a, b, " ".join(norm(w["w"]) for w in ws[i0:i1 + 1])) if b - a > 0.08 else None
    spans, i = [], 0
    while i < len(words):
        nw = norm(words[i]["w"])
        if i + 1 < len(words) and (nw, norm(words[i + 1]["w"])) in pairs:
            sp = span(words, i, i + 1); spans.append(sp) if sp else None; i += 2; continue
        if is_filler(words, i, singles):
            sp = span(words, i, i); spans.append(sp) if sp else None
        i += 1
    for j, w in enumerate(verbatim):
        if norm(w["w"]) in ("um", "uh") and norm(w["w"]) in singles:
            sp = span(verbatim, j, j)
            if sp and not any(x[0] < sp[1] and x[1] > sp[0] for x in spans): spans.append(sp)
    return sorted(spans)

def subranges(words, t0, t1, gap, pad=0.12, cut_spans=()):
    """Split [t0,t1] around speech pauses longer than gap seconds, and around any cut_spans (filler words)."""
    ws = [w for w in words if w["t0"] >= t0 - 0.02 and w["t1"] <= t1 + 0.02]
    if not ws: return [(t0, t1)]
    out = []; a = t0
    for p, n in zip(ws, ws[1:]):
        if n["t0"] - p["t1"] > gap:
            out.append((a, p["t1"] + pad)); a = max(p["t1"] + pad, n["t0"] - pad)
    out.append((a, t1))
    for (ca, cb) in sorted(cut_spans):
        nxt = []
        for (x, y) in out:
            if cb <= x or ca >= y: nxt.append((x, y)); continue
            if ca > x: nxt.append((x, ca))
            if cb < y: nxt.append((cb, y))
        out = nxt
    return [(x, y) for x, y in out if y - x > 0.25]

def edge_words(words, a, b):
    """The words whose middle falls in [a, b]: what a snapped edge took in (or let go)."""
    return " ".join(w["w"] for w in words if a <= (w["t0"] + w["t1"]) / 2 <= b)

def snap_ranges(cid, si, srcf, words, ranges, cont_in, cont_out, speech_cuts=(), meant=False):
    """cutedge.snap_ranges plus one line per edge that moved, was not cut, or still sits in a word. Returns (ranges,
    horizons, meant_count): a segment marked "meant": true lets its hard cuts through and each one is counted."""
    out, rep, hs = cutedge.snap_ranges(srcf, words, ranges, cont_in=cont_in, cont_out=cont_out, speech_cuts=speech_cuts, horizons=True)
    n_meant = 0
    for t, t2, side, kind, rel, note in rep:
        if kind == "continuous": continue
        took = edge_words(words, min(t, t2), max(t, t2)) if abs(t2 - t) >= 0.1 else ""
        moved = f"{t:.2f} -> {t2:.2f} ({(t2 - t) * 1000:+.0f} ms, {kind} {rel:.0f} dB)" if abs(t2 - t) >= 0.005 else f"{t:.2f} ({kind} {rel:.0f} dB)"
        line = f"{cid} seg {si} {side:3s} {moved}" + (f", takes in \"{took}\"" if took and (t2 > t) == (side == "out") else
                                                        f", lets go of \"{took}\"" if took else "") + (f"; {note}" if note else "")
        if kind in cutedge.BAD and meant:
            n_meant += 1; print(f"meant {line}: a hard cut, marked meant in the cutlist")
        elif kind in cutedge.BAD:
            print(f"WARNING cut inside a word: {line}. No silence within reach: move this {'t1' if side == 'out' else 't0'} or mark the segment \"meant\": true.")
        elif kind == "unmeasurable":
            print(f"WARNING cut not measured (audio unreadable): {line}")
        elif note or abs(t2 - t) >= 0.005 or kind == "tight":
            print(f"snap {line}")
    return out, hs, n_meant

def render_clip(prop, sid, clip, b, meta, P, words):
    W, H, ratio = LAYOUTS[clip.get("layout", "9x16-crop")]
    cap = {**b["caption"], **clip.get("caption", {}), "_cut_words": clip.get("cut_words", []), "_comma_breaks": clip.get("comma_breaks", [])}
    work = P["tmp"] / clip["id"]; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
    srcf = media.path(sources(prop)[sid]["file"]); reads = [media.stamp(srcf)]
    segs, off, out_words, manifest, zi, prev_end = [], 0.0, [], [], 0, -1.0
    gap = clip.get("pause_cut", 0.35)
    row = sources(prop)[sid]; people = [x.strip() for x in (row.get("people") or "").split(",") if x.strip()]
    own = all(x == b.get("name") for x in people)   # his own take (guests keep their ums unless the clip says so)
    bf = b.get("cut_fillers")   # brand: true, or the list of words cut from the AUDIO (JC 11/12: um, uh, filler like)
    cut_f = clip.get("cut_fillers", bool(bf) and own)
    verbatim = verbatim_of(prop, sid) if cut_f else []
    if cut_f and not verbatim: print(f"note {clip['id']}: no prompted um pass for {sid} (shorts.py umpass {sid} --property {prop}); only the transcript's fillers can be cut")
    fills, n_meant = [], 0   # (a, b, label, made) per filler span, for the report
    for si, seg in enumerate(clip["segments"]):
        t0, t1 = resolve_t(words, seg["t0"], "t0"), resolve_t(words, seg["t1"], "t1")
        x, y, w, h = window_for(seg, meta, ratio)
        pan = seg.get("pan") or (seg.get("pan_to") and [[t0, x, y], [t1, seg["pan_to"][0], seg["pan_to"][1]]])
        fill_list = (list(bf) if isinstance(bf, list) else list(cap.get("drop_fillers", []))) + list(clip.get("cut_words", []))
        spans = ()
        if cut_f:
            near = lambda ws: [w for w in ws if t0 - 0.5 <= w["t0"] and w["t1"] <= t1 + 0.5]
            env = cutedge.Env(srcf, t0 - 0.5, t1 + 0.5) if cutedge.V2 else None
            spans = [x for x in filler_spans(near(words), fill_list, near(verbatim), env) if t0 < x[0] and x[1] < t1]
        cuts = [(x[0], x[1]) for x in spans]
        if seg.get("image") is not None:
            if not isinstance(seg["image"], str) or not media.path(seg["image"]).is_file():
                raise SystemExit(f"{clip['id']} segment {si}: image not found: {seg['image']!r}")
        if seg.get("stack") is not None and "panels" not in seg["stack"]:
            st = seg["stack"]
            for key in ("top", "bottom"):
                if not (isinstance(st.get(key), list) and len(st[key]) == 4):
                    raise SystemExit(f"{clip['id']} segment {si}: stack needs \"{key}\": [x, y, w, h] (or \"panels\")")
            if not (isinstance(st.get("split", 0.5), (int, float)) and 0 < st.get("split", 0.5) < 1):
                raise SystemExit(f"{clip['id']} segment {si}: stack split {st.get('split')!r} must be inside (0, 1)")
        if gap: ranges = subranges(words, t0, t1, gap, pad=clip.get("pause_pad", 0.12), cut_spans=cuts)
        elif cuts: ranges = subranges(words, t0, t1, float("inf"), cut_spans=cuts)   # pause_cut off: only the filler spans come out
        else: ranges = [(t0, t1)]
        if clip.get("snap", True):   # every cut edge lands in silence or says why not (cutedge.py; an earlier cut clipped words)
            nxt0 = resolve_t(words, clip["segments"][si + 1]["t0"], "t0") if si + 1 < len(clip["segments"]) else None
            ranges, hz, nm = snap_ranges(clip["id"], si, srcf, words, ranges, cont_in=abs(ranges[0][0] - prev_end) < 0.02,
                                 cont_out=nxt0 is not None and abs(ranges[-1][1] - nxt0) < 0.02,
                                 speech_cuts=list(cuts), meant=bool(seg.get("meant")))
            n_meant += nm   # only filler spans are deliberately-removable speech; an authored pause cut gets no exemption from the voiced-audio check
            # per-segment "snap_out": false keeps the authored t1 exactly: for a 20 ms gap that snapping would slide past into
            # the next word (a speaker's "...who made it. And"); the other edges still snap
            if seg.get("snap_out") is False and ranges: ranges[-1] = (ranges[-1][0], t1)
            if seg.get("snap_in") is False and ranges: ranges[0] = (t0, ranges[0][1])   # the mirror: a pinned start ("Um,| and like you": 50 ms of gap)
        else: hz = [(None, None)] * len(ranges)
        fills += [(x[0], x[1], x[2], not any(r0 < (x[0] + x[1]) / 2 < r1 for r0, r1 in ranges)) for x in spans]
        seg_total, seg_done = sum(c - a for a, c in ranges), 0.0   # an image scroll runs on across the pause cuts
        if seg.get("broll"):   # cutaway: the picture comes from another file, the audio stays the source's
            br = seg["broll"]; bf = media.path(br["file"])
            if not bf.is_file(): raise SystemExit(f"{clip['id']} segment {si}: broll not found: {br['file']!r}")
            reads.append(media.stamp(br["file"])); x, y, w, h = window_for({"window": br.get("window", "center")}, broll_meta(bf), ratio)
        for ri, (a, c) in enumerate(ranges):
            fitted = abs(w / h - ratio) > 0.01
            z = 1.15 if (clip.get("zoom", True) and seg.get("zoom", not fitted and not pan) and zi % 2 == 1) else 1.0; zi += 1
            if seg.get("broll"):
                sp = float(br.get("speed", 1.0)); bt = float(br.get("at", 0.0)) + seg_done * sp; seg_done += c - a
                vf = (f"setpts=(PTS-STARTPTS)/{sp}," if sp != 1 else "") + f"crop={w}:{h}:{x}:{y}"
                extra_in = ["-ss", f"{bt:.3f}", "-i", bf]
            elif seg.get("image"):   # B-roll: a tall screenshot (a site) scrolling down slowly over the cut; audio is the source
                img = Image.open(media.path(seg["image"])); reads.append(media.stamp(seg["image"])); iw, ih = img.size; sc = W / iw; sh = int(ih * sc)
                travel = max(0, sh - H); tot = max(seg_total, 0.1)
                vf = (f"scale={W}:{sh}:flags=lanczos,crop={W}:{H}:0:'min({travel},{travel}*(t+{seg_done:.3f})/{tot:.3f})',fps={FPS},format=yuv420p")
                seg_done += c - a
                z = 1.0; extra_in = ["-loop", "1", "-i", media.path(seg["image"])]
            elif seg.get("stack"):   # overview on top, close-up below, each panel covers its band and is cropped to it: for a line too wide for the window
                st = seg["stack"]; extra_in = []
                if "panels" in st:
                    panels = st["panels"]
                else:
                    split = int(H * st.get("split", 0.5))
                    panels = [{"from": "freeze" if st.get("freeze_at") is not None else "live", "crop": st["top"], "h": split},
                              {"from": "live", "crop": st["bottom"], "h": H - split}]
                if st.get("freeze_at") is not None:
                    fz = work / f"freeze{len(segs):02d}.png"
                    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{st['freeze_at']:.3f}", "-i", srcf, "-frames:v", "1", fz])
                    extra_in = ["-loop", "1", "-i", str(fz)]
                nlive = sum(1 for q in panels if q["from"] == "live"); nfz = len(panels) - nlive
                parts = [f"[0:v]split={nlive}" + "".join(f"[l{i}]" for i in range(nlive)) + ";"] if nlive > 1 else ["[0:v]null[l0];"]
                if nfz > 1: parts.append(f"[1:v]split={nfz}" + "".join(f"[f{i}]" for i in range(nfz)) + ";")
                elif nfz == 1: parts.append("[1:v]null[f0];")
                li = fi = 0; labels = []
                for k, q in enumerate(panels):
                    if q["from"] == "live": src_lbl = f"[l{li}]"; li += 1
                    else: src_lbl = f"[f{fi}]"; fi += 1
                    cx, cy, cw, ch = q["crop"]; ph = int(q["h"])
                    parts.append(f"{src_lbl}crop={cw}:{ch}:{cx}:{cy},scale={W}:{ph}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{ph}[p{k}];")
                    labels.append(f"[p{k}]")
                parts.append("".join(labels) + f"vstack=inputs={len(panels)},fps={FPS},format=yuv420p")
                vf = "".join(parts)
                z = 1.0
            # setpts first: with audio in the cut, ffmpeg starts the clock at the audio, so the first picture can sit up to
            # 33 ms late and fps= shows it twice: a one-frame freeze at a jump cut
            elif pan:   # keyframed window position [[source_t, x, y], ...], linear between keys; t in the expr is relative to the cut
                vf = f"setpts=PTS-STARTPTS,crop={w}:{h}:{pan_expr(pan, 1, a)}:{pan_expr(pan, 2, a)}"
            else:
                vf = f"setpts=PTS-STARTPTS,crop={w}:{h}:{x}:{y}"
            if z > 1: vf += f",crop=iw/{z}:ih/{z}:(iw-iw/{z})/2:(ih-ih/{z})/2"
            if seg.get("stack") or seg.get("image"):
                pass
            elif abs(w / h - ratio) > 0.01:   # window is not the canvas shape: fit it and pad with the segment's fill colour
                fill = seg.get("fill", "#FFFFFF"); ypad = "0" if seg.get("anchor", "top") == "top" else "(oh-ih)/2"
                vf += f",scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:{ypad}:color={fill}"
            else:
                vf += f",scale={W}:{H}:flags=lanczos"
            if not seg.get("stack") and not seg.get("image"): vf += f",fps={FPS},format=yuv420p"
            vf += f",scale={W}:{H},setsar=1"   # every cut lands on the exact canvas so the concat filter never sees a mismatch
            dur = c - a
            # a cut inside continuous speech (this cut starts where the last one ended) gets no fade: a 40 ms dip mid-line is audible
            nxt_t0 = resolve_t(words, clip["segments"][si + 1]["t0"], "t0") if si + 1 < len(clip["segments"]) else None
            fin = "" if abs(a - prev_end) < 0.02 else "afade=t=in:st=0:d=0.04,"
            fout = "" if (nxt_t0 is not None and c == ranges[-1][1] and abs(c - nxt_t0) < 0.02) else f"afade=t=out:st={max(0, dur - 0.04):.3f}:d=0.04,"
            af = f"{fin}{fout}aresample=48000"; prev_end = c
            p = work / f"seg{len(segs):02d}.mp4"
            if seg.get("stack"):
                vopt = (extra_in + ["-filter_complex", vf + "[vo]", "-map", "[vo]", "-map", "0:a", "-shortest"])
            elif seg.get("broll"):   # the cutaway holds its last frame if it runs out before the line does
                vopt = (extra_in + ["-filter_complex", f"[1:v]{vf},tpad=stop_mode=clone:stop_duration={dur:.3f}[vo]", "-map", "[vo]", "-map", "0:a", "-t", f"{dur:.3f}"])
            elif seg.get("image"):
                vopt = (extra_in + ["-filter_complex", "[1:v]" + vf + "[vo]", "-map", "[vo]", "-map", "0:a", "-shortest"])
            else:
                vopt = ["-vf", vf]
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{c:.3f}", "-i", srcf] + vopt +
                ["-af", af, "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-c:a", "aac", "-b:a", "192k", "-ac", "2",
                 "-video_track_timescale", "90000", p])
            segs.append(p); manifest.append({"t0": round(a, 2), "t1": round(c, 2), "out": round(off, 2), "zoom": z, "window": [x, y, w, h], "seg": si,
                                             **({"h_in": round(hz[ri][0], 3)} if ri < len(hz) and hz[ri][0] is not None else {}),
                                             **({"h_out": round(hz[ri][1], 3)} if ri < len(hz) and hz[ri][1] is not None else {}),
                                             **({"meant": True} if seg.get("meant") else {})})
            for wd in words:
                # midpoint, not start: whisper often stretches a word back across the pause before it ("three" 132.18
                # when spoken at 132.88), so a start test drops an audible word; a plain overlap test lets in a word the
                # cut mostly removed (a speaker's "often").
                if seg.get("captions", True) and a <= (wd["t0"] + wd["t1"]) / 2 < c:
                    out_words.append({"t0": off + max(wd["t0"], a) - a, "t1": off + min(wd["t1"], c) - a, "w": wd["w"]})
            try: off += float(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", p]).stdout.strip())
            except ValueError: off += dur   # ffprobe prints N/A for some MP4s; the planned cut length is the next best offset
    total = off
    # end card as its own segment
    ec = (b.get("end_card") or {}) if clip.get("end_card", True) else None
    if ec is not None and clip.get("bumper"): ec = {**ec, "mode": "bumper", **clip["bumper"]}
    if ec and clip.get("end_sub"): ec = {**ec, "sub": clip["end_sub"]}   # the clip's own close line, e.g. the class URL
    if ec and ec.get("mode") == "bumper":
        # the projector end bumper (bumper/README.md), the standard close; rendered once per settings and cached
        import bumper
        url = ec.get("url") or (ec["text"] if re.fullmatch(r"[\w.-]+\.\w+(/\S*)?", ec.get("text", "")) else setting("bumper-url"))
        segs.append(bumper.render(ec.get("version", "paper"), url, bumper.LAYOUT_SIZE[clip.get("layout", "9x16-crop")]))
        print(f"{clip['id']}: end bumper {ec.get('version', 'paper')}, {url}")
        ec = None
    elif ec and prop in bumper_props():
        print(f"note: {clip['id']} closes on the old end card; the ruled close is the projector bumper (render --bumper VERSION, after the ask)")
    if ec and clip.get("site"):
        # headline stays the room; the sub names the session, the builder and their site; the URL is the third line
        src_meta = sources(prop)[sid]; when = src_meta.get("date", "")
        try:
            import datetime; when = datetime.date.fromisoformat(when).strftime("%B %-d")
        except Exception: pass
        ec = {**ec, "sub": f"From the {when} session: {clip.get('card', '')} on {clip['site']}", "sub2": ec["url"] if "url" in ec else setting("session-url")}
    if ec and ec.get("duration_s"):
        png = work / "endcard.png"; p = work / f"seg{len(segs):02d}.mp4"
        if ec.get("drawing"):
            fr = work / "endcard"; sketch_card_frames(b, W, H, ec, fr)
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", str(fr / "%04d.png"), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-t", f"{ec['duration_s']}", "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "14",
                 "-c:a", "aac", "-b:a", "192k", "-shortest", "-video_track_timescale", "90000", p])
        else:
            if ec.get("logo") and b.get("logo"):
                logo_card(b, W, H, ec.get("sub", ""), png)
            else:
                text_card(b, W, H, ec["text"], ec.get("sub", ""), png, size=ec.get("size_px", int(b["hook"]["size_px"] * 0.9)), color=ec.get("color", "text"),
                          bg=hexrgb(b["colors"][ec.get("bg", "accent")]) + (255,))
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", png, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-t", f"{ec['duration_s']}", "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "14",
                 "-c:a", "aac", "-b:a", "192k", "-shortest", "-video_track_timescale", "90000", p])
        segs.append(p)
    cat = work / "cat.mp4"
    if not segs: raise SystemExit(f"{clip['id']}: no segments to render (every cut came out empty and there is no end card)")
    ins = []
    for p in segs: ins.extend(["-i", str(p)])
    # each cut's audio is cut to its picture's length first: a cut's audio can run up to a frame past its last video
    # frame and concat starts the next cut after the LONGER stream. Belt and braces (Day 8, 11/8); the one-frame freeze
    # JC saw was the cut's first picture shown twice, fixed by setpts in the crop chain above
    def vdur(p):
        try: return float(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", str(p)]).stdout.strip())
        except ValueError: return None
    fc = ""
    for i, p in enumerate(segs):
        d = vdur(p)
        fc += (f"[{i}:a]apad,atrim=duration={d:.6f},asetpts=PTS-STARTPTS[sa{i}];" if d else f"[{i}:a]anull[sa{i}];")
    fc += "".join(f"[{i}:v][sa{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=1[v][a]"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + ins + ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-c:a", "aac", "-b:a", "192k", "-video_track_timescale", "90000", cat])
    # captions: phrases of words_per_line*max_lines, one png per highlighted word
    fixes = [(re.compile(p, re.I), r) for p, r in b.get("word_fixes", [])]
    cfix = clip.get("caption_text", {})
    for k in range(len(out_words) - 1):   # two-word fixes ("cloud code" -> "Claude Code") span adjacent timed words
        pair = out_words[k]["w"] + " " + out_words[k + 1]["w"]
        for pat, rep in fixes:
            if " " in pat.pattern and pat.search(pair):
                new = pat.sub(rep, pair).split(" ", 1)
                out_words[k]["w"] = new[0]; out_words[k + 1]["w"] = new[1] if len(new) > 1 else ""
        key = " ".join(re.sub(r"[^a-z0-9']", "", x.lower()) for x in (out_words[k]["w"], out_words[k + 1]["w"]))
        if key in cfix:   # a two-word caption_text key ("write a": "Rite of") spans adjacent timed words the same way
            new = cfix[key].split(" ", 1); out_words[k]["w"] = new[0]; out_words[k + 1]["w"] = new[1] if len(new) > 1 else ""
    out_words = [w for w in out_words if w["w"]]
    merged = []   # whisper splits "67 %" and "full -blown": glue a bare % or a leading-hyphen piece onto the previous word
    for w in out_words:
        if merged and (w["w"] in ("%",) or (w["w"].startswith("-") and len(w["w"]) > 1)):
            merged[-1] = {**merged[-1], "w": merged[-1]["w"] + w["w"], "t1": w["t1"]}
        else: merged.append(w)
    out_words = merged
    for ow in out_words:
        t = ow["w"]
        for pat, rep in fixes:
            if " " not in pat.pattern: t = pat.sub(rep, t)
        rep = cfix.get(re.sub(r"[^a-z0-9']", "", t.lower()))
        if rep is not None and not re.search(r"[.,?!;:]$", rep): rep += re.search(r"[.,?!;:]*$", t).group()   # keep the comma
        ow["w"] = rep if rep is not None else t
    if b.get("mention_logos") and clip.get("logos", True):
        for wi, key in mention_tags(out_words, skip=clip.get("logos_skip", [])).items():
            out_words[wi] = {**out_words[wi], "w": f"\x01{key}\x02" + out_words[wi]["w"]}
    phrases = phrase_words(b, W, cap, out_words)
    inputs = ["-i", cat]; chain = []; idx = 1
    for pi, ph in enumerate(phrases):
        texts = [w["w"] for w in ph]
        for k, w in enumerate(ph):
            png = work / f"cap{pi:03d}_{k}.png"; caption_png(b, W, H, cap, texts, k, png)
            # the last word's card holds a beat after the phrase, but never into the next phrase's first word
            nxt = phrases[pi + 1][0]["t0"] if pi + 1 < len(phrases) else float("inf")
            a = w["t0"] if k else ph[0]["t0"]; c = ph[k + 1]["t0"] if k + 1 < len(ph) else min(ph[-1]["t1"] + 0.25, nxt - 0.02, total)   # never onto the end card
            inputs += ["-i", png]; chain.append((idx, a, c)); idx += 1
    if b.get("logo") and clip.get("logo", True):
        png = work / "logo.png"; logo_png(b, W, H, png)
        inputs += ["-i", png]; chain.append((idx, 0.0, total)); idx += 1
    if clip.get("hook"):
        png = work / "hook.png"; text_card(b, W, H, clip["hook"], "", png, top=clip.get("hook_top", b["hook"]["top_margin_px"]), color=b["hook"].get("color", "text"))
        inputs += ["-i", png]; chain.append((idx, 0.0, clip.get("hook_s", b["hook"]["duration_s"]))); idx += 1
    # pop words: a sticker on the word the line turns on, from that word to the end of its segment (or "for" seconds)
    for si, seg in enumerate(clip["segments"]):
        pp = seg.get("pop")
        ms = [m for m in manifest if m.get("seg") == si]
        if not pp or not ms: continue
        pp = {"text": pp} if isinstance(pp, str) else pp
        def to_out(t):
            for m in ms:
                if m["t0"] - 0.05 <= t <= m["t1"] + 0.05: return m["out"] + max(0.0, t - m["t0"])
            return ms[0]["out"]
        a = to_out(resolve_t(words, pp["at"], "t0") + 0.08) if pp.get("at") is not None else ms[0]["out"]
        c = ms[-1]["out"] + (ms[-1]["t1"] - ms[-1]["t0"])
        if pp.get("for"): c = min(c, a + pp["for"])
        png = work / f"pop{si:02d}.png"
        pop_png(b, W, H, pp["text"], png, y=pp.get("y", 520), size=pp.get("size", 150), tilt=pp.get("tilt", -4), color=pp.get("color", "text"), bg=pp.get("bg", "accent"))
        inputs += ["-i", png]; chain.append((idx, a, c)); idx += 1
    # Whoever else is on screen (the host, when Zoom flips to him) gets a lower-third for exactly that segment's
    # seconds, and the builder's card stays off those seconds (otherwise the host's face wears the builder's tag).
    spk_spans = []   # (out_t0, out_t1) in output time
    for si, seg in enumerate(clip["segments"]):
        if seg.get("speaker"):
            ms = [m for m in manifest if m.get("seg") == si]
            if ms:
                a = ms[0]["out"]; c = ms[-1]["out"] + (ms[-1]["t1"] - ms[-1]["t0"]); spk_spans.append((a, c))
                png = work / f"speaker{si:02d}.png"
                pill_text_png(b, W, H, list(seg["speaker"]), png, x=60, bottom=caption_top(b, W, H, cap) - 36, sizes=(56, 38), colors=("text", "accent"))
                inputs += ["-i", png]; chain.append((idx, a, c)); idx += 1
    def off_speakers(a, c):
        """Clip an overlay span (a, c) so it does not sit on a speaker span; returns the pieces."""
        out = [(a, c)]
        for (sa, sc) in spk_spans:
            nxt = []
            for (x0, x1) in out:
                if x1 <= sa or x0 >= sc: nxt.append((x0, x1)); continue
                if x0 < sa: nxt.append((x0, sa))
                if x1 > sc: nxt.append((sc, x1))
            out = nxt
        return [(x0, x1) for (x0, x1) in out if x1 - x0 > 0.3]
    if b.get("name_card") == "lower-third" and clip.get("card"):
        # name over the site, bottom-left, sitting just above the caption box for the first seconds: never on a face
        png = work / "card.png"; lines = [clip["card"]] + ([clip["site"]] if clip.get("site") else ([clip["card_sub"]] if clip.get("card_sub") and not clip.get("stamp") else []))
        # card_bottom pins the lower third when the captions have been moved (a clip with top captions
        # would otherwise put the name card at the top too, since it is placed off the caption box)
        pill_text_png(b, W, H, lines, png, x=60, bottom=clip.get("card_bottom") or (caption_top(b, W, H, cap) - 36), sizes=(56, 38), colors=("text", "accent"))
        spans = off_speakers(0.4, b.get("name_card_s", 5.0))
        if total > 14 and clip.get("card_tail", True): spans += off_speakers(max(0.0, total - 4.5), total - 0.2)   # card_tail false: no sign-off card (it can land on b-roll)
        for (a, c) in spans:
            inputs += ["-i", png]; chain.append((idx, a, c)); idx += 1
    elif b.get("name_card") and clip.get("card"):
        png = work / "card.png"; text_card(b, W, H, clip["card"], clip.get("card_sub", ""), png, top=b["hook"]["top_margin_px"] + 160, size=int(b["hook"]["size_px"] * 0.7))
        inputs += ["-i", png]; chain.append((idx, 0.3, 3.5)); idx += 1
    if clip.get("stamp") and clip.get("card_sub"):
        # the date badge holds for the whole clip, after the hook if there is one (both sit at the top)
        png = work / "stamp.png"; stamp_png(b, W, H, clip["card_sub"], png)
        inputs += ["-i", png]; chain.append((idx, b["hook"]["duration_s"] if clip.get("hook") else 0.0, total)); idx += 1
    if b.get("site_tag", False) and clip.get("site"):
        # the demoer's site, small, top-left, the whole clip: every clip is also a promotion for their project
        png = work / "site.png"; pill_text_png(b, W, H, [clip["site"]], png, x=60, y=60, sizes=(36,), colors=("accent",))
        inputs += ["-i", png]; chain.append((idx, 0.0, total)); idx += 1
    fc = ""; prev = "[0:v]"
    for j, (i, a, c) in enumerate(chain):
        fc += f"{prev}[{i}:v]overlay=0:0:enable='between(t,{a:.3f},{c:.3f})'[v{j}];"; prev = f"[v{j}]"
    final = P["out"] / f"{clip['id']}.mp4"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + inputs
    cmd += ["-filter_complex", fc.rstrip(";"), "-map", prev] if fc else ["-map", "0:v"]
    chain = clip.get("audio", b.get("audio", "")); af = (chain + "," if chain else "") + "loudnorm=I=-16:TP=-1.5:LRA=11"
    mus = clip.get("music")
    if mus:
        # a music bed under the cut: the source audio is leveled as before,
        # the bed comes in at gain_db, fades out over the last fade_out_s, and ducks under the voice when duck is true
        if not (isinstance(mus, dict) and isinstance(mus.get("file"), str) and mus["file"]):
            raise SystemExit(f"{clip['id']}: music needs a \"file\": {mus!r}")
        mf = media.path(mus["file"]); reads.append(media.stamp(mf)); mi = inputs.count("-i")
        gain = mus.get("gain_db", -16); fade = mus.get("fade_out_s", 1.5); start = float(mus.get("at", 0.0))
        afc = (f"[0:a]{af}[va];[{mi}:a]atrim=start={start:.3f}:end={start + total:.3f},asetpts=PTS-STARTPTS,"
               f"afade=t=in:st=0:d=0.4,afade=t=out:st={max(0.0, total - fade):.3f}:d={fade:.3f},volume={gain}dB[mu]")
        if mus.get("duck"):
            afc += ";[va]asplit[va1][va2];[mu][va1]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=350[mud];[mud][va2]amix=inputs=2:duration=first:normalize=0[a]"
        else:
            afc += ";[va][mu]amix=inputs=2:duration=first:normalize=0[a]"
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + inputs + ["-i", mf]
        cmd += ["-filter_complex", (fc.rstrip(";") + ";" if fc else "") + afc, "-map", prev if fc else "0:v", "-map", "[a]"]
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final]
    else:
        cmd += ["-map", "0:a", "-af", af, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final]
    run(cmd)
    json.dump({"clip": clip["id"], "title": clip.get("title"), "layout": clip.get("layout", "9x16-crop"), "duration": round(total, 2),
               "reads": list({r["path"]: r for r in reads}.values()), "segments": manifest, "captions": [" ".join(TAG.sub("", w["w"]) for w in ph) for ph in phrases]},
              open(P["out"] / f"{clip['id']}.json", "w"), indent=1)
    print(f"built {clip['id']}  {total:5.1f}s  {W}x{H}  {len(phrases)} caption phrases -> {final}")
    if cut_f:   # every filler, cut or kept, so the editor can hear whether a real 'like' went
        made = [f for f in fills if f[3]]; kept = [f for f in fills if not f[3]]
        print(f"fillers {clip['id']}: {len(made)} cut, {len(kept)} kept (words win)")
        for lab, group in (("cut ", made), ("kept", kept)):
            if group: print(f"  {lab}: " + ", ".join(f"{f[2]} {f[0]:.2f}" for f in group))
    if n_meant: print(f"meant edges {clip['id']}: {n_meant} (each a hard cut someone chose; count them)")

def check_cutlist(cl, b):
    """Load-time checks: filler entries are one or two words; cut_words without cut_fillers only touches the captions."""
    check_fillers(b.get("caption", {}).get("drop_fillers"), "brand caption.drop_fillers")
    for clip in cl["clips"]:
        check_fillers(clip.get("caption", {}).get("drop_fillers"), f"{clip['id']} caption.drop_fillers")
        check_fillers(clip.get("cut_words"), f"{clip['id']} cut_words")
        if clip.get("cut_words") and not clip.get("cut_fillers", b.get("cut_fillers", False)):
            print(f"warning: {clip['id']}: cut_words set without cut_fillers: cut from the captions only, the audio keeps them")

def render(a):
    P = paths(a.property); b = brand(a.property, a.brand); meta = sources(a.property)[a.id]
    cl = json.load(open(P["data"] / f"{a.id}.cutlist.json")); words = words_of(a.property, a.id)
    if transcript_for(a.property, a.id).name.endswith(".aligned.json"): print(f"word times: aligned to the audio ({transcript_for(a.property, a.id).name})")
    check_cutlist(cl, b)
    for clip in cl["clips"]:
        if a.clips and clip["id"] not in a.clips: continue
        if a.brand and a.brand != a.property: clip = dict(clip, id=f"{clip['id']}--{a.brand}")
        if a.bumper: clip = dict(clip, bumper={"version": a.bumper, **({"url": a.bumper_url} if a.bumper_url else {})})
        render_clip(a.property, a.id, clip, b, meta, P, words)

def siteshot(a):
    """Tall screenshot of a site with headless Chrome, for B-roll: <media root>/<property>/sites/<name>.png"""
    P = paths(a.property); out = media.prop_dir(a.property) / "sites"; out.mkdir(parents=True, exist_ok=True)
    png = out / f"{a.name}.png"
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if not Path(chrome).is_file(): raise SystemExit(f"siteshot needs Google Chrome at {chrome}")
    before = png.stat().st_mtime if png.exists() else None
    run([chrome, "--headless=new", "--hide-scrollbars", "--disable-gpu", f"--window-size=1280,{a.height}", "--virtual-time-budget=8000",
         f"--screenshot={png}", a.url])
    if not png.is_file() or png.stat().st_mtime == before: raise SystemExit(f"siteshot: Chrome exited without writing {png} (check the URL)")
    print(f"siteshot {a.url} -> {png} {Image.open(png).size}")

# ---------------------------------------------------------------- qc + review
def qc(a):
    P = paths(a.property); bad_caps = False
    for f in sorted(P["out"].glob("*.mp4")):
        if a.clips and f.stem not in a.clips: continue
        m = probe(f); d = m["duration"]
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
        blocks = re.findall(r"\{[^{}]*\}", r.stderr); lj = json.loads(blocks[-1]) if blocks else {}
        sheet = P["out"] / f"{f.stem}-qc.png"
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", f, "-vf", f"select='eq(n,0)+eq(n,{int(d*FPS/3)})+eq(n,{int(2*d*FPS/3)})+eq(n,{int(d*FPS)-20})',scale=360:-1,tile=4x1", "-fps_mode", "vfr", sheet])
        print(f"{f.stem:40s} {d:5.1f}s {m['width']}x{m['height']} loudness {lj.get('input_i','?')} LUFS  sheet {sheet.name}")
        # The finished audio, transcribed again, against the captions (2026-11-10, gate.py check 8): a dropped line,
        # words played twice at a join, or a caption nobody says. A fail here fails qc.
        if not getattr(a, "no_captions", False):
            import gate
            c = gate.captions_check(f); bad_caps = bad_caps or c["result"] == "fail"
            print(f"{'':40s} captions {c['result']}: {c['detail']}")
    msg = "qc: the rendered audio does not match the captions (lines above). Fix the cutlist and re-render."
    if a.id and (P["data"] / f"{a.id}.cutlist.json").exists():   # a clipped word fails qc
        try: cutcheck(a)
        except SystemExit:
            if bad_caps: print(msg)
            raise
    if bad_caps: raise SystemExit(msg)

def cutcheck(a):
    """Every cut edge of the rendered clips (their out/<clip>.json manifests) measured against the source audio:
    quiet / dip / tight / clipped (cutedge.py). Exits 1 when an edge is clipped, i.e. inside a word. A path to a saved
    manifest .json works in place of a clip id (to audit an old render)."""
    P = paths(a.property); srcf = media.path(sources(a.property)[a.id]["file"])
    cl = json.load(open(P["data"] / f"{a.id}.cutlist.json"))
    ids = a.clips or [c["id"] for c in cl["clips"]]
    bad = 0; words = words_of(a.property, a.id)
    for cid in ids:
        mf = Path(cid).expanduser() if cid.endswith(".json") else P["out"] / f"{cid}.json"
        if not mf.exists(): print(f"{cid}: not rendered"); continue
        m = json.load(open(mf))["segments"]; res = []
        groups = {}   # one cutlist segment's ranges are measured together, against the level render snapped them by
        for i, r in enumerate(m): groups.setdefault(r.get("seg", i), []).append(i)
        for idx in groups.values():
            first, last = m[idx[0]], m[idx[-1]]
            ci = idx[0] > 0 and abs(m[idx[0] - 1]["t1"] - first["t0"]) < 0.02
            co = idx[-1] + 1 < len(m) and abs(m[idx[-1] + 1]["t0"] - last["t1"]) < 0.02
            got = cutedge.check_ranges(srcf, [(m[i]["t0"], m[i]["t1"]) for i in idx], cont_in=ci, cont_out=co,
                                       horizons=[(m[i].get("h_in"), m[i].get("h_out")) for i in idx])
            if first.get("meant"): got = [(t, side, "meant" if k in cutedge.BAD else k, rel) for t, side, k, rel in got]
            res += got
        n = sum(k in cutedge.BAD for *_, k, _ in res); bad += n; nm = sum(k == "meant" for *_, k, _ in res)
        print(f"{mf.stem}: {len(res)} cut edges, {n} inside a word" + ("" if n else ", clean") + (f", {nm} meant" if nm else ""))
        for t, side, k, rel in res:
            if k in ("quiet", "dip"): continue
            w = [x["w"] for x in words if x["t0"] - 0.05 <= t <= x["t1"] + 0.05]
            print(f"  {('CLIPPED' if k == 'clipped' else 'RUNON') if k in cutedge.BAD else k:9s} {side:3s} {t:8.2f}  {rel:5.1f} dB under the voice" + (f"  (words: {' '.join(w)})" if w else ""))
    if bad: raise SystemExit(f"cutcheck: {bad} cut edge(s) inside a word")

def review(a):
    P = paths(a.property); cl = json.load(open(P["data"] / f"{a.id}.cutlist.json"))
    lines = [f"# {a.id}: option set\n"]
    for i, c in enumerate(cl["clips"], 1):
        j = P["out"] / f"{c['id']}.json"
        m = json.load(open(j)) if j.exists() else {}; d = m.get("duration", "?")
        lines.append(f"{i}. **{c.get('title', c['id'])}** ({d}s, {c.get('layout', '9x16-crop')}): hook \"{c.get('hook', '')}\". File `{c['id']}.mp4`.")
        lines += [f"   - read `{r['path']}` ({r['modified']})" for r in m.get("reads", [])]
    (P["out"] / "INDEX.md").write_text("\n".join(lines) + "\n"); print("\n".join(lines))

# ---------------------------------------------------------------- doctor
PATH_KEYS = ("file", "transcript", "sheet", "image", "font")
LOOKS_LIKE_PATH = re.compile(r"^[^\n]*/[^\n/]+\.[A-Za-z0-9]{2,5}$")   # a vizard clip's "transcript" is its text, not a file

def stored_paths(node, found):
    """Every path-valued field in a data file (the keys above), wherever it sits in the JSON."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in PATH_KEYS and isinstance(v, str) and LOOKS_LIKE_PATH.match(v): found.append(v)
            else: stored_paths(v, found)
    elif isinstance(node, list):
        for v in node: stored_paths(v, found)
    return found

def doctor(a):
    """One property's media health: stored paths resolve, none still absolute, and no source has a twin (a second
    file of the same name under src/ or gen/, the 10/31 carousel failure: a cut read the registered copy while the
    re-render sat in a subfolder). --relativize shows the rewrite to root-relative paths; --write applies it."""
    prop = a.property; P = paths(prop); base = media.prop_dir(prop); root = media.root()
    files = sorted(P["data"].rglob("*.json")) + [f for f in [HERE / "brand" / f"{prop}.json"] if f.exists()]
    missing, absolute, problems = [], {}, 0
    for f in files:
        for v in stored_paths(json.load(open(f)), []):
            if v.startswith(("/", "~")): absolute.setdefault(f, []).append(v)
            if not media.path(v).exists(): missing.append((f, v))
    S = sources(prop); registered = {media.path(v["file"]).absolute() for v in S.values()}
    pool = [p for k in ("src", "gen") for p in P[k].rglob("*") if p.is_file() and not p.name.startswith(".")]
    for sid, v in S.items():
        reg = media.path(v["file"]).absolute()
        twins = [p for p in pool if p.name == reg.name and p.absolute() != reg]
        for t in twins:
            problems += 1
            print(f"TWIN  {sid}: registered {media.rel(reg)}, also {media.rel(t)} ({time.strftime('%m-%d %H:%M', time.localtime(t.stat().st_mtime))}"
                  f" vs {time.strftime('%m-%d %H:%M', time.localtime(reg.stat().st_mtime)) if reg.exists() else 'missing'})")
    for f, v in missing:
        problems += 1; print(f"MISSING  {f.relative_to(HERE)}: {v}")
    raw = [p for p in P["src"].iterdir() if p.is_file() and p.suffix.lower() in (".mp4", ".mov", ".m4a", ".mp3", ".wav") and p.absolute() not in registered]
    print(f"{prop}: {len(S)} sources, {sum(len(v) for v in absolute.values())} absolute paths in {len(absolute)} files, "
          f"{len(missing)} missing, {problems - len(missing)} twins; {len(raw)} media files in {media.rel(P['src'])} not registered "
          f"({sum(p.stat().st_size for p in raw) / 1e9:.1f} GB)")
    if a.relativize:
        # a text rewrite, so hand-formatted cutlists keep their layout; only quoted path prefixes under the root change
        prefixes = [f'"{root}/']
        if root.is_relative_to(Path.home()): prefixes.append(f'"~/{root.relative_to(Path.home())}/')
        for f in absolute:
            t = f.read_text(); n = sum(t.count(p) for p in prefixes)
            for p in prefixes: t = t.replace(p, '"')
            left = [v for v in stored_paths(json.loads(t), []) if v.startswith(("/", "~"))]
            print(f"  {'rewrote' if a.write else 'would rewrite'} {n:4d} in {f.relative_to(HERE)}" + (f"  (left absolute, outside the root: {left[:3]})" if left else ""))
            if a.write: f.write_text(t)
        if not a.write: print("  dry run: add --write to apply")
    if problems: raise SystemExit(1)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("ingest", "align", "umpass", "propose", "render", "qc", "cutcheck", "review", "siteshot", "doctor"):
        s = sub.add_parser(name); s.add_argument("--property", required=True)
        s.add_argument("--brand", default=None, help="variant kit brand/<name>.json; outputs get a --<name> suffix")
        if name == "ingest":
            s.add_argument("file"); s.add_argument("--id", required=True); s.add_argument("--title", default=""); s.add_argument("--people", default="")
            s.add_argument("--date", default=""); s.add_argument("--origin", default=""); s.add_argument("--model", default="small")
            s.add_argument("--align", action="store_true", help="after whisper, align the words to the audio (same as shorts.py align ID)")
            s.add_argument("--no-umpass", action="store_true", help="skip the prompted um pass that runs on his own takes")
        elif name == "umpass":
            s.add_argument("id"); s.add_argument("--model", default="small"); s.add_argument("--force", action="store_true")
        elif name == "qc":
            s.add_argument("id", nargs="?"); s.add_argument("clips", nargs="*")
            s.add_argument("--no-captions", action="store_true", help="skip transcribing each render against its captions")
        elif name == "cutcheck":
            s.add_argument("id"); s.add_argument("clips", nargs="*", help="clip ids, or paths to saved manifest .json files")
        elif name == "doctor":
            s.add_argument("--relativize", action="store_true"); s.add_argument("--write", action="store_true")
        elif name == "siteshot":
            s.add_argument("url"); s.add_argument("--name", required=True); s.add_argument("--height", type=int, default=3200)
        else:
            s.add_argument("id"); s.add_argument("clips", nargs="*") if name == "render" else None
            if name == "render":
                s.add_argument("--bumper", default=None, help="close every rendered clip on the projector bumper: paper | lightgray | blue | acetate")
                s.add_argument("--bumper-url", default=None, help="the bumper's URL (default: the brand end card's url or text, else $SHORTS_BUMPER_URL or ~/.config/shorts/bumper-url)")
    a = ap.parse_args()
    {"ingest": ingest, "align": align_cmd, "umpass": umpass, "propose": propose, "render": render, "qc": qc, "cutcheck": cutcheck, "review": review, "siteshot": siteshot, "doctor": doctor}[a.cmd](a)
