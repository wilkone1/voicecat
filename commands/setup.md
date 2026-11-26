---
description: Install VoiceCat's local voice (and optionally the wake-word listener)
argument-hint: "[listener] [voice-name]"
allowed-tools: Bash(python3:*)
---
Set up VoiceCat for the user. Everything installs under ~/.local/share/voicecat with no sudo.

Arguments given: "$ARGUMENTS"

Run this with the Bash tool (it can take a few minutes on first run; use a 10-minute timeout):

`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup.py"` plus:
- `--listener` if the arguments include "listener" (wake-word voice input; Linux only)
- `--voice <name>` if the arguments include a Piper voice name like `en_GB-alan-medium`

If it reports missing system tools, tell the user the exact install command it printed. When it finishes, tell the user in a few sentences: read-aloud is on (/voicecat:off to mute), their settings live in ~/.config/voicecat/config.json, and if the listener was installed, to start Claude with `voicecat` in a terminal and say the wake phrase the script printed.
