# VoiceCat

**Claude Code talks back.** VoiceCat reads Claude's replies out loud with a natural local voice, and can optionally listen for a wake word so you can talk to Claude hands-free.

Everything runs on your machine. Speech is generated locally with [Piper](https://github.com/OHF-Voice/piper1-gpl) and transcribed locally with Whisper, so no audio or text is sent anywhere.

## What it does

- **Read-aloud:** when Claude finishes a turn, VoiceCat speaks the reply. Code blocks, tables and links are skipped ("the code is on screen"). Long replies are cut at a sentence ("the rest is on screen"). A new reply stops the old one mid-sentence.
- **Wake word (optional, Linux):** say "hey claude", talk, and pause. VoiceCat beeps, transcribes what you said, and types it into Claude Code for you. It goes deaf while Claude is talking, so Claude can't wake itself up.

## Install

In Claude Code:

```
/plugin install voicecat --marketplace wilkone1/voicecat
/voicecat:setup
```

`/voicecat:setup` downloads Piper and a voice (about 270 MB) into `~/.local/share/voicecat`. No sudo is needed. To add the wake-word listener:

```
/voicecat:setup listener
```

Then start Claude through the launcher, which runs Claude Code inside tmux so the listener can type into it:

```
voicecat          # new session (args pass through to claude, e.g. voicecat -c)
voicecat stop     # stop the listener
voicecat log      # watch what it hears
```

## Commands

| Command | |
|---|---|
| `/voicecat:on` | read replies aloud |
| `/voicecat:off` | stay quiet |
| `/voicecat:setup [listener] [voice]` | install or update; re-run after a plugin update |

## Talking to the listener

- **Normal:** "hey claude, what's in this folder?" and stop talking. It sends when you go quiet.
- **Keep going:** end a sentence with "pause" or "hold on", and it waits for more.
- **Long ramble:** start with "open", and finish with "close" or "send it".
- **Oops:** say "never mind" or "cancel".

Sounds: one beep means it's listening. A falling two-tone means it sent. A low tone means it was dropped.

## Settings

`~/.config/voicecat/config.json`. Every key is optional:

```json
{
  "voice": "en_GB-alan-medium",
  "speed": 1.25,
  "pitch": 1.06,
  "max_chars": 900,
  "strip_patterns": [],
  "wake_phrase": "hey claude",
  "strip_regex": "",
  "tmux_session": "voicecat",
  "whisper_model": "base.en",
  "mic_device": "default"
}
```

- **voice:** any [Piper voice](https://rhasspy.github.io/piper-samples/). Run `/voicecat:setup <voice>` to download it.
- **wake_phrase:** the words must be in the Vosk English vocabulary. Made-up words can be spelled by sound, e.g. `"yo see see"` for "Yo CC". If Whisper writes your phrase differently, add a `strip_regex` so it gets trimmed off.

## Requirements

- Claude Code, and Python 3.9+ with `venv`
- Linux: `aplay` (alsa-utils). For the listener, also `arecord` and `tmux`.
- macOS: read-aloud works through `afplay`. The listener is Linux-only for now.

## Uninstall

`/plugin uninstall voicecat`, then `rm -rf ~/.local/share/voicecat ~/.config/voicecat ~/.local/state/voicecat ~/.local/bin/voicecat`.

## License

MIT. Built by [740ft](https://github.com/wilkone1).
