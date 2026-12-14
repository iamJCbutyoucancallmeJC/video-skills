#!/usr/bin/env python3
"""align.py: word times from the audio, not from whisper's attention. Used by shorts.py (the align command, ingest --align).

Why it exists (2026-11-10): captions and p: phrase cuts rode whisper's own word timestamps, which run 50 to 300 ms early on
a sentence-final word, smear word starts, give zero-length tokens (" I" 26.86 to 26.86 beside " bet.") and split "80%" in two.
cutedge.py already rescues cut EDGES by measuring the audio; this does the same for the word list itself.

How: the transcript text is kept exactly as whisper wrote it. Each word is spelled in the letters a wav2vec2 CTC model knows
(torchaudio's WAV2VEC2_ASR_BASE_960H: 360 MB of weights, 20 ms frames) and the letters are force-aligned to the audio, in
chunks of about 25 s cut at whisper segment boundaries, each chunk carrying a few seconds of its neighbours' words as context
so the words at a chunk's edge are aligned against real text on both sides. Then, per word:
  1. the end is carried forward to where the voice really stops (the same 20 ms RMS envelope cutedge.py uses), never past
     the next word's start: CTC puts a word's end on its last clear letter, and a trailing consonant or vowel rings on
     (measured on a 59 minute source: the bare CTC end is a median 130 ms before the voice stops, no better than whisper);
     the start is taken back to the word's onset the same way, up to START_REACH and never into the word before;
  2. a number and its "%", decimal or thousands piece (whisper: " 80" + "%", " 20" + ",000") become one word;
  3. no word is zero-length and no word's end passes the next word's start;
  4. a word the aligner could not place within GUARD seconds of whisper's own time keeps whisper's time ("src": "whisper"),
     so a stretch whisper misheard cannot drag good words away. The count is printed.
The result is written beside the whisper file as <id>.aligned.json, same shape (segments[].words[] with word/start/end), and
the whisper file is never touched. shorts.words_of prefers the aligned file when it is newer than the whisper file.

  python3 shorts.py align <source-id> --property P        # the normal way in
  python3 align.py AUDIO_OR_VIDEO WHISPER.json OUT.json   # the same thing on bare paths
"""
import json, re, subprocess, sys, time
from pathlib import Path
import cutedge

SR = 16000
CHUNK_S = 25.0      # target audio per alignment chunk; chunks break only at whisper segment boundaries
CONTEXT_S = 3.0     # neighbouring words within this of a chunk's edge are aligned with it and then thrown away
GUARD = 1.0         # an aligned word further than this from whisper's own span keeps whisper's time
END_REACH = 0.45    # how far past the CTC end a word's end may be carried while the voice is still sounding
END_QUIET = 0.05    # the voice has stopped once this much audio in a row is quiet by cutedge.py's measure (QUIET_DB under
                    # the speaker's level in that chunk, and clear of the room floor): a closure before a final k or t is shorter
START_REACH = 0.15  # how far before the CTC start a word's start may be taken back to its onset (CTC starts run about 40 ms late)
MIN_WORD = 0.06     # no word shorter than this
NUM_TAIL = re.compile(r"^(%|[.,]\d)")   # a whisper token that continues a number: "%", ".5", ",000"

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()


