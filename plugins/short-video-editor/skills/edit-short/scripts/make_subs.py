#!/usr/bin/env python3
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
