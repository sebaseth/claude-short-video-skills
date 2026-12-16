# Editing tools

Tools version: 1

Write each block below to `~/.short-video-editor/tools/<file name>`, exactly as it is. They read and write only the video files you pass them, and call `ffmpeg` from your PATH.

## voice_onset.py

```python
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

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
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
```

## make_subs.py

```python
"""Turn an .srt into a styled .ass for burning into a 1080x1920 short.

Defaults match the Modern Editorial style: small, normal subtitles just under the chin
(y = 72% of the frame), at most two short lines, never edge to edge.

Usage:
  make_subs.py subtitles.srt subs.ass
  make_subs.py subtitles.srt subs.ass --font "Helvetica Neue" --size 78 --y 0.72
"""
import argparse, re

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,4,2,5,120,120,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def ass_time(h, m, s, ms):
    cs = int(ms.ljust(3, "0")[:3]) // 10
    return f"{int(h)}:{int(m):02d}:{int(s):02d}.{cs:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("srt")
    ap.add_argument("out")
    ap.add_argument("--font", default="Helvetica Neue")
    ap.add_argument("--size", type=int, default=78)
    ap.add_argument("--y", type=float, default=0.72, help="vertical position, 0-1 (default 0.72)")
    a = ap.parse_args()

    y = int(1920 * a.y)
    events = []
    for block in re.split(r"\n\s*\n", open(a.srt, encoding="utf-8-sig").read().strip()):
        lines = block.strip().splitlines()
        for i, line in enumerate(lines):
            m = TIME.search(line)
            if m:
                g = m.groups()
                text = r"\N".join(l.strip() for l in lines[i + 1:] if l.strip())
                events.append(f"Dialogue: 0,{ass_time(*g[:4])},{ass_time(*g[4:])},Sub,,0,0,0,,"
                              f"{{\\an5\\pos(540,{y})\\blur3}}{text}")
                break
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(HEADER.format(font=a.font, size=a.size) + "\n".join(events) + "\n")
    print(f"{len(events)} subtitles -> {a.out}")


if __name__ == "__main__":
    main()
```

## editorial_pass.py

```python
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

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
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
```

## vintage_news_pass.py

```python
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

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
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
```

## place_inserts.py

