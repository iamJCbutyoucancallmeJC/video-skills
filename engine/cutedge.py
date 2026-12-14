#!/usr/bin/env python3
"""cutedge.py: where an audio cut may land. Shared by shorts.py (render snaps every cut edge, cutcheck audits a render)
and day.py (warns when a piece starts or ends inside a word).

Why it exists (2026-11-06, Day 6 v4): JC kept hearing words clipped at cut points ("make", "type", a name twice).
Measured, not read: every clipped edge was a cut time that landed while the speaker was still at full voice. The
engine copied [t0, t1] faithfully and then laid its 40 ms fade over the word's last syllable. The cut times come from
whisper word timings, which are often 50 to 300 ms early on a sentence-final word, and a hand-typed t1 like
"321.15" sits inside "make." (whisper itself says 320.90 to 321.30). Nothing measured the audio, so nothing noticed.
The rule now: a cut lands in silence or it says so out loud. Same fix one layer down in day.py's join.

A cut edge is classified against the speaker's own level in that stretch (95th percentile of a 20 ms RMS envelope):
  quiet    the fade window at the edge is QUIET_DB or more under the voice (and above the room floor): a clean cut
  dip      TIGHT_DB to QUIET_DB under: a breath or a consonant closure between words; clean to the ear
  tight    CLIP_DB to TIGHT_DB under: the best gap between two fluently joined words; may sound a touch abrupt
  clipped  within CLIP_DB of the voice: the cut is inside a word, and that word is heard cut off
Calibrated on the Day 6 v4 edges JC heard as clipped: all six measured -3.3 to +1.1 dB; fluent joins at the best
available gap measure -8 to -14 dB.
The fade window is the 40 ms shorts.py fades over at a cut (before an out edge, after an in edge) plus 10 ms.
"""
import os
import subprocess

SR = 16000          # analysis rate; speech energy lives well under 8 kHz
HOP = 0.005         # envelope step, s
WIN = 0.020         # RMS window, s
QUIET_DB = 30.0     # this far under the voice is silence for a cut
TIGHT_DB = 15.0     # closer than this is a fluent join
CLIP_DB = 6.0       # closer than this is inside a word
BAD = ("clipped",)
FADE = 0.04         # shorts.py's edge fade
OUT_REACH = 0.40    # how far past an authored out edge snap may look for the word's real end (whisper ends run early)
IN_REACH = 0.40     # how far before an authored in edge snap may look for the word's real onset
BACK_REACH = 0.06   # how far the other way (an out edge earlier, an in edge later): only into silence, never into a word
MIN_RANGE = 18.0    # voice-to-floor range under which "silence" is not measurable (music bed, loud room): no snapping
# --- edge rule v2 (2026-11-11; the default since 2026-11-13, SHORTS_EDGE=v1 turns it off).
# The v1 test reads only the 40 ms BEFORE an out edge, so the closure inside a word's last consonant ("usa|ge", "inbo|x",
# "butt|on": 40 to 100 ms of near-silence before the release) passes as a gap and the cut settles in it. v2 also looks
# AFTER the edge: if the voice is back within HOLD the edge is "runon" (he was still talking), an engine pause or filler
# cut there is not made, cutcheck fails it, and a clean end keeps TAIL of air after the last sound.
# 2026-11-12 (JC ruled that a filler "like" is cut): v2 also mirrors to in edges (a sentence start keeps its onset whole plus HEAD
# of air), and an edge that borders a filler cut (um, uh, like) is judged only up to the filler: the um is cut away, so
# the voice coming back at the um is not a run-on. The default flips to v2 after JC hears one side-by-side render;
# SHORTS_EDGE=v1 is then the way back.
# 2026-11-13: ON by default after JC heard the side-by-side; SHORTS_EDGE=v1 is the way back.
V2 = os.environ.get("SHORTS_EDGE") != "v1"
HOLD = 0.15         # v2: voice back this soon after an out edge means the cut is inside the word or the sentence
TAIL = 0.12         # v2: air kept after the last sound at an out edge (never into the next onset)
HEAD = 0.06         # v2: air kept before the first sound at an in edge (never into the previous word)
RESUME_DB = 12.0    # v2: "the voice" for the look-ahead is a frame within this of the speaker's level (room tone on the
                    # 11/11 takes sits 14 to 20 dB under him, a consonant release 1 to 8 dB under)
