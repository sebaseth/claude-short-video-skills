---
name: edit-short
description: Turns a raw talking-head recording into an edit-ready vertical short (Reels, TikTok, Shorts, X). Picks the good takes from spoken markers, cuts on real silences, starts every cut exactly on the voice, delivers voice, music, subtitles and inserts as separate files, applies a visual style (Modern Editorial, Vintage News Channel, or your own), and QA-checks the export before you publish. Use when someone says "I recorded the short", "edit my video", "make the first cut", hands over a raw .mov/.mp4 of themselves talking to camera, asks for subtitles or inserts for a short, or says "check it before I upload".
---

# Edit short

**Goal:** the creator records, reviews and publishes. Everything in between is yours. A first cut should take minutes, not hours.

Before starting, ask one question: **which style?** Then read only that file from `styles/`.

| Style | What it looks like | Use it for | File |
|---|---|---|---|
| **Modern Editorial** | The speaker in their own room, soft light, a quiet brand on top, serif headlines that come and go, documents and images cut in like a magazine | Takes, explainers, commentary on today's news | `styles/modern-editorial.md` |
| **Vintage News Channel** | A broadcast seen on an old tube TV: washed VHS color, bulging glass, crisp news graphics on top | Stories about the present that rhyme with the past | `styles/vintage-news-channel.md` |
| **Your own** | Built with the user from videos they love, tested on their own footage | Anything the first two don't fit | `styles/<name>.md`, see below |

If the user has no style yet, or neither fits, offer to build their own (next section).

## Create your own style

Use this when the user picks "my own style", says "make it look like this video", or corrects the same visual thing more than once.

1. **References.** Ask for 1 to 3 videos they love (links or files) and, in their own words, what they like in each one. One question at a time.
2. **Read them closely.** Grab a frame every 2 seconds and listen to the sound. Write down, with numbers where you can: framing and zooms, color and light, typefaces and where text sits, how images and documents come in, sound effects and music, pace of the cuts.
3. **Take the decisions, not the look-alike.** Separate the choices behind the style (subtitles under the chin, hard cuts to full-screen images, two typefaces) from what belongs to that creator (their brand, logo, recognizable graphics). Never copy someone's brand.
4. **Test before writing.** Render 10 seconds of the user's own footage in 2 or 3 variations, starting from the closest script (`editorial_pass.py` or `vintage_news_pass.py`, changing their flags). Show the frames side by side and let the user pick.
5. **Write the style.** Copy `styles/TEMPLATE.md` to `styles/<name>.md`, fill it with the chosen numbers, and add a row to the table above. Name it by what it looks like ("Vintage News Channel"), not by the reference. If it needs effects the scripts don't have, copy the closest script to `.short-video-editor/tools/<name>_pass.py` and change it there.
6. **Let it grow.** Each time the user corrects the same thing twice, add one line to "Rules learned" in that style file, with why.

## Setup

- **The tools.** The editing tools ship as plain code inside `reference/tools.md`, so you can read every line before anything runs. Before the first edit, and whenever `reference/tools.md` has a newer `Tools version` than `.short-video-editor/tools/VERSION`, write each code block to `.short-video-editor/tools/<file name>` exactly as it appears, then write the version number to `.short-video-editor/tools/VERSION`. Tell the user which folder you created. Run them with `python3` (or `swift` for the `.swift` helpers).

- `ffmpeg` 6+ (with libass), Python 3.10+.
- Transcription with word timestamps: `mlx-whisper` on Apple Silicon (`mlx-community/whisper-large-v3-turbo`) or `openai-whisper` / `faster-whisper` elsewhere.
- Optional: `yt-dlp` for clips of people being quoted. macOS only: the Swift helpers in the tools folder (face tracking, person masks) use Apple's Vision framework.
- One folder per video: `<video>/` with `package/` (deliverables), `inserts/` and the raw file.

## What Claude does alone, and what needs an outside tool

| Task | Who does it | Cost |
|---|---|---|
| Transcribing, finding takes, cutting, voice-tight joins | Claude alone, with Whisper and ffmpeg running on the computer | Free |
| Subtitles in the spoken language, and translated subtitles | Claude alone | Free |
| Applying the style, graphics, headlines, cards | Claude alone (ffmpeg; Apple Vision on macOS for face tracking and background separation) | Free |
| Music level, fades, final loudness | Claude alone (`.short-video-editor/tools/mix_music.py`) | Free |
| Quote cards and archive images | Claude alone, searching the web for verified sources and free-license images | Free |
| Clips of people speaking | Claude alone with `yt-dlp` (asks before downloading) | Free |
| **Generating original background music** | **Needs a music-generation service** connected to Claude as a tool (for example ElevenLabs Music or Suno) | Paid per track |
| Using music the creator already has, or a free library track (YouTube Audio Library, Pixabay Music) | The creator downloads it; Claude fits and levels it | Free |
| **Publishing to Instagram, TikTok, YouTube, X or LinkedIn** | **Needs a posting tool** connected to Claude (a service that posts for you). Without one, Claude prepares the file, the caption and the time, and the creator uploads it | Free to paid, depends on the tool |

