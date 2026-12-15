#!/usr/bin/env python3
"""Check a finished short before it goes out, and write what was checked.

Writes, next to the video, a `qa/` folder with:
  contact-sheet.jpg   one frame every 4 s, all on one page, to look at in seconds
  frames/             the same frames, full size
  transcript.txt      the final file transcribed end to end (if Whisper is installed)
  qa.md               loudness, true peak, leading silence, repeated phrases, and what this does NOT check

Usage:
  qa_check.py final.mp4
  qa_check.py final.mp4 --language es
"""
import argparse, glob, json, os, re, shutil, subprocess, sys

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from voice_onset import onset  # noqa: E402


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def duration(path):
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", run([FFMPEG, "-i", path]).stderr).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def transcribe(path, language):
    """Word-level transcript with mlx-whisper or openai-whisper, whichever is installed."""
    try:
        import mlx_whisper
        r = mlx_whisper.transcribe(path, path_or_hf_repo="mlx-community/whisper-large-v3-turbo",
                                   word_timestamps=True, language=language)
    except ImportError:
        try:
            import whisper
            r = whisper.load_model("turbo").transcribe(path, word_timestamps=True, language=language)
        except ImportError:
            return None, []
    words = [w for s in r["segments"] for w in s.get("words", [])]
    return r["text"], words


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video"); ap.add_argument("--language")
    a = ap.parse_args()

    qa = os.path.join(os.path.dirname(os.path.abspath(a.video)), "qa")
    fr = os.path.join(qa, "frames")
    os.makedirs(fr, exist_ok=True)
    for f in glob.glob(os.path.join(fr, "*.jpg")):
        os.remove(f)
    run([FFMPEG, "-y", "-i", a.video, "-vf", "fps=1/4,scale=360:-2", os.path.join(fr, "frame-%03d.jpg")])
    n = len(glob.glob(os.path.join(fr, "*.jpg")))
    cols = 6
    run([FFMPEG, "-y", "-i", a.video, "-vf", f"fps=1/4,scale=270:-2,tile={cols}x{max(1, -(-n // cols))}:padding=6:color=white",
         "-frames:v", "1", os.path.join(qa, "contact-sheet.jpg")])

    err = run([FFMPEG, "-hide_banner", "-nostats", "-i", a.video, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    summ = err[err.rfind("Summary:"):]
    I = re.search(r"I:\s+(-?[\d.]+) LUFS", summ)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ)
    lead = onset(a.video)

    text, words = transcribe(a.video, a.language)
    reps = []
    if text is not None:
        open(os.path.join(qa, "transcript.txt"), "w").write(text.strip() + "\n")
        toks = [re.sub(r"[^\w']", "", w["word"].lower()) for w in words]
        for k in (5, 4, 3):
            for i in range(len(toks) - 2 * k + 1):
                if toks[i:i + k] == toks[i + k:i + 2 * k] and all(toks[i:i + k]):
                    reps.append(f'{words[i]["start"]:.1f} s "{" ".join(toks[i:i + k])}"')

    loud = float(I[1]) if I else None
    lines = [f"# QA: {os.path.basename(a.video)}", "",
             f"- Length: {duration(a.video):.1f} s",
             f"- Loudness: {I[1] if I else '?'} LUFS (target -14) {'OK' if loud and abs(loud + 14) <= 1 else 'CHECK'}; "
             f"true peak {tp[1] if tp else '?'} dBFS",
             f"- Silence before the voice: {lead:.2f} s {'OK' if lead is not None and lead < 0.15 else 'CHECK (should be < 0.15 s)'}"
             if lead is not None else "- Silence before the voice: no voice found",
             f"- Frames every 4 s: {n}, see `qa/contact-sheet.jpg`",
             "- Transcript: " + ("`qa/transcript.txt`" if text is not None else "skipped (install mlx-whisper or openai-whisper)"),
             "- Repeated phrases: " + (("none" if not reps else "; ".join(reps[:10])) if text is not None else "not checked"),
             "", "Not checked by this script: subtle chopped words, subtitle sync, music covering a word,",
             "an insert hiding something important. A person checks those on the contact sheet and the video.", ""]
    open(os.path.join(qa, "qa.md"), "w").write("\n".join(lines))
    print("\n".join(lines[2:8]))


if __name__ == "__main__":
    main()
