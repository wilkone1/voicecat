#!/usr/bin/env python3
"""VoiceCat Stop hook: read Claude's final reply aloud, locally, with Piper.

Only talks while ~/.local/state/voicecat/on exists (/voicecat:on and /voicecat:off flip it).
Code blocks, tables and links are skipped ("it's on screen"). Never breaks Claude Code:
every error is swallowed. Can also be run by hand:  speak.py --say "hello"
"""
import json, os, platform, re, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common


def last_reply(transcript_path):
    """Walk the transcript backwards to the last text the assistant wrote this turn."""
    texts = []
    with open(transcript_path) as f:
        lines = f.readlines()
    for line in reversed(lines):
        try:
            e = json.loads(line)
        except Exception:
            continue
        if e.get("type") == "user":
            content = e.get("message", {}).get("content")
            if isinstance(content, str) or (isinstance(content, list) and any(
                    isinstance(b, dict) and b.get("type") == "text" for b in content)):
                break  # a real prompt (not a tool result) = start of this turn
        if e.get("type") == "assistant":
            for b in reversed(e.get("message", {}).get("content", []) or []):
                if isinstance(b, dict) and b.get("type") == "text" and b.get("text", "").strip():
                    texts.append(b["text"])
            if texts:
                break
    return "\n".join(reversed(texts))


def speakable(t, cfg):
    for p in cfg.get("strip_patterns") or []:
        t = re.sub(p, "", t)
    t = re.sub(r"```.*?```", " The code is on screen. ", t, flags=re.S)
    t = "\n".join(l for l in t.splitlines() if not l.strip().startswith("|"))  # tables
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)                              # [text](url) -> text
    t = re.sub(r"https?://\S+", " the link is on screen ", t)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"^#+\s*", "", t, flags=re.M)
    t = re.sub(r"^\s*(\d+\.|[-*•])\s+", "", t, flags=re.M)
    t = re.sub(r"[*_>#~]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    limit = int(cfg.get("max_chars", 900))
    if len(t) > limit:
        cut = t[:limit]
        cut = cut[: cut.rfind(". ") + 1] or cut
        t = cut + " The rest is on screen."
    return t


def hush():
    """Stop whatever VoiceCat is still saying."""
    try:
        os.killpg(int(open(common.PGID_FILE).read()), 15)
    except Exception:
        pass


def say(text, cfg):
    hush()
    os.makedirs(common.STATE, exist_ok=True)
    voice = common.voice_path(cfg)
    mac = platform.system() == "Darwin"
    if not (os.path.exists(common.VENV_PY) and os.path.exists(voice)):
        # Not set up yet: fall back to the system voice.
        if mac:
            subprocess.Popen(["say", text])
        else:
            subprocess.run(["spd-say", "-C"], stderr=subprocess.DEVNULL)
            subprocess.Popen(["spd-say", text], stderr=subprocess.DEVNULL)
        return
    with open(voice + ".json") as f:
        rate = json.load(f)["audio"]["sample_rate"]
    speed = float(cfg.get("speed", 1.0)) or 1.0
    pitch = float(cfg.get("pitch", 1.0)) or 1.0
    piper = [common.VENV_PY, "-m", "piper", "-m", voice,
             "--length-scale", f"{1 / speed:.3f}", "--sentence-silence", "0.15"]
    play_rate = int(rate * pitch)  # playing faster than recorded = higher voice
    if mac:
        # afplay can't take a raw stream: render a WAV, then play it at the shifted rate.
        wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
        subprocess.run(piper + ["-f", wav], input=text.encode(),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(wav, "r+b") as f:  # rewrite the sample-rate fields in the WAV header
            f.seek(24); f.write(play_rate.to_bytes(4, "little"))
            f.seek(28); f.write((play_rate * 2).to_bytes(4, "little"))
        proc = subprocess.Popen(f'afplay "{wav}"; rm -f "{wav}"', shell=True, start_new_session=True)
        open(common.PGID_FILE, "w").write(str(proc.pid))
        return
    cmd = " ".join(f'"{a}"' for a in piper) + " --output-raw 2>/dev/null | " \
          f"aplay -q -r {play_rate} -f S16_LE -t raw -c 1 -"
    proc = subprocess.Popen(cmd, shell=True, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)
    open(common.PGID_FILE, "w").write(str(proc.pid))
    proc.stdin.write(text.encode())
    proc.stdin.close()


def main():
    cfg = common.load()
    if len(sys.argv) > 2 and sys.argv[1] == "--say":
        say(" ".join(sys.argv[2:]), cfg)
        return
    if not os.path.exists(common.TOGGLE):
        return
    data = json.load(sys.stdin)
    # Detach so Claude Code isn't kept waiting while we talk.
    if os.fork():
        return
    direct = data.get("last_assistant_message")
    if isinstance(direct, str) and direct.strip():
        say(speakable(direct, cfg), cfg)
        return
    path = data.get("transcript_path")
    if not path or not os.path.exists(path):
        return
    for _ in range(25):  # the final reply can land in the transcript a moment late
        text = speakable(last_reply(path), cfg)
        if text:
            say(text, cfg)
            return
        time.sleep(0.2)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # never break Claude Code over speech
