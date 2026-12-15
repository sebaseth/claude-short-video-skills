#!/usr/bin/env python3
"""News / CRT look: VHS color + tube-TV glass, with sharp graphics on top.

Order matters: the camera footage gets the VHS + tube treatment first, then the
graphics (logo, lower thirds, subtitles) go on top, straight and crisp, as if
they were broadcast over the picture.

Usage:
  vintage_news_pass.py cut.mp4 out.mp4
  vintage_news_pass.py cut.mp4 out.mp4 --subs subs.ass --overlay logo.png --overlay lower3.png@4.0-9.5
  vintage_news_pass.py cut.mp4 out.mp4 --tv-off --music music.mp3 --music-volume 0.10
  vintage_news_pass.py cut.mp4 out.mp4 --scanlines      # off by default, see note below

Scanlines: thin lines flicker on phones and laptops (moire + compression) and a
rolling tracking bar reads as a glitch, so both are off by default. If you turn
scanlines on, use ONE set only; two sets create moire.
"""
import argparse, os, shutil, subprocess, sys, tempfile

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
W, H = 1080, 1920


def duration(path):
    out = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True).stderr
    for line in out.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    sys.exit(f"Could not read duration of {path}")


def make_corners(path, radius=70, soft=14):
    """Dark rounded corners of a tube screen, rendered once to a PNG."""
    R = radius
    a = (f"255*clip((hypot(max(max({R}-X\\,X-{W - 1 - R})\\,0)\\,max(max({R}-Y\\,Y-{H - 1 - R})\\,0))-{R})/{soft}+1\\,0\\,1)")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={W}x{H}:d=1,format=rgba",
                    "-vf", f"geq=r=0:g=0:b=0:a='{a}'", "-frames:v", "1", path], check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="1080x1920 cut with the voice")
    ap.add_argument("output")
    ap.add_argument("--subs", help=".ass subtitles, burned on top (sharp)")
    ap.add_argument("--overlay", action="append", default=[], metavar="PNG[@START-END]",
                    help="transparent 1080x1920 PNG on top of the tube; optional time range in seconds")
    ap.add_argument("--music", help="music file, looped and faded under the voice")
    ap.add_argument("--music-volume", type=float, default=0.10)
    ap.add_argument("--tv-off", action="store_true", help="end with the TV switching off (adds 1 s)")
    ap.add_argument("--scanlines", action="store_true", help="one set of scanlines (off by default)")
    ap.add_argument("--warmth", type=float, default=-0.03, help="red shadows/mids shift; negative tames orange light")
    a = ap.parse_args()

    dur = duration(a.input)
    tail = 1.0 if a.tv_off else 0.0
    total = dur + tail
    tmp = tempfile.mkdtemp()
    corners = os.path.join(tmp, "corners.png")
    make_corners(corners)

    inputs = ["-i", a.input, "-loop", "1", "-i", corners]
    idx = 2
    overlays = []
    for spec in a.overlay:
        png, _, rng = spec.partition("@")
        start, end = (rng.split("-") + [None])[:2] if rng else (0, total)
        inputs += ["-loop", "1", "-i", png]
        overlays.append((idx, float(start), float(end or total)))
        idx += 1
    music_idx = None
    if a.music:
        inputs += ["-stream_loop", "-1", "-i", a.music]
        music_idx = idx

    f = []
    # 1) VHS: lose resolution, split the color channels, push saturation, tame orange.
    vhs = (f"scale=432:768,scale={W}:{H}:flags=bilinear,rgbashift=rh=6:bh=-6:rv=1,"
           f"colorbalance=rs={a.warmth}:rm={a.warmth},eq=saturation=1.3:contrast=1.1:gamma_r=0.98")
    # 2) Tube glass: slight barrel bulge (crop 3% back in so framing holds), glow, grain, vignette.
    tube = (f"lenscorrection=k1=0.05:k2=0.01,crop=1044:1856,scale={W}:{H},setsar=1,split[ta][tb];"
            f"[tb]gblur=sigma=16[tg];[ta][tg]blend=all_mode=screen:all_opacity=0.14,"
            f"noise=alls=18:allf=t+u,vignette=PI/3.6")
    if a.scanlines:
        tube += ",drawgrid=w=iw:h=6:t=2:c=black@0.2"
    f.append(f"[0:v]{vhs},{tube}[t0];[t0][1:v]overlay=0:0,tpad=stop_duration={tail}:stop_mode=clone[cam]")

    prev = "cam"
    for k, (i, s, e) in enumerate(overlays):
        f.append(f"[{prev}][{i}:v]overlay=0:0:enable='between(t,{s},{e})'[o{k}]")
        prev = f"o{k}"

    top = []
    if a.subs:
        top.append(f"ass='{a.subs}'")
    if a.tv_off:
        E = dur
        top += [f"drawbox=x=0:y=0:w={W}:h='{H // 2}*min(1\\,(t-{E})/0.22)':c=black:t=fill:enable='gte(t,{E})'",
                f"drawbox=x=0:y='{H}-{H // 2}*min(1\\,(t-{E})/0.22)':w={W}:h={H // 2}:c=black:t=fill:enable='gte(t,{E})'",
                f"drawbox=x='{W // 2}-{W // 2}*max(0.02\\,1-(t-{E}-0.22)/0.25)':y={H // 2 - 5}:"
                f"w='{W}*max(0.02\\,1-(t-{E}-0.22)/0.25)':h=10:c=white:t=fill:enable='between(t,{E + 0.2},{E + 0.47})'",
                f"drawbox=x=0:y=0:w={W}:h={H}:c=black:t=fill:enable='gte(t,{E + 0.47})'",
                f"drawbox=x={W // 2 - 12}:y={H // 2 - 12}:w=24:h=24:c=white:t=fill:enable='between(t,{E + 0.47},{E + 0.7})'"]
    top.append("noise=alls=8:allf=t,format=yuv420p")
    f.append(f"[{prev}]" + ",".join(top) + "[v]")

    mix = [f"[0:a]apad=pad_dur={tail}[voz]"]
    labels = ["[voz]"]
    if music_idx is not None:
        mix.append(f"[{music_idx}:a]atrim=0:{total},volume={a.music_volume},afade=t=in:d=0.5,"
                   f"afade=t=out:st={max(0, dur - 0.5)}:d=0.5[mus]")
        labels.append("[mus]")
    if a.tv_off:
        mix.append(f"aevalsrc=exprs='0.5*sin(2*PI*t*(7000-6500*t))*exp(-4*t)+0.6*sin(2*PI*55*t)*exp(-9*t)':"
                   f"d=0.8:s=48000,aformat=channel_layouts=stereo,volume=0.5,adelay={int(dur * 1000)}:all=1[off]")
        labels.append("[off]")
    mix.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=first,atrim=0:{total}[a]")

    graph = ";".join(f + mix)
    subprocess.run([FFMPEG, "-v", "error", "-y"] + inputs +
                   ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
                    "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", a.output], check=True)
    print(f"ok {a.output} ({total:.1f} s). Next: normalize to -14 LUFS and QA (see SKILL.md step 6).")


if __name__ == "__main__":
    main()
