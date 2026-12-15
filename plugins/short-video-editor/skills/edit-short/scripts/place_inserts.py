#!/usr/bin/env python3
"""Place inserts (images, quote cards, video clips) on the cut, at the right second.

Each insert fades in and out (0.3 s), sits centered and large, and, if it's a clip
with its own sound, the speaker's voice drops while it plays. Vintage News Channel:
run it BEFORE the style pass (inserts get the VHS look too). Modern Editorial: run it
AFTER, so documents and images stay sharp.

inserts.json:
  [
    {"file": "inserts/quote-card.png", "from": "0:23", "to": "0:32"},
    {"file": "inserts/clip-interview.mp4", "from": "1:57", "to": "2:03",
     "clip_from": "0:41", "audio": true, "voice": 0},
    {"file": "inserts/engraving.jpg", "from": 40.2, "to": 42.0, "full": true}
  ]

Fields: file, from, to (seconds or m:ss in the cut) are required.
  clip_from   where the clip starts (default 0)
  audio       play the clip's sound (default true for clips that have audio)
  voice       speaker's volume during the insert, 0-1 (default 0 if the clip plays sound, else 1)
  full        fill the whole 1080x1920 frame (hard cut, no fade), for "things to look at"
  width       force a width in pixels (default: images up to 900 px, clips up to 1080, max height 1500)

Usage:
  place_inserts.py cut.mp4 inserts.json out.mp4
"""
import argparse, json, os, re, shutil, subprocess, sys

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
W, H, FPS, FADE = 1080, 1920, 30, 0.3
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}


def probe(path):
    return subprocess.run([FFMPEG, "-hide_banner", "-i", path], capture_output=True, text=True).stderr


def size(path):
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", probe(path))
    return int(m[1]), int(m[2])


def duration(path):
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe(path)).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def has_audio(path):
    return "Audio:" in probe(path)


def secs(v):
    if isinstance(v, (int, float)):
        return float(v)
    parts = [float(p) for p in str(v).split(":")]
    return sum(p * 60 ** i for i, p in enumerate(reversed(parts)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cut"); ap.add_argument("inserts"); ap.add_argument("output")
    a = ap.parse_args()

    base = os.path.dirname(os.path.abspath(a.inserts))
    total = duration(a.cut)
    items = []
    for it in json.load(open(a.inserts)):
        p = it["file"] if os.path.isabs(it["file"]) else os.path.join(base, it["file"])
        if not os.path.exists(p):
            sys.exit(f"Missing insert: {p}")
        t0, t1 = secs(it["from"]), min(secs(it["to"]), total)
        if t1 <= t0:
            sys.exit(f"{p}: 'to' must be after 'from'")
        vid = os.path.splitext(p)[1].lower() in VIDEO_EXT
        audio = bool(it.get("audio", vid)) and vid and has_audio(p)
        iw, ih = size(p)
        if it.get("full"):
            w, h = W, H
        else:
            w = int(it.get("width") or min(W if vid else 900, iw * 1500 / ih))
            h = int(w * ih / iw)
        items.append(dict(path=p, a=t0, b=t1, video=vid, audio=audio, full=bool(it.get("full")),
                          clip_from=secs(it.get("clip_from", 0)), w=w - w % 2, h=h - h % 2,
                          voice=float(it.get("voice", 0.0 if audio else 1.0))))
    items.sort(key=lambda x: x["a"])

    inputs = ["-i", a.cut]
    for k, it in enumerate(items, 1):
        d = it["b"] - it["a"]
        if it["video"]:
            inputs += ["-ss", f"{it['clip_from']:.3f}", "-t", f"{d:.3f}", "-i", it["path"]]
        else:
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", it["path"]]
        it["idx"] = k

    fc = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1[v0]"]
    last = "v0"
    for k, it in enumerate(items, 1):
        d = it["b"] - it["a"]
        if it["full"]:
            fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
            fades = ""
        else:
            fit = f"scale={it['w']}:{it['h']}"
            fades = f",fade=t=in:st=0:d={FADE}:alpha=1,fade=t=out:st={max(0, d - FADE):.3f}:d={FADE}:alpha=1"
        fc.append(f"[{it['idx']}:v]fps={FPS},{fit},setsar=1,format=yuva420p{fades},"
                  f"setpts=PTS-STARTPTS+{it['a']:.3f}/TB[i{k}]")
        fc.append(f"[{last}][i{k}]overlay=x=(W-w)/2:y=(H-h)/2:eof_action=pass:"
                  f"enable='between(t,{it['a']:.3f},{it['b']:.3f})'[o{k}]")
        last = f"o{k}"
    fc.append(f"[{last}]format=yuv420p[v]")

    vol = "1"
    for it in items:
        if it["voice"] < 1.0:
            vol = f"if(between(t,{it['a']:.3f},{it['b']:.3f}),{it['voice']},{vol})"
    fc.append(f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume='{vol}':eval=frame[voz]")
    labels = ["[voz]"]
    for k, it in enumerate(items, 1):
        if it["audio"]:
            d, ms = it["b"] - it["a"], int(it["a"] * 1000)
            fc.append(f"[{it['idx']}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                      f"afade=t=in:d=0.05,afade=t=out:st={max(0, d - 0.08):.3f}:d=0.08,adelay={ms}|{ms}[c{k}]")
            labels.append(f"[c{k}]")
    fc.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[a]")

    subprocess.run([FFMPEG, "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(fc),
                    "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264", "-crf", "16",
                    "-preset", "fast", "-c:a", "aac", "-b:a", "192k", a.output], check=True)
    print(f"ok {a.output}: {len(items)} inserts placed")


if __name__ == "__main__":
    main()
