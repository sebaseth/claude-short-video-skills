# Style: Modern Editorial

Clean and modern. The speaker in their own space, a quiet brand on top, and the
footage doing the work. For talks, takes and explainers.

**Script:** `~/.short-video-editor/tools/editorial_pass.py` (add `--light` on macOS). Subtitles: `~/.short-video-editor/tools/make_subs.py`.

## Frame
- **Full shot** with chest visible, plus hard 150% zoom cuts on alternating sentences. No small window, no giant face the whole time.
- Zooms follow the face: detect it every 0.5 s (`~/.short-video-editor/tools/face_track.swift`), smooth it, and move the crop. A fixed crop per block drifts off-center when the speaker moves. Check the face at the start, middle and end of each zoomed block.

## Light
- The speaker separated from the background (`--light`): background sharp and slightly darker (brightness -0.09, saturation 0.75), a faint green cast in the highlights, soft vignette, fine grain.
- **The room stays visible.** No blurred or black background: the space is part of who they are.

## Type and graphics
- **Brand bar on top**, fixed: a spaced, sober sans (e.g. "S E C O N D   B R A I N", bold 50, accent green `#2BD67B`, centered, soft shadow).
- **Two typefaces only:** the sober sans for the brand, a classic serif for headlines and big words.
- **Headline** (serif 84, white): 4 s at the start and 4 s at each topic change, then it leaves.
- **Subtitles:** small and normal, just under the chin (y = 72%), at most 2 lines. They stay on top of images too.
- **Big words** to stress one of the speaker's lines: white serif with the keyword in green italic, above the subtitles (`words` insert, `--look editorial`; pass `--serif` to use your own serif, e.g. IM Fell).

## Inserts
Placed with `~/.short-video-editor/tools/place_inserts.py` after the style pass, with the subtitles passed there (`--subs`), not to `editorial_pass.py`: `card` for things to read, `full` (with `source`) for things to look at.
- **Things to read** (posts, documents, papers): a card slides up from the bottom with rounded corners and a shadow, face stays visible above, a green underline appears under the key phrase as it's said. High-res captures only.
- **Things to look at** (photos, paintings, engravings): hard cut to full screen, no zoom. When several things are named in a row, a burst of 3–4 full-screen images. Source line at the bottom ("SOURCE: …").
- **Full-screen cards** for someone not on camera: name card, or a verbatim quote with a synced underline, attribution and "VERBATIM". Never put someone else's name over the speaker's face.

## Sound
- Soft hit + click on each cut to an image, whoosh on cards, a hit when a quote lands.
- Music even and under the voice: 14 LU below it with `~/.short-video-editor/tools/mix_music.py`, no ducking.
- Final at -14 LUFS with a limiter.

## Recording
- 4K if possible, mic on a stand, light from the front.
