#!/usr/bin/env python3
"""Find where the voice really starts, and optionally trim the video there.

Whisper word timestamps can be up to ~0.7 s early, so a cut placed on them shows
the speaker's mouth moving with no sound. This measures energy instead:
RMS every 50 ms, first window above the threshold (default -40 dBFS).

Usage:
  voice_onset.py input.mp4                      # print onset in seconds
  voice_onset.py input.mp4 --from 12.3          # search starting at 12.3 s (for joins)
  voice_onset.py input.mp4 --trim out.mp4       # cut so the video starts 0.1 s before the voice
"""
import argparse, array, math, os, shutil, subprocess, sys

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
RATE = 16000


def onset(path, start=0.0, threshold_db=-40.0, window=0.05, max_search=30.0):
    cmd = [FFMPEG, "-v", "error", "-ss", str(start), "-t", str(max_search), "-i", path,
           "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    samples = array.array("h", raw)
    if sys.byteorder == "big":
        samples.byteswap()
    n = int(RATE * window)
    for i in range(0, len(samples) - n, n):
        chunk = samples[i:i + n]
        rms = math.sqrt(sum(s * s for s in chunk) / n) / 32768.0
        if rms > 0 and 20 * math.log10(rms) > threshold_db:
            return start + i / RATE
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("--from", dest="start", type=float, default=0.0, help="search from this second")
    ap.add_argument("--threshold", type=float, default=-40.0, help="dBFS (default -40)")
    ap.add_argument("--lead", type=float, default=0.1, help="seconds kept before the voice (default 0.1)")
    ap.add_argument("--trim", metavar="OUT", help="write a copy that starts at onset - lead")
    a = ap.parse_args()

    t = onset(a.input, a.start, a.threshold)
    if t is None:
        sys.exit("No voice found above the threshold. Try --threshold -45.")
    cut = max(0.0, t - a.lead)
    print(f"voice starts at {t:.2f} s -> cut at {cut:.2f} s")
    if a.trim:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{cut:.3f}", "-i", a.input,
                        "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac", "-b:a", "192k",
                        a.trim], check=True)
        lead = onset(a.trim, 0.0, a.threshold)
        print(f"check: {a.trim} has {lead:.2f} s of silence before the voice")


if __name__ == "__main__":
    main()
