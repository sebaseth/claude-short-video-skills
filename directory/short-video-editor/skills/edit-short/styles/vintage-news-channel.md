# Style: Vintage News Channel

The video looks like a broadcast seen on an old tube TV: washed VHS color, a bulging
glass screen, and crisp news graphics on top. For stories about the present that rhyme
with the past.

**Script:** `~/.short-video-editor/tools/vintage_news_pass.py`. Subtitles: `~/.short-video-editor/tools/make_subs.py`.

## The look, in order
1. **VHS color:** drop to 432x768 and scale back up, split red/blue by 6 px, saturation 1.3, contrast 1.1. Pull red slightly out of shadows and mids (-0.03) so orange sunlight doesn't burn.
2. **Tube glass:** slight barrel bulge (lens k1 0.05 / k2 0.01) and crop 3% back in so framing doesn't change; a soft glow (blur 16, screen blend at 14%); grain; vignette; dark rounded corners.
3. **Graphics on top, straight and sharp:** logo, lower thirds, a small "TV" frame for headlines, subtitles. They are the broadcast; only the camera image goes through the tube.

## Rules learned the hard way
- **No scanlines, no rolling tracking bar** by default. Thin lines flicker on phones and laptops (moire + compression) and a rolling bar reads as a glitch. If you want lines, use one set only (`--scanlines`); two sets create moire.
- Same treatment in every language version of a video.
- Optional ending: the TV switches off (`--tv-off`): the picture closes to a line, the line to a dot, the dot fades, with a short electric whine.

## Inserts
Placed with `~/.short-video-editor/tools/place_inserts.py`: `full` archive footage before the style pass, `tv` panels (quotes with their source), `lower-third` name bars and `words` key phrases (`--look news`: black monospace on yellow, second line on magenta) after it.

## Palette and type (keep them fixed)
- Big phrases: IBM Plex Mono Medium (or any monospace) 96, black; first line on yellow `#FFE600`, second on magenta `#FF2BD6`; 128 px tall boxes, centered, from y = 1040, above the subtitles. On screen 1–5 s, while the phrase is said.
- Name bars: magenta `#FF3DA5` with white monospace, detail line on white, six color stripes below.
- All graphics straight and sharp on top of the tube treatment.

## Graphics ideas that fit
- Monospace date stamp top right ("DEC 14 1984"), flipping to today's date with a white flash at the turn.
- "PLAY ▶" top right like a VCR.
- Headlines shown inside a small grey TV, one after another, with a grey flash between them.
- Archive footage gets the same VHS pass so it matches the camera.
