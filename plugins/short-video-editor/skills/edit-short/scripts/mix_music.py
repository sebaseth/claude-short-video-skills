#!/usr/bin/env python3
"""Put background music under the voice at a level you can trust, by measuring it.

"Volume 0.1" means nothing on its own: a quiet track and a loud one end up miles
apart. This measures the loudness of the voice and of the music (EBU R128, LUFS)
and sets the music a fixed number of LU below the voice (default 14 LU, tuned by ear on real shorts: clearly
there, never fighting the words). It loops or trims the music to the video length,
fades it in and out, and normalizes the final mix to -14 LUFS for social platforms.

Usage:
  mix_music.py cut.mp4 music.mp3 out.mp4
  mix_music.py cut.mp4 music.mp3 out.mp4 --below 18      # quieter, for dense talk
  mix_music.py cut.mp4 music.mp3 --music-only music-fitted.mp3   # deliver the music separately
"""
import argparse, json, os, re, shutil, subprocess, sys

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"


def lufs(path, extra=None):
    cmd = [FFMPEG, "-hide_banner", "-nostats", "-i", path] + (extra or []) + \
          ["-map", "0:a:0", "-af", "ebur128", "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    if not m:
        sys.exit(f"Could not measure loudness of {path}")
    return float(m[-1])


def duration(path):
    err = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video"); ap.add_argument("music"); ap.add_argument("output", nargs="?")
    ap.add_argument("--below", type=float, default=14.0, help="LU the music sits under the voice (default 14)")
    ap.add_argument("--target", type=float, default=-14.0, help="final loudness in LUFS (default -14)")
    ap.add_argument("--music-only", metavar="OUT", help="write only the fitted, leveled music track")
    a = ap.parse_args()
    if not a.output and not a.music_only:
        sys.exit("Give an output video or --music-only OUT")

    dur = duration(a.video)
    voice, music = lufs(a.video), lufs(a.music)
    gain = (voice - a.below) - music
    print(f"voice {voice:.1f} LUFS, music {music:.1f} LUFS -> music gain {gain:+.1f} dB")
    fit = (f"aloop=loop=-1:size=2e9,atrim=0:{dur:.3f},volume={gain:.2f}dB,"
           f"afade=t=in:d=0.5,afade=t=out:st={max(0, dur - 1.0):.3f}:d=1.0")

    if a.music_only:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", a.music, "-af", fit, "-b:a", "256k", a.music_only], check=True)
        print(f"ok {a.music_only}")
    if a.output:
        tmp = a.output + ".premix.mkv"
        graph = f"[1:a]{fit}[m];[0:a][m]amix=inputs=2:normalize=0:duration=first[a]"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", a.video, "-i", a.music, "-filter_complex", graph,
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "pcm_s16le", tmp], check=True)
        normalize(tmp, a.output, a.target)
        os.remove(tmp)
        print(f"ok {a.output}: final {lufs(a.output):.1f} LUFS")


def normalize(src, out, target=-14.0):
    """Two-pass loudnorm: measure first, then apply, so short videos land on target too."""
    ln = f"loudnorm=I={target}:TP=-1.5:LRA=11"
    err = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", src, "-map", "0:a:0", "-af",
                          ln + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
    ln += (f":measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
           f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", src, "-map", "0:v?", "-map", "0:a:0", "-af", ln,
                    "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out],
                   check=True)

if __name__ == "__main__":
    main()
