#!/usr/bin/env python3
"""Modern Editorial look: soft light on the speaker, the room still visible, a brand bar on top,
a headline that comes and goes, and small subtitles under the chin.

With --light (macOS), Apple Vision separates the speaker from the background so the
background can sit slightly darker and less saturated while the face stays as shot.
Without it, a gentle global grade is applied.

Usage:
  editorial_pass.py cut.mp4 out.mp4 --brand "S E C O N D   B R A I N" --headline "We already live in 1984" --subs subs.ass
  editorial_pass.py cut.mp4 out.mp4 --light --headline-at 0 --headline-at 41.5   # a headline per topic change
"""
import argparse, glob, os, shutil, subprocess, sys, tempfile

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1080, 1920


def esc(s):
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def masks(video, tmp, fps):
    """Person masks with Vision (macOS). Returns the mask folder or None."""
    if sys.platform != "darwin" or not shutil.which("swift"):
        print("--light needs macOS with Swift; using a global grade instead.")
        return None
    frames, out = os.path.join(tmp, "frames"), os.path.join(tmp, "masks")
    os.makedirs(frames); os.makedirs(out)
    subprocess.run([FFMPEG, "-v", "error", "-i", video, "-vf", f"fps={fps},scale=540:960",
                    os.path.join(frames, "%05d.png")], check=True)
    subprocess.run(["swift", os.path.join(HERE, "person_mask.swift"), frames, out], check=True)
    return out if glob.glob(os.path.join(out, "*.png")) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("output")
    ap.add_argument("--brand", default="", help="fixed text centered at the top")
    ap.add_argument("--brand-font", default="/System/Library/Fonts/HelveticaNeue.ttc")
    ap.add_argument("--accent", default="0x2BD67B", help="brand / accent color")
    ap.add_argument("--headline", default="", help="headline text")
    ap.add_argument("--headline-font", default="/System/Library/Fonts/Supplemental/Times New Roman.ttf")
    ap.add_argument("--headline-at", type=float, action="append", help="seconds where the headline shows (4 s each)")
    ap.add_argument("--subs", help=".ass subtitles (make_subs.py)")
    ap.add_argument("--light", action="store_true", help="separate speaker from background (macOS Vision)")
    ap.add_argument("--music", help="music under the voice"); ap.add_argument("--music-volume", type=float, default=0.14)
    a = ap.parse_args()

    tmp = tempfile.mkdtemp()
    inputs = ["-i", a.input]
    f = []
    mdir = masks(a.input, tmp, 15) if a.light else None
    if mdir:
        inputs += ["-framerate", "15", "-i", os.path.join(mdir, "%05d.png")]
        f.append(f"[1:v]fps=30,tmix=frames=3,scale={W}:{H},format=gray[m]")
        f.append(f"[0:v]scale={W}:{H},split[fg][bg]")
        f.append("[bg]eq=brightness=-0.09:saturation=0.75,colorbalance=gm=0.02:gh=0.03[bgd]")
        f.append("[fg][m]alphamerge[fga];[bgd][fga]overlay=0:0[lit]")
    else:
        f.append(f"[0:v]scale={W}:{H},eq=brightness=-0.03:saturation=0.9[lit]")

    ch = ["vignette=PI/5", "noise=alls=7:allf=t"]
    if a.brand:
        ch.append(f"drawtext=fontfile='{a.brand_font}':text='{esc(a.brand)}':fontsize=50:fontcolor={a.accent}:"
                  f"x=(w-tw)/2:y=90:shadowcolor=black@0.6:shadowx=0:shadowy=3")
    if a.headline:
        for t0 in (a.headline_at or [0.0]):
            t1 = t0 + 4
            alpha = f"if(lt(t,{t0 + 0.3}),(t-{t0})/0.3,if(gt(t,{t1 - 0.3}),({t1}-t)/0.3,1))"
            ch.append(f"drawtext=fontfile='{a.headline_font}':text='{esc(a.headline)}':fontsize=84:fontcolor=white:"
                      f"x=(w-tw)/2:y=180:alpha='{alpha}':enable='between(t,{t0},{t1})':"
                      f"shadowcolor=black@0.5:shadowx=0:shadowy=3")
    if a.subs:
        ch.append(f"ass='{a.subs}'")
    ch.append("format=yuv420p")
    f.append("[lit]" + ",".join(ch) + "[v]")

    if a.music:
        inputs += ["-stream_loop", "-1", "-i", a.music]
        mi = len([x for x in inputs if x == "-i"]) - 1
        f.append(f"[{mi}:a]volume={a.music_volume}[mus];[0:a][mus]amix=inputs=2:normalize=0:duration=first[a]")
    else:
        f.append("[0:a]anull[a]")

    subprocess.run([FFMPEG, "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]",
                    "-shortest", "-c:v", "libx264", "-crf", "17", "-preset", "fast", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", a.output], check=True)
    print(f"ok {a.output}. Next: inserts, then normalize to -14 LUFS and QA (SKILL.md step 6).")


if __name__ == "__main__":
    main()