def say_int(n):
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000: return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + say_int(n % 100))
    for size, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size: return say_int(n // size) + " " + name + ("" if n % size == 0 else " " + say_int(n % size))


def say_number(s):
    """Digits as a speaker would likely say them. It only has to be close: the letters steer the alignment, the word's
    neighbours pin its ends."""
    s = s.replace(",", "")
    if "." in s:
        whole, frac = s.split(".", 1)
        return ((say_int(int(whole)) + " ") if whole else "") + "point " + " ".join(ONES[int(c)] for c in frac if c.isdigit())
    n = int(s)
    if len(s) == 4 and 1100 <= n <= 2099 and n % 100:   # a year: "twenty twenty six", "nineteen ninety five"
        if 2000 <= n <= 2009: return "two thousand " + ONES[n % 100]
        return say_int(n // 100) + " " + (("oh " + ONES[n % 100]) if n % 100 < 10 else say_int(n % 100))
    return say_int(n) if n < 10 ** 12 else " ".join(ONES[int(c)] for c in s)


def spell(word):
    """A transcript word as the list of letter-only words the CTC model can align ("80%" -> EIGHTY PERCENT)."""
    w = word.strip().replace("’", "'")
    w = re.sub(r"\$\s*([\d,]*\.?\d+)", r"\1 dollars ", w)
    w = w.replace("%", " percent ").replace("&", " and ").replace("@", " at ").replace("+", " plus ")
    w = re.sub(r"\d[\d,]*\.\d+|\.\d+|\d[\d,]*", lambda m: " " + say_number(m.group().rstrip(",")) + " ", w)
    out = [re.sub(r"[^A-Z']", "", p.upper()) for p in re.split(r"[\s\-/_.]+", w)]
    return [p for p in out if p.strip("'")]


def load_audio(path):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True)
    if r.returncode != 0 or not r.stdout: raise SystemExit(f"align: could not read audio from {path}: {r.stderr.decode()[-300:]}")
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768


def envelope(x):
    """The cutedge.py envelope (20 ms RMS, 5 ms step, dB) over a whole file. Frame i is centred at i * HOP + WIN / 2."""
    import numpy as np
    hop, win = int(cutedge.HOP * SR), int(cutedge.WIN * SR)
    cs = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    n = max(0, (len(x) - win) // hop + 1); i = np.arange(n) * hop
    return 20 * np.log10(np.sqrt(np.maximum(cs[i + win] - cs[i], 0) / win) + 1e-6)


def merged_words(seg):
    """One whisper segment's words, with a number's continuation tokens glued on (" 80" + "%" -> " 80%")."""
    out = []
    for w in seg.get("words", []):
        if out and not w["word"].startswith(" ") and NUM_TAIL.match(w["word"]) and re.search(r"\d\W*$", out[-1]["word"]):
            out[-1] = {**out[-1], "word": out[-1]["word"] + w["word"], "end": w["end"], "merged": True}
        else: out.append(dict(w))
    return out


def chunks(segs):
    """Runs of consecutive segments covering at most CHUNK_S of audio. A single longer segment is its own chunk."""
    cur = []
    for s in segs:
        if cur and s["words"][-1]["end"] - cur[0]["words"][0]["start"] > CHUNK_S:
            yield cur; cur = []
        cur.append(s)
    if cur: yield cur


def ctc_spans(model, labels, x, a, words):
    """Force-align words (dicts with "word") to samples x, which start at time a. Returns one (start, end, score) or None
    per word; None when the word has no letters. Raises when the text cannot fit the audio."""
    import torch, torchaudio.functional as F
    idx = {c: i for i, c in enumerate(labels)}
    targets, owner = [], []   # owner[k] = word index of target token k, or -1 for a word separator
    for wi, w in enumerate(words):
        for part in spell(w["word"]):
            if targets: targets.append(idx["|"]); owner.append(-1)
            for c in part:
                targets.append(idx[c]); owner.append(wi)
    if not any(o >= 0 for o in owner): return [None] * len(words)
    with torch.inference_mode():
        em = torch.log_softmax(model(torch.from_numpy(x.copy()).unsqueeze(0))[0], dim=-1)
        ali, sc = F.forced_align(em, torch.tensor([targets], dtype=torch.int32), blank=0)
    spans = F.merge_tokens(ali[0], sc[0].exp())
    if len(spans) != len(targets): raise RuntimeError("token spans do not match the text")
    step = len(x) / SR / em.shape[1]   # seconds per emission frame (20 ms)
    res = [None] * len(words)
    for sp, o in zip(spans, owner):
        if o < 0: continue
        t0, t1 = a + sp.start * step, a + sp.end * step
        r = res[o]; res[o] = (t0, t1, sp.score, 1) if r is None else (r[0], t1, r[2] + sp.score, r[3] + 1)
    return [None if r is None else (r[0], r[1], r[2] / r[3]) for r in res]


def carry_end(db, thr, t, limit):
    """Where the voice that is sounding at t stops: the first instant from t on that begins END_QUIET of audio under thr,
    no later than limit. A t already in silence is returned as it is."""
    hop, half = cutedge.HOP, cutedge.WIN / 2
    i = max(0, int(round((t - half) / hop))); last = min(len(db) - 1, int((limit - half) / hop)); need = int(END_QUIET / hop); run = 0
    while i <= last:
        run = run + 1 if db[i] < thr else 0
        if run >= need: return max(t, (i - need + 1) * hop + half)
        i += 1
    return max(t, limit) if run == 0 else max(t, (i - run) * hop + half)


def carry_start(db, thr, t, limit):
    """Where the voice that is sounding at t began: back from t to the last instant before END_QUIET of quiet audio, no
    earlier than limit. A t that sits in silence is returned as it is."""
    hop, half = cutedge.HOP, cutedge.WIN / 2
    i = min(len(db) - 1, int(round((t - half) / hop))); first = max(0, int((limit - half) / hop) + 1); need = int(END_QUIET / hop); run = 0
    if i < first or db[i] < thr: return t
    while i >= first:
        run = run + 1 if db[i] < thr else 0
        i -= 1
        if run >= need: break
    return min(t, max(limit, (i + run + 1) * hop + half))


def tidy(words):
    """Starts in order, no end past the next start, nothing shorter than MIN_WORD. Two words fighting over one instant
    (whisper's zero-length " I" beside " bet.") share the span by letter count."""
    n = len(words)
    for i in range(1, n):
        words[i]["start"] = max(words[i]["start"], words[i - 1]["start"])
    for i, w in enumerate(words):
        nxt = words[i + 1] if i + 1 < n else None
        w["end"] = max(w["end"], w["start"])
        if nxt is None:
            w["end"] = max(w["end"], w["start"] + MIN_WORD); continue
        if w["end"] - w["start"] < MIN_WORD: w["end"] = w["start"] + MIN_WORD
        if w["end"] > nxt["start"]:
            if nxt["start"] - w["start"] >= MIN_WORD: w["end"] = nxt["start"]
            else:   # no room before the next word: split the two words' whole span by their lengths
                stop = max(nxt["end"], w["start"] + 2 * MIN_WORD)
                la, lb = max(1, len(w["word"].strip())), max(1, len(nxt["word"].strip()))
                cut = min(max(w["start"] + (stop - w["start"]) * la / (la + lb), w["start"] + MIN_WORD), stop - MIN_WORD)
                w["end"] = cut; nxt["start"] = cut; nxt["end"] = max(nxt["end"], stop)
    return words


def align(audio, whisper_json, out_json, quiet=False):
    """Align one source. Returns the stats dict that is also stored under "aligned" in the output."""
    import numpy as np, torch, torchaudio, warnings
    warnings.filterwarnings("ignore")
    audio, whisper_json, out_json = Path(audio), Path(whisper_json), Path(out_json)
    if out_json.resolve() == whisper_json.resolve(): raise SystemExit("align: the output would overwrite the whisper transcript")
    j = json.load(open(whisper_json)); t_start = time.time()
    segs = [{**s, "words": merged_words(s)} for s in j["segments"]]
    live = [s for s in segs if s["words"]]
    if not live: raise SystemExit(f"align: {whisper_json.name} has no word timestamps (ingest it with word_timestamps)")
    x = load_audio(audio); dur = len(x) / SR; db = envelope(x)
    bundle = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
    model = bundle.get_model().eval(); labels = bundle.get_labels()
    flat = [w for s in live for w in s["words"]]
    for k, w in enumerate(flat): w["_k"] = k; w["_ws"], w["_we"] = w["start"], w["end"]
    st = {"words": len(flat), "ctc": 0, "kept_whisper": 0, "no_letters": 0, "failed_chunks": 0, "chunks": 0,
          "merged_numbers": sum(1 for w in flat if w.get("merged")),
          "zero_length_in": sum(1 for s in j["segments"] for w in s.get("words", []) if w["end"] - w["start"] < 0.001)}
    for ch in chunks(live):
        own = [w for s in ch for w in s["words"]]; k0, k1 = own[0]["_k"], own[-1]["_k"]
        lo, hi = k0, k1
        while lo > 0 and flat[lo - 1]["_we"] > own[0]["_ws"] - CONTEXT_S: lo -= 1
        while hi < len(flat) - 1 and flat[hi + 1]["_ws"] < own[-1]["_we"] + CONTEXT_S: hi += 1
        win = flat[lo:hi + 1]
        a = max(0.0, min(w["_ws"] for w in win) - 0.3); b = min(dur, max(w["_we"] for w in win) + 0.6)
        st["chunks"] += 1
        try: spans = ctc_spans(model, labels, x[int(a * SR):int(b * SR)], a, win)
        except Exception as e:
            st["failed_chunks"] += 1; spans = [None] * len(win)
            if not quiet: print(f"  chunk {a:8.2f} to {b:8.2f}: not aligned ({str(e)[:70]}), whisper times kept")
        seg_db = db[max(0, int(a / cutedge.HOP)):int(b / cutedge.HOP) + 1]
        level = float(np.percentile(seg_db, 95)) if len(seg_db) else -120.0
        floor = float(np.percentile(seg_db, 5)) if len(seg_db) else -120.0
        measurable = level - floor >= cutedge.MIN_RANGE and level > -60
        for w, sp in zip(win, spans):
            if not (k0 <= w["_k"] <= k1): continue
            if sp is None:
                w["src"] = "whisper"; st["no_letters" if not spell(w["word"]) else "kept_whisper"] += 1; continue
            if sp[0] < w["_ws"] - GUARD or sp[0] > w["_we"] + GUARD:
                w["src"] = "whisper"; st["kept_whisper"] += 1; continue
            w["start"], w["end"], w["score"], w["src"] = sp[0], sp[1], round(float(sp[2]), 3), "ctc"
            w["_thr"] = max(level - cutedge.QUIET_DB, floor + 6.0) if measurable else None; st["ctc"] += 1
    for k, w in enumerate(flat):   # carry each aligned end to where the voice stops, never into the next word
        if w.get("src") != "ctc": continue
        w["ctc_end"] = round(w["end"], 3)
        if w["_thr"] is None: continue
        nxt = flat[k + 1]["start"] if k + 1 < len(flat) else dur
        limit = min(max(nxt, w["end"]), w["end"] + END_REACH, dur)
        w["end"] = carry_end(db, w["_thr"], w["end"], limit)
    for k, w in enumerate(flat):   # and each start back to its onset, never into the word before
        if w.get("src") != "ctc" or w["_thr"] is None: continue
        w["ctc_start"] = round(w["start"], 3)
        prev = flat[k - 1]["end"] if k else 0.0
        if prev < w["start"]: w["start"] = carry_start(db, w["_thr"], w["start"], max(prev, w["start"] - START_REACH, 0.0))
    tidy(flat)
    for w in flat:
        for key in [k for k in w if k.startswith("_")]: del w[key]
        w["start"], w["end"] = round(w["start"], 3), round(w["end"], 3)
    st["zero_length_out"] = sum(1 for w in flat if w["end"] - w["start"] < 0.02)
    st["overlaps_out"] = sum(1 for p, n in zip(flat, flat[1:]) if p["end"] > n["start"] + 1e-6)
    st.update({"model": "torchaudio WAV2VEC2_ASR_BASE_960H", "from": whisper_json.name, "audio": audio.name,
               "made": time.strftime("%Y-%m-%d %H:%M"), "seconds": round(time.time() - t_start, 1)})
    out = {**j, "segments": segs, "aligned": st}
    tmp = out_json.with_suffix(".tmp"); json.dump(out, open(tmp, "w")); tmp.replace(out_json)
    if not quiet:
        print(f"aligned {st['words']} words in {st['seconds']} s ({dur / max(st['seconds'], 0.1):.0f}x real time, {st['chunks']} chunks): "
              f"{st['ctc']} from the audio, {st['kept_whisper']} kept at whisper's time, {st['no_letters']} with no letters, "
              f"{st['merged_numbers']} numbers joined, zero-length {st['zero_length_in']} -> {st['zero_length_out']}")
        print(f"wrote {out_json}")
    return st


if __name__ == "__main__":
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    align(*sys.argv[1:])