```python
"""Place inserts on the cut at the right second, in the way each style shows them.

Never a small picture floating over the speaker's face: it looks raw. Each insert
has a mode:

  full          (both styles) hard cut to the image or clip filling the whole frame.
                For "things to look at": photos, paintings, archive footage.
  card          (Modern Editorial) a document or screenshot slides up from the bottom,
                rounded corners and a shadow; the speaker's face stays visible above.
                For "things to read": posts, papers, headlines. Images only.
  tv            (Vintage News Channel) a news panel in the lower half: dark screen with a
                header, showing an image or a quote typed in monospace with its source.
                A grey flash when it comes on.
  lower-third   (Vintage News Channel) name bar with a detail line and color stripes, for
                whoever is on screen in archive footage.
  words         (all styles) one of the creator's key phrases in big letters, at the moment
                they say it. The look follows --look: "editorial" = white serif with the
                keyword in green italic; "news" = black monospace on a yellow box, second
                line on a magenta box.

  name          (Modern Editorial) full-screen dark card with a person's name: first word in
                white serif, second in green italic, each sliding in from its side, plus a
                small detail line. For someone who isn't on camera.

Cards can also underline their key line when it's said: "underline": [x, y, width] in the
card image's own pixels, and "underline_at": the second the phrase is spoken.

Order with the style pass:
  Modern Editorial: run everything AFTER editorial_pass.py, so images stay sharp.
  Vintage News Channel: run "full" inserts BEFORE vintage_news_pass.py (archive footage
  gets the VHS look too) and "tv" / "lower-third" AFTER it (graphics stay crisp on top).

inserts.json:
  [
    {"mode": "full", "file": "inserts/engraving.jpg", "from": 40.2, "to": 42.0},
    {"mode": "full", "file": "inserts/interview.mp4", "from": "1:57", "to": "2:03",
     "clip_from": "0:41", "audio": true, "voice": 0},
    {"mode": "card", "file": "inserts/post.png", "from": 12.0, "to": 17.5},
    {"mode": "tv", "text": "Sam Altman, CEO of OpenAI: \\"AI systems vastly beyond our understanding...\\"",
     "source": "SOURCE: BLOG POST - NOV 30, 2026", "from": 38.4, "to": 43.4},
    {"mode": "lower-third", "name": "George Orwell - 1949", "detail": "\\"1984\\"", "from": 56.4, "to": 60.0},
    {"mode": "words", "text": "They are", "keyword": "serialized", "from": 82.5, "to": 86.5}
  ]

Common fields: from, to (seconds or m:ss in the cut). For clips: clip_from (default 0),
audio (default true if the clip has sound), voice (speaker's volume 0-1 while it plays;
default 0 if the clip plays sound, else 1).

Usage:
  place_inserts.py cut.mp4 inserts.json out.mp4 --look editorial|news [--brand "SECOND BRAIN"] [--accent 0x2BD67B] [--subs subs.ass]
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, textwrap

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
W, H, FPS = 1080, 1920, 30
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
MONO = next((f for f in ["/System/Library/Fonts/Menlo.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
             if os.path.exists(f)), "")
SERIF = "/System/Library/Fonts/Supplemental/Times New Roman.ttf"
SERIF_IT = "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf"
# News panel geometry (lower half, leaves the face and the top graphics free)
TV_X, TV_Y, TV_W, TV_H = 90, 700, 900, 500
CARD_W, CARD_TOP_MIN, CARD_BOTTOM, CARD_MAX_H = 900, 760, 1640, 1060  # short cards sit low, tall ones rise


def probe(path):
    return subprocess.run([FFMPEG, "-hide_banner", "-i", path], capture_output=True, text=True).stderr


def size(path):
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", probe(path))
    return int(m[1]), int(m[2])


def duration(path):
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe(path)).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def secs(v):
    if isinstance(v, (int, float)):
        return float(v)
    return sum(float(p) * 60 ** i for i, p in enumerate(reversed(str(v).split(":"))))


def ff(*args):
    subprocess.run([FFMPEG, "-v", "error", "-y", *args], check=True)


def make_card(src, out, tmp):
    """Image -> rounded card with a soft shadow, as a transparent PNG."""
    iw, ih = size(src)
    w = CARD_W
    h = min(int(w * ih / iw), CARD_MAX_H)
    w, h = w - w % 2, h - h % 2
    r, pad = 28, 40
    alpha = (f"255*lte(hypot(max(max({r}-X\\,X-{w - 1 - r})\\,0)\\,max(max({r}-Y\\,Y-{h - 1 - r})\\,0))\\,{r})")
    card = os.path.join(tmp, "card-core.png")
    ff("-i", src, "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},format=rgba,"
       f"geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='{alpha}'", "-frames:v", "1", card)
    ff("-f", "lavfi", "-i", f"color=black@0:s={w + 2 * pad}x{h + 2 * pad},format=rgba", "-i", card,
       "-filter_complex", f"[1]geq=r=0:g=0:b=0:a='alpha(X,Y)*0.55',pad={w + 2 * pad}:{h + 2 * pad}:{pad}:{pad + 12}:color=black@0,"
       f"gblur=sigma=18[sh];[0][sh]overlay[b];[b][1]overlay={pad}:{pad}", "-frames:v", "1", out)
    return w + 2 * pad, h + 2 * pad, pad


def make_tv(it, out, tmp, brand, accent):
    """News panel as a transparent PNG: header, content (image or monospace quote), source."""
    # draw on a panel-sized canvas (local coords), then pad to the full frame
    g = [f"color=0x0b0f14@0.9:s={TV_W}x{TV_H},format=rgba",
         f"drawbox=x=0:y=0:w={TV_W}:h={TV_H}:c=0xcfd6dc@0.95:t=4"]
    head = f"{brand} NEWS".strip() if brand else "NEWS"
    hf = os.path.join(tmp, f"head{id(it)}.txt"); open(hf, "w").write(head)
    g.append(f"drawtext=fontfile='{MONO}':textfile='{hf}':fontsize=26:fontcolor=white:x=28:y=24")
    stripes = ["0x2BD67B", "0x1EC8FF", "0xFF3DA5", "0xFFE14D"]
    for k, c in enumerate(stripes):
        g.append(f"drawbox=x={28 + k * 70}:y=62:w=66:h=6:c={c}:t=fill")
    inputs = []
    if it.get("text"):
        tf = os.path.join(tmp, f"q{id(it)}.txt")
        open(tf, "w").write("\n".join(textwrap.wrap(it["text"].upper(), 38)))
        g.append(f"drawtext=fontfile='{MONO}':textfile='{tf}':fontsize=32:line_spacing=10:fontcolor=white:"
                 f"x=28:y=96")
    if it.get("source"):
        sf = os.path.join(tmp, f"s{id(it)}.txt"); open(sf, "w").write(it["source"].upper())
        g.append(f"drawtext=fontfile='{MONO}':textfile='{sf}':fontsize=20:fontcolor=0x9aa4ad:"
                 f"x=28:y={TV_H - 44}")
    pad = f"pad={W}:{H}:{TV_X}:{TV_Y}:color=black@0"
    if it.get("file"):
        cw, ch = TV_W - 56, TV_H - 150
        vf = (",".join(g) + f"[p];[0]scale={cw}:{ch}:force_original_aspect_ratio=decrease[img];"
              f"[p][img]overlay=28+({cw}-w)/2:92,{pad}")
        ff("-i", it["file"], "-filter_complex", vf, "-frames:v", "1", out)
    else:
        ff("-f", "lavfi", "-i", ",".join(g) + "," + pad, "-frames:v", "1", out)

def make_lower_third(it, out, tmp, accent):
    y = 1500
    nf = os.path.join(tmp, f"n{id(it)}.txt"); open(nf, "w").write(it["name"].upper())
    g = [f"color=black@0:s={W}x{H},format=rgba",
         f"drawtext=fontfile='{MONO}':textfile='{nf}':fontsize=34:fontcolor=white:box=1:boxcolor=0xFF3DA5:"
         f"boxborderw=12:x=80:y={y}"]
    if it.get("detail"):
        df = os.path.join(tmp, f"d{id(it)}.txt"); open(df, "w").write(it["detail"].upper())
        g.append(f"drawtext=fontfile='{MONO}':textfile='{df}':fontsize=26:fontcolor=black:box=1:boxcolor=white:"
                 f"boxborderw=10:x=80:y={y + 70}")
    for k, c in enumerate(["0xFF3DA5", "0x1EC8FF", "0xFFE14D", "0x2BD67B", "0x8A5CFF", "0xFF7A1A"]):
        g.append(f"drawbox=x={80 + k * 44}:y={y + 124}:w=40:h=8:c={c}:t=fill")
    ff("-f", "lavfi", "-i", ",".join(g), "-frames:v", "1", out)


def make_words(it, out, tmp, look, accent, serif, serif_it):
    """Key phrase in big letters, transparent PNG. Text comes only from what the creator said."""
    lines = [l for l in (it.get("text", ""), it.get("keyword", "")) if l]
    g = [f"color=black@0:s={W}x{H},format=rgba"]
    if look == "news":
        y = 1040
        for k, (line, bg) in enumerate(zip(lines, ["0xFFE600", "0xFF2BD6"])):
            f = os.path.join(tmp, f"w{id(it)}{k}.txt"); open(f, "w").write(" " + line.upper() + " ")
            g.append(f"drawtext=fontfile='{MONO}':textfile='{f}':fontsize=96:fontcolor=black:box=1:boxcolor={bg}:"
                     f"boxborderw=14:x=(w-tw)/2:y={y}")
            y += 136
    else:
        y = 1120
        for k, line in enumerate(lines):
            f = os.path.join(tmp, f"w{id(it)}{k}.txt"); open(f, "w").write(line)
            key = k == len(lines) - 1 and it.get("keyword")
            g.append(f"drawtext=fontfile='{serif_it if key else serif}':textfile='{f}':fontsize=110:"
                     f"fontcolor={accent if key else 'white'}:x=(w-tw)/2:y={y}:shadowcolor=black@0.6:shadowx=0:shadowy=4")
            y += 124
    ff("-f", "lavfi", "-i", ",".join(g), "-frames:v", "1", out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cut"); ap.add_argument("inserts"); ap.add_argument("output")
    ap.add_argument("--brand", default="", help="brand name shown in the news panel header")
    ap.add_argument("--accent", default="0x2BD67B")
    ap.add_argument("--look", choices=["editorial", "news"], default="editorial", help="how 'words' inserts look")
    ap.add_argument("--serif", default=SERIF, help="serif font for editorial words (e.g. IM Fell)")
    ap.add_argument("--serif-italic", default=SERIF_IT)
    ap.add_argument("--subs", help=".ass subtitles: on top of full-screen images, under cards and panels")
    a = ap.parse_args()

    base = os.path.dirname(os.path.abspath(a.inserts))
    total = duration(a.cut)
    tmp = tempfile.mkdtemp()
    items = []
    for n, it in enumerate(json.load(open(a.inserts))):
        mode = it.get("mode", "full")
        if mode not in ("full", "card", "tv", "lower-third", "words", "name"):
            sys.exit(f"Unknown mode '{mode}'. Use full, card, tv, lower-third, words or name.")
        if it.get("file"):
            it["file"] = it["file"] if os.path.isabs(it["file"]) else os.path.join(base, it["file"])
            if not os.path.exists(it["file"]):
                sys.exit(f"Missing insert: {it['file']}")
        x = dict(mode=mode, a=secs(it["from"]), b=min(secs(it["to"]), total), voice=1.0, audio=False)
        if x["b"] <= x["a"]:
            sys.exit(f"Insert {n}: 'to' must be after 'from'")
        if mode == "full":
            x["path"] = it["file"]
            x["source"] = it.get("source")
            x["video"] = os.path.splitext(it["file"])[1].lower() in VIDEO_EXT
            x["audio"] = bool(it.get("audio", x["video"])) and x["video"] and "Audio:" in probe(it["file"])
            x["clip_from"] = secs(it.get("clip_from", 0))
            x["voice"] = float(it.get("voice", 0.0 if x["audio"] else 1.0))
        elif mode == "card":
            x["path"] = os.path.join(tmp, f"card{n}.png")
            x["cw"], x["ch"], x["pad"] = make_card(it["file"], x["path"], tmp)
            x["video"] = False
            if it.get("underline"):
                iw, ih = size(it["file"])
                sc = (x["cw"] - 2 * x["pad"]) / iw
                ux, uy, uw = it["underline"]
                x["ul"] = (ux * sc, uy * sc, uw * sc, secs(it.get("underline_at", it["from"])))
        elif mode == "name":
            x["video"] = False; x["path"] = None
            first, _, second = it["name"].partition(" ")
            for key, val in (("first", first), ("second", second), ("detail", it.get("detail", ""))):
                f = os.path.join(tmp, f"name{n}{key}.txt"); open(f, "w").write(val.upper() if key == "detail" else val)
                x[key] = f
        elif mode == "words":
            x["path"] = os.path.join(tmp, f"words{n}.png"); x["video"] = False
            make_words(it, x["path"], tmp, a.look, a.accent, a.serif, a.serif_italic)
        elif mode == "tv":
            x["path"] = os.path.join(tmp, f"tv{n}.png"); make_tv(it, x["path"], tmp, a.brand, a.accent); x["video"] = False
        else:
            x["path"] = os.path.join(tmp, f"lt{n}.png"); make_lower_third(it, x["path"], tmp, a.accent); x["video"] = False
        items.append(x)
    items.sort(key=lambda x: x["a"])

    inputs = ["-i", a.cut]
    for k, it in enumerate(items, 1):
        d = it["b"] - it["a"]
        if it["path"] is None:
            continue
        if it["video"]:
            inputs += ["-ss", f"{it['clip_from']:.3f}", "-t", f"{d:.3f}", "-i", it["path"]]
        else:
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", it["path"]]
        it["idx"] = len([x for x in inputs if x == "-i"]) - 1

    fc = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1[v0]"]
    last = "v0"
    # full-screen inserts first, then subtitles (they stay readable on top of images),
    # then cards / news panels / lower thirds, which cover the subtitles while they are on
    order = [k for k, it in enumerate(items, 1) if it["mode"] == "full"] + ["subs"] + \
            [k for k, it in enumerate(items, 1) if it["mode"] != "full"]
    for k in order:
        if k == "subs":
            if a.subs:
                fc.append(f"[{last}]ass='{a.subs}'[vs]"); last = "vs"
            continue
        it = items[k - 1]
        t0, t1 = it["a"], it["b"]
        on = f"enable='between(t,{t0:.3f},{t1:.3f})'"
        if it["mode"] == "full":
            fc.append(f"[{it['idx']}:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                      f"setsar=1,setpts=PTS-STARTPTS+{t0:.3f}/TB[i{k}]")
            fc.append(f"[{last}][i{k}]overlay=0:0:eof_action=pass:{on}[o{k}]")
            if it.get("source"):
                sf = os.path.join(tmp, f"src{k}.txt"); open(sf, "w").write(it["source"].upper())
                fc.append(f"[o{k}]drawtext=fontfile='{MONO}':textfile='{sf}':fontsize=22:fontcolor=0xb0b0b0:"
                          f"x=(w-tw)/2:y=1850:shadowcolor=black@0.7:shadowx=0:shadowy=2:{on}[o{k}s]")
                last = f"o{k}s"; continue
        elif it["mode"] == "name":
            ease = f"pow(max(0\\,1-(t-{t0:.3f})/0.3)\\,3)"
            fc.append(f"[{last}]drawbox=x=0:y=0:w={W}:h={H}:c=0x050505:t=fill:{on},"
                      f"drawtext=fontfile='{a.serif}':textfile='{it['first']}':fontsize=190:fontcolor=white:"
                      f"x='(w-tw)/2-500*{ease}':y=700:{on},"
                      f"drawtext=fontfile='{a.serif_italic}':textfile='{it['second']}':fontsize=190:fontcolor={a.accent}:"
                      f"x='(w-tw)/2+500*{ease}':y=880:{on},"
                      f"drawtext=fontfile='{MONO}':textfile='{it['detail']}':fontsize=32:fontcolor=0x9a9a9a:"
                      f"x=(w-tw)/2:y=1130:enable='between(t,{t0 + 0.15:.3f},{t1:.3f})'[o{k}]")
        elif it["mode"] == "card":
            fc.append(f"[{it['idx']}:v]fps={FPS},format=rgba,setpts=PTS-STARTPTS+{t0:.3f}/TB[i{k}]")
            top = max(CARD_TOP_MIN, CARD_BOTTOM - it["ch"]) - 0  # card incl. shadow padding
            y = f"{top}+({H}-{top})*pow(max(0\\,1-(t-{t0:.3f})/0.35)\\,3)"
            fc.append(f"[{last}][i{k}]overlay=x=(W-w)/2:y='{y}':eof_action=pass:{on}[o{k}]")
            if it.get("ul"):
                ux, uy, uw, ut = it["ul"]
                X = int((W - it["cw"]) / 2 + it["pad"] + ux); Y = int(top + it["pad"] + uy)
                fc.append(f"[o{k}]drawbox=x={X}:y={Y}:w='{uw:.0f}*min(1,max(0,(t-{ut:.3f})/0.35))':h=8:"
                          f"c={a.accent}@0.95:t=fill:enable='between(t,{ut:.3f},{t1:.3f})'[o{k}u]")
                last = f"o{k}u"; continue
        else:
            fc.append(f"[{it['idx']}:v]fps={FPS},format=rgba,setpts=PTS-STARTPTS+{t0:.3f}/TB[i{k}]")
            fc.append(f"[{last}][i{k}]overlay=0:0:eof_action=pass:{on}[o{k}]")
            if it["mode"] == "tv":
                fc.append(f"[o{k}]drawbox=x={TV_X}:y={TV_Y}:w={TV_W}:h={TV_H}:c=0x999999@0.7:t=fill:"
                          f"enable='between(t,{t0:.3f},{t0 + 0.12:.3f})'[o{k}f]")
                last = f"o{k}f"; continue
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

    ff(*inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
       "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", a.output)
    print(f"ok {a.output}: {len(items)} inserts ({', '.join(sorted({i['mode'] for i in items}))})")


if __name__ == "__main__":
    main()
```

