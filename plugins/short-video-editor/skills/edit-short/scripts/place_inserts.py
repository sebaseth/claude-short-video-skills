#!/usr/bin/env python3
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

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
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