HF_HZ = 2500.0      # v2: a consonant release is hiss; room tone is not. Above this the two sit far apart
HF_DB = 14.0        # v2: a frame this far over the stretch's quietest high band is voice too (2026-11-13: the
                    # "-ge" of Day 12's "range" sat 13 dB under his level, so it read as air and the cut took it; above
                    # 2.5 kHz it was 28 dB over the room and louder than the vowel, room tone wandering 4 to 8 dB)
HF_LIFT = 6.0       # v2: ...and the full band at least this far over the room's floor (an inhale sits 0 to 4 dB over it)
TAIL_REACH = 0.30   # v2: a lone release this soon after an out edge is the word's own last consonant ("ran|ge": 200 ms of
                    # closure before the release, longer than HOLD), so the edge goes after it
HF_RUN = 0.03       # v2: ...for at least this long (a mouth click lasts 10 to 20 ms; "range"'s release 140 ms, "usage"'s 80)
if V2: BAD = ("clipped", "runon")


class Env:
    """dB envelope of one stretch of a file's audio, absolute times."""

    def __init__(self, path, a, b):
        import numpy as np
        self.np = np
        self.a = max(0.0, a)
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{self.a:.3f}", "-i", str(path), "-t", f"{b - self.a:.3f}",
                            "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True)
        x = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768
        hop, win = int(HOP * SR), int(WIN * SR)
        n = max(0, (len(x) - win) // hop + 1)
        self.end = self.a + len(x) / SR   # last decoded instant: edges never snap past the media (or before 0)
        self.dead = n == 0                # ffmpeg failed or decoded nothing: nothing was measured at all
        if n == 0:
            self.db = np.full(1, -120.0); self.voice = self.loud = self.release = self.hissy = np.zeros(1, bool); self.level = self.floor = self.thr = -120.0; self.ok = False; return
        idx = np.arange(n)[:, None] * hop + np.arange(win)[None, :]
        self.db = 20 * np.log10(np.sqrt((x[idx] ** 2).mean(1)) + 1e-6)
        self.level = float(np.percentile(self.db, 95))
        self.floor = float(np.percentile(self.db, 5))
        X = np.fft.rfft(x); X[: int(HF_HZ * len(x) / SR)] = 0   # the high band only: consonant releases, not room tone
        xh = np.fft.irfft(X, len(x)).astype(np.float32)
        self.hf = 20 * np.log10(np.sqrt((xh[idx] ** 2).mean(1)) + 1e-7)
        self.hf_floor = float(np.percentile(self.hf, 5))
        # v2's "voice": near his level, or a consonant release: clear hiss over the room that also lifts the whole band
        # off the room (an inhale is hiss at room level) for at least HF_RUN (a mouth click is one or two frames)
        hiss = (self.hf > self.hf_floor + HF_DB) & (self.db > self.floor + HF_LIFT)
        k = max(1, int(round(HF_RUN / HOP))); run = np.zeros_like(hiss); j = 0
        while j < len(hiss):
            if hiss[j]:
                e = j
                while e + 1 < len(hiss) and hiss[e + 1]: e += 1
                if e - j + 1 >= k: run[j:e + 1] = True
                j = e + 1
            else: j += 1
        self.hissy = self.hf > self.hf_floor + HF_DB   # any hiss, a click or an inhale included: the air pad stops short of it
        self.loud = self.db > self.level - RESUME_DB
        self.release = run & ~self.loud   # hiss without the voice's level: a consonant on its own
        self.voice = self.loud | run
        self.thr = max(self.level - QUIET_DB, self.floor + 6.0)
        self.ok = self.level - self.floor >= MIN_RANGE and self.level > -60

    def t(self, i):   # frame index -> absolute time of the window centre
        return self.a + i * HOP + WIN / 2

    def peak(self, t0, t1):
        """Loudest frame whose window centre falls in [t0, t1]."""
        i0 = max(0, int((t0 - self.a - WIN / 2) / HOP)); i1 = min(len(self.db) - 1, int((t1 - self.a - WIN / 2) / HOP))
        if i1 < i0: return -120.0
        return float(self.db[i0:i1 + 1].max())

    def edge(self, t, side):
        """Level in an edge's fade window, dB relative to the voice. side 'out' = audio before t is kept, 'in' = after."""
        lv = self.peak(t - FADE, t + 0.01) if side == "out" else self.peak(t - 0.01, t + FADE)
        return lv - self.level

    def kind(self, t, side, horizon=None):
        """horizon (v2): the far side of this edge is a filler cut starting (out) or ending (in) at horizon; only the
        stretch between the edge and the filler is heard, so only it is read, and the fade window must clear the voice."""
        if self.dead: return "unmeasurable", 0.0   # a dead read says so; it never claims a word is clipped
        rel = self.edge(t, side)
        k = "quiet" if self.level + rel < self.thr else "dip" if rel < -TIGHT_DB else "tight" if rel < -CLIP_DB else "clipped"
        if V2 and self.ok and k != "clipped":
            if horizon is not None:
                if rel >= -RESUME_DB: k = "runon"
                elif side == "out" and horizon > t and self.resumes(t, hold=horizon - t) is not None: k = "runon"
                elif side == "in" and horizon < t and self.since(t, hold=t - horizon) is not None: k = "runon"
            elif side == "out":
                back = self.resumes(t)   # a real gap is HOLD wide in all: the air before the edge plus the clear stretch after it
                if back is not None and self.air(t) + back < HOLD: k = "runon"
                elif self.tail(t): k = "runon"   # the word's last consonant is still to come
            else:
                gone = self.since(t)     # the mirror: the voice just before an in edge plus the air after it
                if gone is not None and self.air_after(t) + gone < HOLD: k = "runon"
        return k, rel

    def since(self, t, hold=None):
        """v2. Seconds back from in edge t to the last frame of voice (within RESUME_DB of the speaker), or None when the
        HOLD before t is clear of it."""
        hold = HOLD if hold is None else hold
        i1 = min(len(self.db), max(0, int((t - self.a - WIN / 2) / HOP)))
        i0 = max(0, i1 - int(hold / HOP))
        hot = self.np.nonzero(self.voice[i0:i1])[0]
        return None if len(hot) == 0 else float(i1 - (i0 + hot[-1])) * HOP

    def air_after(self, t):
        """v2. Seconds of no voice immediately after t, up to 0.3."""
        i = min(len(self.db) - 1, max(0, int((t - self.a - WIN / 2) / HOP) + 1)); n = 0
        while i + n < len(self.db) and n < 60 and not self.voice[i + n]: n += 1
        return n * HOP

    def resumes(self, t, hold=None):
        """v2. Seconds until the voice is back after out edge t (a frame within RESUME_DB of the voice), or None when the
        HOLD after t stays under it. A closure inside a word and a cut made mid-sentence both come back in under 150 ms."""
        hold = HOLD if hold is None else hold
        i0 = max(0, int((t - self.a - WIN / 2) / HOP) + 1); i1 = min(len(self.db), i0 + int(hold / HOP))
        hot = self.np.nonzero(self.voice[i0:i1])[0]
        return None if len(hot) == 0 else float(hot[0] + 1) * HOP

    def air(self, t):
        """v2. Seconds of no voice (no frame within RESUME_DB of the speaker) immediately before t, up to 0.3."""
        i = min(len(self.db) - 1, max(0, int((t - self.a - WIN / 2) / HOP))); n = 0
        while i - n >= 0 and n < 60 and not self.voice[i - n]: n += 1
        return n * HOP

    def tail(self, t, reach=TAIL_REACH):
        """v2. True when the next sound after out edge t, within reach, is a lone consonant release (hiss that never
        reaches the voice's level and dies back to the room within 40 ms): the end of the word t sits inside. The "s" of
        a next word runs into its vowel and does not count."""
        i0 = max(0, int((t - self.a - WIN / 2) / HOP) + 1); i1 = min(len(self.voice), i0 + int(reach / HOP))
        hot = self.np.nonzero(self.voice[i0:i1])[0]
        if len(hot) == 0: return False
        j = i0 + int(hot[0])
        if not self.release[j]: return False
        w = j   # a word's closure runs up to TAIL_REACH from its voice; a hiss later than that is the next thing he says
        while w > 0 and not self.loud[w - 1] and (j - w) * HOP <= TAIL_REACH: w -= 1
        if (j - w) * HOP > TAIL_REACH: return False
        e = j
        while e + 1 < len(self.voice) and self.voice[e + 1]:
            e += 1
            if self.loud[e]: return False
        return not self.loud[e + 1:e + 1 + int(0.12 / HOP)].any()   # the "s" of a next word runs into its vowel

    def clear(self, t0, t1):
        """v2. No hiss of any length in [t0, t1]: the air kept at an edge is room, not a click or the start of a breath."""
        i0 = max(0, int((t0 - self.a - WIN / 2) / HOP)); i1 = min(len(self.hissy) - 1, int((t1 - self.a - WIN / 2) / HOP))
        return i1 < i0 or not self.hissy[i0:i1 + 1].any()

    def still(self, t, side):
        """v2. The edge's fade window is clear: under the voice by RESUME_DB and holding no consonant hiss (HF_DB)."""
        if self.edge(t, side) >= -RESUME_DB: return False
        a, b = (t - FADE, t + 0.01) if side == "out" else (t - 0.01, t + FADE)
        i0 = max(0, int((a - self.a - WIN / 2) / HOP)); i1 = min(len(self.voice) - 1, int((b - self.a - WIN / 2) / HOP))
        return i1 < i0 or not self.voice[i0:i1 + 1].any()

    def snap_out_v2(self, t, lo, hi, horizon=None):
        """v2 out edge: the first point at or after t (else the nearest before it) whose fade window is under the voice by
        RESUME_DB and after which the voice stays away for HOLD (or until the filler at horizon); then up to TAIL of air,
        stopping 30 ms short of any sound. None when there is no such point in [lo, hi] (v1's choice is kept and the edge
        reads runon)."""
        np = self.np
        steps = np.arange(max(lo, self.a), min(hi, self.end) + 1e-9, HOP)
        hold = lambda f: HOLD if horizon is None else min(HOLD, horizon - f)
        good = [float(f) for f in steps if self.still(f, "out") and (hold(f) <= 0 or self.resumes(f, hold=hold(f)) is None)
                and (horizon is not None or not self.tail(f))]
        if not good: return None
        later = [f for f in good if f >= t - 1e-6]
        f = later[0] if later else max(good)
        pad = 0.0
        while pad + HOP <= TAIL and f + pad + HOP <= min(hi, self.end) and self.resumes(f + pad + HOP, hold=0.03 + HOP) is None \
                and self.still(f + pad + HOP, "out") \
                and self.clear(f + pad + HOP, f + pad + HOP + 0.03): pad += HOP
        return f + pad

    def snap_in_v2(self, t, lo, hi, horizon=None):
        """v2 in edge, the mirror: the last point at or before t (else the nearest after it) whose fade window is under the
        voice by RESUME_DB and before which the voice has been away for HOLD (or since the filler ending at horizon); then
        up to HEAD of air before it, stopping 30 ms after any sound. None when there is no such point in [lo, hi]."""
        np = self.np
        lo = max(lo, self.a)
        steps = np.arange(lo, min(hi, self.end) + 1e-9, HOP)
        hold = lambda f: HOLD if horizon is None else min(HOLD, f - horizon)
        good = [float(f) for f in steps if self.still(f, "in") and (hold(f) <= 0 or self.since(f, hold=hold(f)) is None)]
        if not good: return None
        earlier = [f for f in good if f <= t + 1e-6]
        f = earlier[-1] if earlier else min(good)
        pad = 0.0
        while pad + HOP <= HEAD and f - pad - HOP >= lo and self.since(f - pad - HOP, hold=0.03 + HOP) is None \
                and self.still(f - pad - HOP, "in") \
                and self.clear(f - pad - HOP - 0.03, f - pad - HOP): pad += HOP
        return f - pad

    def extent(self, t0, t1, lo, hi):
        """The sounding stretch of a filler that whisper placed at [t0, t1], measured, not taken from whisper (Day 10: one
        prompted um came back 40 ms long; whisper smears words over the silence beside them). The run of frames within
        TIGHT_DB of the voice, gaps under 50 ms bridged, that holds or is nearest whisper's midpoint, inside [lo, hi].
        None when nothing sounds there or the audio cannot be measured (the filler is then left in)."""
        if self.dead or not self.ok: return None
        np = self.np
        i0 = max(0, int((lo - self.a - WIN / 2) / HOP)); i1 = min(len(self.db) - 1, int((hi - self.a - WIN / 2) / HOP))
        if i1 <= i0: return None
        v = self.db[i0:i1 + 1] > self.level - TIGHT_DB
        runs, j = [], 0
        while j < len(v):
            if v[j]:
                k = j
                while k + 1 < len(v) and v[k + 1]: k += 1
                if runs and (j - runs[-1][1] - 1) * HOP < 0.05: runs[-1][1] = k
                else: runs.append([j, k])
                j = k + 1
            else: j += 1
        if not runs: return None
        mid = (t0 + t1) / 2; tt = lambda i: self.t(i0 + i)
        r = min(runs, key=lambda r: 0.0 if tt(r[0]) <= mid <= tt(r[1]) else min(abs(tt(r[0]) - mid), abs(tt(r[1]) - mid)))
        a, b = tt(r[0]) - WIN / 2, tt(r[1]) + WIN / 2
        if b - a < 0.06 or not (a - 0.25 <= mid <= b + 0.25): return None
        return a, b

    def voiced(self, t0, t1, min_s=0.08):
        """True when the stretch [t0, t1] holds at least min_s of audio within TIGHT_DB of the voice: a word, not a pause.
        2026-11-09, Day 9: whisper put "JC." 0.35 s early, so the gap it saw before "Over" was the word itself; the pause
        cut's edges both landed in dips and passed, and "JC" was cut out. A pause cut now checks what it removes."""
        if self.dead or not self.ok or t1 - t0 < min_s: return False
        i0 = max(0, int((t0 - self.a - WIN / 2) / HOP)); i1 = min(len(self.db) - 1, int((t1 - self.a - WIN / 2) / HOP))
        if i1 <= i0: return False
        return float((self.db[i0:i1 + 1] > self.level - TIGHT_DB).sum()) * HOP >= min_s

    def snap(self, t, side, lo, hi, horizon=None):
        """Move edge t to the nearest point in [lo, hi] whose fade window is silent; an out edge prefers later (finish
        the word), an in edge earlier (keep the onset). No silence there: the nearest point at least 6 dB quieter
        than t. Returns (new_t, kind, rel_db). horizon: see kind()."""
        k, rel = self.kind(t, side, horizon)
        if V2 and self.ok:
            f = self.snap_out_v2(t, lo, hi, horizon) if side == "out" else self.snap_in_v2(t, lo, hi, horizon)
            if f is not None: return (f,) + self.kind(f, side, horizon)
        if k == "quiet" or not self.ok: return t, k, rel
        np = self.np
        lo, hi = max(lo, self.a), min(hi, self.end)   # stay inside the decoded audio (self.a is clamped to 0)
        steps = np.arange(lo, hi + 1e-9, HOP)
        if len(steps) == 0: return t, k, rel
        lv = np.array([self.edge(f, side) for f in steps])
        quiet = steps[lv + self.level < self.thr]
        if len(quiet):
            d = np.abs(quiet - t) + np.where((quiet > t) if side == "out" else (quiet < t), 0.0, 0.001)
            f = float(quiet[int(np.argmin(d))]); return (f,) + self.kind(f, side, horizon)
        ok = steps[lv <= rel - 6.0]   # no silence: the nearest point at least 6 dB quieter than t (a gap between words)
        if len(ok):
            d = np.abs(ok - t) + np.where((ok > t) if side == "out" else (ok < t), 0.0, 0.001)
            f = float(ok[int(np.argmin(d))]); return (f,) + self.kind(f, side, horizon)
        return t, k, rel


def bounds(words, t, side, hard_lo=None, hard_hi=None):
    """Search window for one edge. An out edge may run forward to just past the next word's whisper onset (never through
    it) and back BACK_REACH; an in edge may run back to just before the previous word's whisper end and forward BACK_REACH.
    hard_lo/hard_hi are the neighbouring range edges inside the same segment."""
    if side == "out":
        nxt = next((w["t0"] for w in words if w["t0"] >= t + 0.03), None)
        hi = t + OUT_REACH if nxt is None else min(t + OUT_REACH, max(t, nxt + 0.03))
        lo = t - BACK_REACH
    else:
        prv = max((w["t1"] for w in words if w["t1"] <= t - 0.03), default=None)
        lo = t - IN_REACH if prv is None else max(t - IN_REACH, min(t, prv - 0.03))
        hi = t + BACK_REACH
    if hard_lo is not None: lo = max(lo, hard_lo + 0.02)
    if hard_hi is not None: hi = min(hi, hard_hi - 0.02)
    return lo, hi


def snap_ranges(path, words, ranges, cont_in=False, cont_out=False, speech_cuts=None, horizons=False):
    """Snap every cut edge of one segment's ranges (source seconds) into silence. cont_in / cont_out: the segment's first
    in edge / last out edge continues straight from / into the neighbouring segment, so it is not a cut and stays put.
    A pause or filler cut inside the segment whose edge is still clipped after snapping is not made: the two ranges
    merge, so the filler or the pause stays in rather than a word losing its end. Ranges whose snapped edges meet
    merge too. Returns (ranges, report), report = [(t_before, t_after, side, kind, rel_db, note)]; with horizons=True
    also hz = [(h_in, h_out)] per range: the filler-cut boundary each edge borders, or None (kind()'s horizon, which
    cutcheck needs to judge that edge the way render did)."""
    if not ranges: return (ranges, [], []) if horizons else (ranges, [])
    env = segment_env(path, ranges)
    def hz(i, side):
        """The filler an edge borders: the first filler cut starting inside the stretch an out edge removes (up to the next
        range), or the last one ending inside the stretch before an in edge. A pause cut often holds an um ("word. um ...
        Next"): the um is cut away too, so the edge is judged only up to it."""
        a, c = ranges[i]
        if side == "out":
            end = ranges[i + 1][0] if i + 1 < len(ranges) else c + OUT_REACH
            return min((s for s, e in speech_cuts or () if c - 0.03 <= s < end), default=None)
        start = ranges[i - 1][1] if i > 0 else a - IN_REACH
        return max((e for s, e in speech_cuts or () if start < e <= a + 0.03), default=None)
    edges = []   # per range: (in edge, out edge), each (t_before, t_after, side, kind, rel_db, note, horizon)
    for i, (a, c) in enumerate(ranges):
        if i == 0 and cont_in: ie = (a, a, "in", "continuous", 0.0, "", None)
        else:
            h = hz(i, "in"); lo, hi = bounds(words, a, "in", hard_lo=edges[-1][1][1] if edges else None)
            if h is not None: lo = max(lo, h + 0.03)   # never into the um's tail
            t2, k, rel = env.snap(a, "in", lo, hi, h); ie = (a, t2, "in", k, rel, "", h)
        if i == len(ranges) - 1 and cont_out: oe = (c, c, "out", "continuous", 0.0, "", None)
        else:
            h = hz(i, "out"); lo, hi = bounds(words, c, "out", hard_hi=ranges[i + 1][0] if i + 1 < len(ranges) else None)
            if h is not None: hi = min(hi, h - 0.03)   # never into the um's onset
            t2, k, rel = env.snap(c, "out", lo, hi, h); oe = (c, t2, "out", k, rel, "", h)
        edges.append((ie, oe))
    out, rep, hs = [], [], []
    for ie, oe in edges:
        voiced = bool(out) and speech_cuts is not None and not any(s < ie[1] and e > out[-1][1] for s, e in speech_cuts) \
            and env.voiced(out[-1][1], ie[1])
        if out and (ie[1] <= out[-1][1] + 0.01 or rep[-1][3] in BAD or ie[3] in BAD or voiced):
            why = "edges meet" if ie[1] <= out[-1][1] + 0.01 else "speech inside the gap" if voiced else "no clean cut"
            rep[-1] = rep[-1][:5] + (f"cut not made ({why}): {rep[-1][0]:.2f} to {ie[0]:.2f} stays in",)
            out[-1] = (out[-1][0], oe[1]); hs[-1] = (hs[-1][0], oe[6]); rep.append(oe[:6]); continue
        out.append((ie[1], oe[1])); hs.append((ie[6], oe[6])); rep += [ie[:6], oe[:6]]
    return (out, rep, hs) if horizons else (out, rep)


def segment_env(path, ranges):
    """The envelope snap_ranges measures one segment against: the same stretch, so render and cutcheck agree."""
    return Env(path, ranges[0][0] - IN_REACH - 0.1, ranges[-1][1] + OUT_REACH + 0.1)


def check_ranges(path, ranges, cont_in=False, cont_out=False, horizons=None):
    """Classify every cut edge of one segment's rendered ranges. Returns [(t, side, kind, rel_db)]; continuous edges
    (cont_in / cont_out, the segment running straight on from or into its neighbour) are left out. horizons: per range
    (h_in, h_out) from snap_ranges, so an edge beside a cut-out filler is judged only up to the filler."""
    if not ranges: return []
    env = segment_env(path, ranges); res = []
    for i, (a, c) in enumerate(ranges):
        hi, ho = (horizons[i] if horizons and i < len(horizons) else (None, None))
        for t, side, skip, h in ((a, "in", i == 0 and cont_in, hi), (c, "out", i == len(ranges) - 1 and cont_out, ho)):
            if skip: continue
            k, rel = env.kind(t, side, h)
            res.append((t, side, k if env.ok else "unmeasurable", rel))
    return res
