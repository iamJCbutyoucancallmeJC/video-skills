#!/usr/bin/env python3
"""detick.py: take the Opal camera's tick out of a recording's audio (2026-11-19).

JC's Opal C1 puts a short high-frequency tick into its own microphone every eighth video frame (0.2666 s, 3.75 a
second). It is in his Riverside tracks back to July 2025, he cannot hear it in the room, and day.py's levelling lifts
it 5 to 15 dB, which is when he heard it (11/19). Because the tick is strictly periodic it can be
removed on a schedule: for each 20 s block the tick's phase is found by folding the 2.5 to 13 kHz envelope of the
pauses over the period; then, only in the few STFT frames inside the tick window, those bins are clamped to the median
of the frames just before and just after. Speech louder than the tick is already above that median and passes; the
tick, which stands out of the hiss for about 12 ms, is cut down to the hiss. Stock ffmpeg denoisers made it worse.

day.py calls piece() for every voiced span: it reads the span plus a margin (the phase needs pauses to lock on, and a
three-second span may have none), looks for the tick, and hands back a repaired WAV or None when there is no tick.
A source with no tick is never touched. The repair has to run on the source's own timeline, before the cut.

  python3 detick.py FILE [A-B]            report only: is the tick there, how strong, per block
  python3 detick.py FILE A-B --out X.wav  write the repaired span (mono, 48 kHz)
"""
import subprocess, shutil, sys, wave
from pathlib import Path

FF = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FP = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
SR = 48000; N = 512; H = 128
PERIOD = 0.26663                         # measured 11/19; each file's own is searched near it (_period)
P_LO, P_HI = 0.26652, 0.26678           # 3.7484 to 3.7521 Hz; every measured file sits inside
MARGIN = 40.0                            # seconds read each side of a span: the phase needs pauses, the test needs blocks
FOUND_DB = 3.0                           # a block counts as ticking at this much over the folded floor
WORTH_DB = 2.0                           # the median over a stretch at which the repair is worth doing
BLOCK = 20.0