If a step needs a tool that isn't connected, say so before starting and offer the free route.

## Recording markers

Agree on these with the creator before they record. They make the first cut almost automatic:

| Says on camera | Meaning |
|---|---|
| "keep this" | This take goes in, no matter what |
| "cut" | Discard the take just said |
| "this stays" | An improvisation that stays in |
| (no marker) | The last complete take of that sentence wins |

Use the words the creator actually says. Ask them once and write the list in their style file.

## Before recording (send this to the creator once)

- Turn off automatic framing on the camera (Center Stage on Mac and iPad); it makes the image drift.
- Lock focus and exposure, otherwise the image "breathes" at the edges.
- Sit close to the camera, mic on a stand, light from the front, 4K if possible.
- After saying "cut", leave 2 seconds of silence before repeating, so the cut is clean.
- Keep the same energy and volume to the last sentence. Endings tend to drop and become hard to hear.

## Steps

1. **Transcribe** the raw file with word timestamps. Find the markers. Whisper invents repetitions inside silences: re-transcribe any doubtful stretch on its own before trusting it.
2. **Cut** by complete sentence blocks.
   - Remove pauses only where the audio is really silent: energy below -36 dB for at least 0.55 s, leaving 0.18 s of air on each side. Never cut using Whisper's word times: they can be 0.7 s early and chop words.
   - Every idea needs its context. If a sentence says "older", what came before must say older than what. Don't cut the setup of a line you keep.
   - **The opening.** The first sentence should tell something that happened (who did what, and the twist: "Someone edited its memory. It changed it back."), not state an opinion. If the recording opens with a claim and a better opening exists later in the creator's own words, propose moving it up. Never write a new one for them.
   - Start the video, and every join, 0.1 s before the voice really starts. `.short-video-editor/tools/voice_onset.py` measures it (RMS every 50 ms, first value above -40 dB). Otherwise viewers see the mouth move with no sound.
   - When a sentence starts twice ("and build… and build"), keep the second start. Check false starts by ear even when Whisper hides them.
   - Re-transcribe the cut to confirm there are no repeated or chopped words.
   - Normalize the voice in the cut (`loudnorm=I=-16`) before any mixing; most home mics record low.
3. **Deliver to `package/`, everything separate**, so the creator can still change things in their editor:
   - `cut-no-inserts-no-music.mp4`
   - `music-<name>.mp3`, trimmed to length, with fades. Never mixed into the voice.
   - `subtitles.srt`: at most 2 lines of about 18 characters (34 per block). Never edge to edge: Instagram crops the sides. Names and acronyms corrected. `.short-video-editor/tools/make_subs.py` turns it into a styled `.ass` file.
   - **Any language.** Subtitles go in the language spoken (Whisper detects it; pass the language when it guesses wrong, and check names by ear). If the creator wants another language too, translate the `.srt` keeping the same timings and line limits, and deliver one file per language (`subtitles-en.srt`, `subtitles-es.srt`). Translate faithfully, without adding ideas. Pick a font that has every character of that language (accents, ñ, non-Latin scripts) and check one frame per language.
   - `map.md`: minute in the raw file, minute in the cut, the sentence, and the suggested insert. Flag doubtful joins with ⚠️.
4. **Inserts in `inserts/`.** Never a small picture floating over the speaker's face: it looks raw. Each insert has a mode, and `.short-video-editor/tools/place_inserts.py` places it at the right second from `inserts.json`:
   - `full` (both styles): hard cut to the image or clip filling the frame. Photos, paintings, archive footage. A clip with sound lowers the speaker's voice while it plays.
   - `card` (Modern Editorial): a document or screenshot slides up from the bottom with rounded corners and a shadow, the face still visible above.
   - `tv` (Vintage News Channel): a news panel in the lower half with a header, showing a quote typed in monospace with its source, or an image. Grey flash when it comes on.
   - `lower-third` (Vintage News Channel): name bar with a detail line and color stripes, for whoever is on screen in archive footage.
   - `words` (all styles): one of the creator's key phrases in big letters, at the second they say it. The look follows the style (`--look editorial`: white serif with the keyword in green italic; `--look news`: black monospace on a yellow box, second line on magenta).
   - `name` (Modern Editorial): full-screen name card for someone not on camera, first word in white serif and second in green italic, sliding in from the sides.
   - Cards can underline their key line in green at the moment it's said (`underline`, `underline_at`).

   Order with the style pass: Modern Editorial places everything **after** `editorial_pass.py`, and the subtitles go in this last step (`--subs`), so they stay on top of full-screen images and hide under cards. Full-screen images take a `source` line at the bottom. Vintage News Channel places `full` inserts **before** `vintage_news_pass.py` (archive footage gets the VHS look too) and `tv` / `lower-third` **after** it (graphics stay crisp on top). What goes in each insert:

   - **Quotes:** only text verified in the original source. If translated, mark it "(tr.)".
   - **People speaking:** a clip from the official channel (`yt-dlp --download-sections`), trimmed to the sentence, with a lower third. No faces of third parties who aren't the person quoted. Say what you'll download and from where before downloading.
   - **Archive images:** public domain or CC BY (Wikimedia Commons, Wellcome Collection), with the license noted.
   - **Key phrases (every style):** pick 1 to 3 per video (the News style can carry up to 4 big phrases, they are part of its look), always the creator's own words, never a paraphrase: the line that carries the idea, a striking word, or the twist. Show each one exactly while it's said (1–5 s, as `words`), and underline the matching line on a card when there is one. List them in `map.md` with their second so the creator can veto them before the full render; they also show up in the 10-second preview.