## mix_music.py

```python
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

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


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
```

## qa_check.py

```python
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

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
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
```

## face_track.swift

```swift
// Face center per image with Apple Vision, for zooms that follow the face.
// Usage: swift face_track.swift frame1.png frame2.png ...   -> "<path> <center_x> <center_y> <face_width>" or "NONE"
// Extract frames every 0.5 s first: ffmpeg -i cut.mp4 -vf fps=2 f_%04d.png
import Vision
import AppKit
for p in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: p), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("\(p) ERR"); continue }
    let req = VNDetectFaceRectanglesRequest()
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    let w = Double(cg.width), h = Double(cg.height)
    if let f = (req.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) {
        let b = f.boundingBox
        print("\(p) \(Int(b.midX*w)) \(Int((1-b.midY)*h)) \(Int(b.width*w))")
    } else { print("\(p) NONE") }
}
```

## person_mask.swift

```swift
// Person segmentation masks with Apple Vision.
// Usage: swift person_mask.swift <frames_dir> <masks_dir>   (PNG in, grayscale PNG out, same names)
import Vision
import AppKit
import CoreImage
let a = CommandLine.arguments
let fm = FileManager.default
let files = try! fm.contentsOfDirectory(atPath: a[1]).filter{$0.hasSuffix(".png")}.sorted()
let ctx = CIContext()
let req = VNGeneratePersonSegmentationRequest()
req.qualityLevel = .accurate
req.outputPixelFormat = kCVPixelFormatType_OneComponent8
for f in files {
  autoreleasepool {
    let img = CIImage(contentsOf: URL(fileURLWithPath: a[1]+"/"+f))!
    try! VNImageRequestHandler(ciImage: img).perform([req])
    var m = CIImage(cvPixelBuffer: req.results!.first!.pixelBuffer)
    m = m.transformed(by: CGAffineTransform(scaleX: img.extent.width/m.extent.width, y: img.extent.height/m.extent.height))
    let cg = ctx.createCGImage(m, from: img.extent)!
    try! NSBitmapImageRep(cgImage: cg).representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[2]+"/"+f))
  }
}
```