def read(src, t0, t1):
    import numpy as np
    r = subprocess.run([FF, "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(src), "-vn", "-ac", "1",
                        "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768


def write(path, x):
    import numpy as np
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def _stft(x):
    import numpy as np
    win = np.sqrt(np.hanning(N + 1)[:N]).astype(np.float32); n = (len(x) - N) // H + 1
    idx = np.arange(n)[:, None] * H + np.arange(N)[None, :]
    Z = np.fft.rfft(x[idx] * win, axis=1)
    return Z, win, n


def _phases(M, tt, f, P, blk=BLOCK):
    """Per block: (start, phase of the tick in the period, dB over the folded floor)."""
    import numpy as np
    band = (f >= 2500) & (f <= 13000)
    loge = np.log((M[:, band] ** 2).sum(1) + 1e-12); logv = np.log((M[:, (f > 150) & (f < 2500)] ** 2).sum(1) + 1e-12)
    nb = 100; ph = (tt / P) % 1; out = []
    for b0 in np.arange(0, max(tt[-1], 0.001), blk):
        m = (tt >= b0 - blk / 2) & (tt < b0 + 1.5 * blk)      # a 2x window centred on the block
        if m.sum() < 200: continue
        v = logv[m]; q = v <= np.percentile(v, 35)             # the frames where the voice band is quietest: pauses
        le = loge[m][q]; pb = (ph[m][q] * nb).astype(int)
        prof = np.array([np.median(le[pb == u]) if (pb == u).any() else np.nan for u in range(nb)])
        if np.isnan(prof).all(): continue
        prof = np.where(np.isnan(prof), np.nanmedian(prof), prof)
        prof = np.convolve(np.r_[prof, prof, prof], np.ones(3) / 3, "same")[nb:2 * nb]; pk = int(prof.argmax())
        out.append((float(b0), (pk + 0.5) / nb, 4.34 * float(prof[pk] - np.median(prof))))
    return out


def _period(M, tt, f):
    """The tick's period. A fold only adds up when the period is right to a few millionths of a second, and it differs
    a little from file to file (0.26663 on 11/19, 0.26665 and 0.26670 on older Riverside tracks), so it is searched,
    but only inside the narrow range the camera has ever shown: a wide search finds a chance fit in clean speech
    (a 16 s phone clip folded to 7 dB at 0.2640)."""
    import numpy as np
    band = (f >= 2500) & (f <= 13000)
    e = np.log((M[:, band] ** 2).sum(1) + 1e-12); v = np.log((M[:, (f > 150) & (f < 2500)] ** 2).sum(1) + 1e-12)
    e = np.clip(e, None, np.median(e) + 3) - np.median(e)       # clip speech, keep the hiss and the tick
    q = v <= np.percentile(v, 35); tq = tt[q]; eq = e[q]; nb = 100; best = (-1.0, PERIOD)
    for P in np.arange(P_LO, P_HI, 2e-6):
        pb = ((tq / P) % 1 * nb).astype(int)
        prof = np.bincount(pb, eq, nb) / np.maximum(np.bincount(pb, minlength=nb), 1)
        prof = np.convolve(np.r_[prof, prof, prof], np.ones(3) / 3, "same")[nb:2 * nb]
        sc = float(prof.max() - np.median(prof))
        if sc > best[0]: best = (sc, float(P))
    return best[1]


def scan(x):
    """(period, [(block start, phase, dB)]) over the whole of x."""
    import numpy as np
    Z, _, n = _stft(x); M = np.abs(Z); f = np.fft.rfftfreq(N, 1 / SR); tt = (np.arange(n) * H + N / 2) / SR
    P = _period(M, tt, f)
    return P, _phases(M, tt, f, P)


def ticking(blocks):
    """True when the stretch carries a tick worth repairing. Two tests. Where the tick sits in the period must agree
    block after block: the camera's stays put, while speech alone can fold to 3 to 5 dB in a block by chance (an
    iPhone clip did, 11/19) but lands somewhere different each time. And it must stand WORTH_DB over the hiss: the
    faint tick in some 2025 tracks (about 1 dB) and what may be JC's tick bleeding into a guest's microphone
    (1.7 dB) are left alone. With fewer than four blocks to compare, every block must stand FOUND_DB up."""
    import numpy as np
    if len(blocks) < 2: return False
    ph = np.array([c for _, c, _ in blocks]); db = np.array([d for _, _, d in blocks])
    off = np.abs((ph[:, None] - ph[None, :] + 0.5) % 1 - 0.5) <= 0.05
    agree = off.sum(1).max() / len(blocks)                      # the share of blocks sitting with the commonest phase
    if len(blocks) >= 4: return bool(agree >= 0.75 and np.median(db) >= WORTH_DB)
    return bool(agree == 1.0 and db.min() >= FOUND_DB)


def repair(x, P):
    """The scheduled clamp over one stretch of audio. Returns (y, frames touched, frames)."""
    import numpy as np
    Z, win, n = _stft(x); M = np.abs(Z); f = np.fft.rfftfreq(N, 1 / SR); tt = (np.arange(n) * H + N / 2) / SR
    band = (f >= 2500) & (f <= 13000); ph = (tt / P) % 1; G = np.ones_like(M)
    k = int(round(0.012 * SR / H)); g = int(round(0.008 * SR / H)); nfix = 0
    for b0, c, db in _phases(M, tt, f, P):
        if db < 1.3: continue                                  # no tick in this block: leave it alone
        d = ((ph - c + 0.5) % 1 - 0.5) * P                     # seconds from the tick's centre
        for i in np.where((tt >= b0) & (tt < b0 + BLOCK) & (d > -0.011) & (d < 0.007))[0]:
            a0 = max(0, i - g - k); a1 = max(1, i - g); c0 = min(n - 1, i + g); c1 = min(n, i + g + k)
            ref = np.median(np.vstack([M[a0:a1, band], M[c0:c1, band]]), axis=0)   # neighbours outside the window
            G[i, band] = np.minimum(1.0, ref / np.maximum(M[i, band], 1e-9)); nfix += 1
    Z *= G
    y = np.zeros(len(x), dtype=np.float32); ws = np.zeros(len(x), dtype=np.float32)
    fr = np.fft.irfft(Z, N, axis=1).astype(np.float32) * win
    for i in range(n): y[i * H:i * H + N] += fr[i]; ws[i * H:i * H + N] += win * win
    keep = ws > 1e-3; y[keep] /= ws[keep]; y[~keep] = x[~keep]
    return y, nfix, n


def repair_long(x, P, chunk=60.0, lap=10.0):
    """repair() in one-minute chunks with ten seconds of lap each side, so a long span does not need gigabytes."""
    import numpy as np
    if len(x) <= (chunk + 2 * lap) * SR: return repair(x, P)
    y = x.copy(); C = int(chunk * SR); L = int(lap * SR); fix = tot = 0
    # each chunk starts on a whole number of periods, so the fold in every chunk sees the same phase
    step = int(round(round(chunk / P) * P * SR)); C = step
    for c0 in range(0, len(x), step):
        a = max(0, c0 - L); b = min(len(x), c0 + C + L)
        seg, nf, n = repair(x[a:b], P); fix += nf; tot += n
        y[c0:min(len(x), c0 + C)] = seg[c0 - a:c0 - a + min(len(x), c0 + C) - c0]
    return y, fix, tot


def piece(src, t0, t1, dur, outdir, tag="a"):
    """day.py's entry. None if the span's source has no tick; else (wav path, seconds into the wav where the span
    starts, one line for the console). The WAV holds the span plus its margins, repaired."""
    import numpy as np
    a = max(0.0, t0 - MARGIN); b = min(dur, t1 + MARGIN)
    x = read(src, a, b)
    if len(x) < 5 * SR: return None                            # too little to tell
    P, blocks = scan(x)
    if not ticking(blocks): return None
    hit = [d for _, _, d in blocks]
    y, nf, n = repair_long(x, P)
    out = Path(outdir) / f"detick-{tag}.wav"; write(out, y)
    _, after = scan(y)
    line = (f"day: camera tick found in {Path(src).name} ({np.median(hit):.0f} dB over the hiss in the pauses, "
            f"{np.median([d for _, _, d in after]) if after else 0:.0f} dB after the repair)")
    return out, t0 - a, line


def main():
    import numpy as np
    args = [v for v in sys.argv[1:] if not v.startswith("--")]
    if not args: raise SystemExit(__doc__)
    src = Path(args[0]).expanduser()
    dur = float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                               capture_output=True, text=True).stdout.strip())
    t0, _, t1 = (args[1] if len(args) > 1 else "-").partition("-")
    t0 = float(t0) if t0 else 0.0; t1 = float(t1) if t1 else min(dur, t0 + 180.0)
    x = read(src, t0, t1); P, blocks = scan(x)
    for b0, c, db in blocks: print(f"  {t0 + b0:8.1f} s  phase {c:.2f}  {db:5.1f} dB")
    hit = [d for _, _, d in blocks if d >= FOUND_DB]
    print(f"{src.name}: {'TICK' if ticking(blocks) else 'clean'}, period {P:.6f} s, {len(hit)} of {len(blocks)} blocks over {FOUND_DB:.0f} dB"
          + (f", median {np.median(hit):.1f} dB" if hit else ""))
    if "--out" in sys.argv:
        y, nf, n = repair_long(x, P); out = Path(sys.argv[sys.argv.index("--out") + 1]).expanduser(); write(out, y)
        print(f"wrote {out} ({nf} of {n} frames touched)")


if __name__ == "__main__":
    main()
