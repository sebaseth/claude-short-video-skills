# Claude Short Video Skills

Skills for [Claude Code](https://claude.com/claude-code) that turn a raw talking-head recording into a finished vertical short. They come from real work: run every week, corrected and run again.

## Install

In Claude Code:

```
/plugin marketplace add sebaseth/claude-short-video-skills
/plugin install short-video-editor@aldasoro
```

## Skills

### short-video-editor

You record yourself talking to camera. Claude does the rest up to publishing:

- picks the good takes from words you say while recording ("keep this", "cut"),
- cuts on real silences and starts every cut exactly when your voice starts,
- writes subtitles in whatever language you speak, and translated versions if you want them,
- adds background music at a measured, comfortable level (and can generate original music if you connect a music-generation service),
- delivers voice, music, subtitles and inserts as separate files, so you can still adjust in your editor,
- places quote cards, images and clips at the right second, lowering your voice when a clip speaks,
- picks 1–3 of your key phrases and shows them big on screen as you say them, in the look of each style,
- shows you a 10-second preview with the style applied, and renders the whole video only after you OK it,
- checks the final export (transcript, a contact sheet of frames, loudness, first-frame silence) before you upload,
- prepares captions and timing for each platform, and posts only with your OK if you connect a posting tool.

It ships with two styles, plus a guided way to build your own:

| Style | Look |
|---|---|
| **Modern Editorial** | You in your own room, soft light, a quiet brand on top, serif headlines that come and go, documents and images cut in like a magazine |
| **Vintage News Channel** | A broadcast on an old tube TV: VHS color, bulging glass, crisp news graphics on top |
| **Your own** | Show Claude 1–3 videos you love; it tests variations on your footage, you pick, and it writes the style down so every next video matches |

Needs `ffmpeg` and Python 3. Everything runs free on your computer except generating original music, which needs a paid music service; the skill says which step needs what. Transcription with Whisper. Face tracking and background separation use Apple Vision (macOS); the rest runs anywhere.

## Author

Made by Sebastián Aldasoro. Follow along on X: [@Saldasoro](https://x.com/Saldasoro). Essays at [lab.aldasoro.xyz](https://lab.aldasoro.xyz).

## License

MIT