5. **Background music.**
   - **Choose:** ask whether the creator has a track or wants one made. Keep the same mood across a series if they have one.
   - **Generate (needs a music service, see the table above):** write a short brief: instrumental, no vocals, genre and mood, tempo (around 90–110 BPM for talk), length = video length + 5 s, no sudden drops or builds that compete with the voice. Make 2 options and let the creator pick by listening to the 10-second preview.
   - **Level by measuring, never by ear alone:** `.short-video-editor/tools/mix_music.py` measures voice and music and sets the music 14 LU under the voice (use 16–18 for fast, dense talk), loops or trims it, fades it in and out, and normalizes the mix to -14 LUFS. Deliver the leveled music as its own file too.
   - Even level the whole video, no ducking, unless the style says otherwise.
6. **Take one thing out.** Before the preview, go through the plan and remove one effect per crowded moment: one effect at a time, and clean talking stretches in between. Viewers stay for the person, not the effects.
7. **Preview 10 seconds first, always.** Before rendering the whole video, render about 10 seconds with the style applied: a stretch that has the speaker, at least one insert and a subtitle. Show a few frames (or the clip) and wait for the creator's OK. Only then render everything. A full render takes minutes and a wrong look is found in seconds; this applies to every video, not only new styles. **After sending the preview, stop and end your turn.** Start the full render only when the creator answers with a new, explicit OK ("go", "render it"). An earlier OK, or an approval of a previous preview of the same video that has changed since, does not count. A full render costs minutes and a real share of the creator's plan usage; never spend it on a look they haven't approved.
8. **Check the plan, then render the whole video** with the style's script and settings (see the style file). Before rendering, check the edit plan without the video: every spoken word has a subtitle on screen or a key phrase that says it (never both, never two subtitles on top of each other), with extra care on stretches where an insert or card covers burned-in captions; key phrases are centered and don't cover the speaker's eyes or mouth. If anything serious fails, fix the plan first: a render spent on a broken plan is wasted.
9. **QA the export before publishing** (`.short-video-editor/tools/qa_check.py` does the measuring and writes `qa/qa.md` with a contact sheet):
   - Transcribe the final file end to end, and check the music never covers a word.
   - Grab a frame every 4 seconds and look at them.
   - Final loudness -14 LUFS (`.short-video-editor/tools/mix_music.py` normalizes in two passes, copying the video without re-encoding).
   - Measure the leading silence of the final file (under 0.15 s) and look at the first frames.
   - Look for stray frames at every cut: a single frame of something else between two matching ones reads as a glitch.
   - **Independent visual review.** Spawn a fresh agent with none of the editing context. Give it the contact sheets (one frame per second, timestamp printed), the transcript, the edit plan and `reference/reviewer-checklist.md`, but not your own conclusions. Its job is to find problems, not to confirm the edit. Fix what it marks as serious and run QA again.
   - No video reaches the creator while any check has a serious problem open. When you send it, say in one line what each check found, and what you didn't check.
10. **Clips for X (optional):** each clip must start and end an idea, not just a sentence. Rough length: 30 s clips for a 2–3 minute video, 1 minute clips for 4+ minutes. Check each clip by hand.
11. **Publish (only with the creator's OK).** Prepare the caption for each platform, the cover frame and a suggested time based on when their followers are active. If a posting tool is connected, schedule it and check each post went live; if one fails, say so and let the creator upload it by hand. Without a tool, hand over file, caption and time.

## Rules

- Good improvisations stay, especially at the end. If two say the same thing, keep the stronger one.
- Never add ideas to the script. Quotes are always verified.
- Max length: 3:00 for Instagram. Longer is fine on platforms that allow it.
- Nothing gets published without the creator's OK, and nothing is rendered in full without an approved 10-second preview.
- When the creator corrects something twice, write it into their style file so it doesn't happen a third time.
