# Claude Short Video Skills

**Record yourself talking to camera. Claude turns the raw take into a finished vertical short, ready for Instagram Reels, TikTok, YouTube Shorts or X.**

This is a [Claude Code](https://claude.com/claude-code) plugin that works as a video editor you talk to. You hand it the raw recording; it picks the good takes, cuts the silences, adds subtitles, music, images and graphics, highlights your key phrases in big letters on screen as you say them, applies a visual template, and checks the export before you publish. You only record, review and approve.

It comes with **two ready-made templates**, Modern Editorial and Vintage News Channel, and **you can create your own**: show Claude a few videos you like and it builds a template from them for your footage.

I built it for my own shorts and use it every week. Its rules come from real videos and the corrections I made to them.

## How it works

1. **You record.** While recording, you mark takes out loud ("keep this", "cut"). The skill gives you a short checklist for camera, light and mic before you start.
2. **Claude makes the first cut.** It keeps the good takes, cuts only on real silences, and starts every cut exactly when your voice starts, so no word gets chopped.
3. **Claude builds the edit.** Subtitles in any language, background music measured to sit under your voice, quote cards, images and clips placed at the right second, and your key phrases shown big on screen as you say them.
4. **You approve a 10-second preview.** Claude renders a short sample with the style applied. Nothing is rendered in full until you say OK.
5. **Claude checks the export.** Loudness, silences, repeated lines and a sheet of frames, before you upload.
6. **You publish.** Claude prepares the captions and the timing for each platform. It posts only with your OK, and only if you connect a posting tool.

## Templates

The look of each video comes from a template, called a style. The plugin ships with two, and a guided way to make your own:

- **Modern Editorial.** You in your own room with soft light, a quiet brand on top, serif headlines that come and go, and documents and images cut in like a magazine. For takes, explainers and commentary on the news.

  ![Modern Editorial: name card, serif headline, a document sliding up, a full-screen quote](docs/modern-editorial.jpg)

- **Vintage News Channel.** A broadcast seen on an old tube TV: washed VHS color, bulging glass, crisp news graphics and name bars on top. For stories about the present that rhyme with the past.

  ![Vintage News Channel: breaking-news bar, a quote on the TV panel, a key phrase, an opinion bar](docs/vintage-news-channel.jpg)

- **Your own.** Show Claude one to three videos you love. It studies the decisions behind them (type, color, pacing, how images come in) without copying anyone's brand, tests two or three variations on your own footage, lets you pick, and writes the result down as a new template, so every next video matches.

Templates improve as you use them: when you correct something, Claude adds it to the template as a rule.

## Open and local

The editing tools ship as readable code inside the plugin, so you can read every line before anything runs. Everything runs on your computer and is free, except generating original music, which needs a paid music service you connect yourself. The skill tells you which step needs what.

## Install

In Claude Code:

```
/plugin marketplace add sebaseth/claude-short-video-skills
/plugin install short-video-editor@aldasoro
```

## Everything it does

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

## Requirements

`ffmpeg` and Python 3. Transcription with Whisper. Face tracking and background separation use Apple Vision (macOS); the rest runs anywhere.

## Author

Made by Sebastián Aldasoro. Follow along on X: [@Saldasoro](https://x.com/Saldasoro). Essays at [lab.aldasoro.xyz](https://lab.aldasoro.xyz).

## License

MIT
