#!/usr/bin/env python3
"""VoiceCat wake-word listener for Claude Code (Linux).

Listens to the mic for your wake phrase (default "hey claude"). When it hears it: beeps, records
until you pause, transcribes locally with Whisper, and types the text into Claude Code running
in tmux (then presses Enter). Nothing leaves your machine. It goes deaf while Claude is talking,
so Claude can't wake itself up.

While talking:  end with "pause" / "hold on" to keep it listening for more,
                start with "open" for a long ramble, finish with "close" or "send it",
                say "never mind" or "cancel" to drop it.
Log: ~/.local/state/voicecat/listener.log
"""
import json, math, os, re, struct, subprocess, sys, time, datetime
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

RATE = 16000
CHUNK = 3200            # 0.1 s of 16-bit mono
END_SILENCE = 1.6       # seconds of quiet that ends your sentence
MAX_COMMAND = 30.0      # hard cap on one piece
NO_SPEECH_GIVEUP = 8.0
PAUSE_WAIT = 20.0       # after "pause": how long it waits for you to carry on
OPEN_IDLE = 90.0        # in open mode: silence this long sends what you have


def log(msg):
    os.makedirs(common.STATE, exist_ok=True)
    with open(common.LOG, "a") as f:
        f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
    print(msg, flush=True)


def claude_is_talking():
    try:
        os.killpg(int(open(common.PGID_FILE).read()), 0)
        return True
    except Exception:
        return False


def beep(freq=880, ms=120, vol=9000):
    n = int(22050 * ms / 1000)
    data = b"".join(struct.pack("<h", int(vol * math.sin(2 * math.pi * freq * i / 22050))) for i in range(n))
    p = subprocess.Popen(["aplay", "-q", "-r", "22050", "-f", "S16_LE", "-t", "raw", "-c", "1", "-"],
                         stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p.communicate(data)


def wake_stripper(cfg):
    """Regex that removes the wake phrase from the front of what Whisper heard."""
    words = cfg["wake_phrase"].split()
    auto = r"[\s,.!-]*".join(re.escape(w) for w in words)
    extra = cfg.get("strip_regex") or ""
    pat = f"(?:{auto}|{extra})" if extra else f"(?:{auto})"
    return re.compile(r"^\s*" + pat + r"[\s,.!?-]*", re.I)


def main():
    cfg = common.load()
    from vosk import Model, KaldiRecognizer, SetLogLevel
    from faster_whisper import WhisperModel
    from faster_whisper.vad import get_speech_timestamps, VadOptions
    import numpy as np

    target = cfg["tmux_session"]
    phrase = cfg["wake_phrase"].lower().strip()
    strip_wake = wake_stripper(cfg)
    SetLogLevel(-1)
    log("loading models...")
    vmodel = Model(os.path.join(common.MODELS, common.VOSK_MODEL_NAME))
    wake = KaldiRecognizer(vmodel, RATE, json.dumps([phrase, "[unk]"]))
    whisper = WhisperModel(cfg["whisper_model"], device="cpu", compute_type="int8")
    mic = subprocess.Popen(["arecord", "-q", "-D", cfg["mic_device"], "-f", "S16_LE", "-r", str(RATE),
                            "-c", "1", "-t", "raw"], stdout=subprocess.PIPE)
    vopts = VadOptions(threshold=0.5, min_silence_duration_ms=300)
    f32 = lambda fr: np.frombuffer(b"".join(fr), dtype=np.int16).astype(np.float32) / 32768.0

    def record_piece(give_up):
        frames, n, t0 = [], 0, time.time()
        while True:
            frames.append(mic.stdout.read(CHUNK)); n += 1
            if n % 4 == 0:  # check every 0.4 s
                a = f32(frames)
                segs = get_speech_timestamps(a, vopts)
                if segs and (len(a) - segs[-1]["end"]) / RATE >= END_SILENCE:
                    return frames, True
                if not segs and time.time() - t0 > give_up:
                    return frames, False
            if time.time() - t0 > MAX_COMMAND:
                return frames, True

    def transcribe(frames):
        segs, _ = whisper.transcribe(f32(frames), language="en", beam_size=1, vad_filter=True)
        return strip_wake.sub("", " ".join(x.text.strip() for x in segs).strip())

    def type_into_claude(text):
        subprocess.run(["tmux", "send-keys", "-t", target, "-l", text], check=True)
        time.sleep(0.15)
        subprocess.run(["tmux", "send-keys", "-t", target, "Enter"], check=True)

    log(f'ready: say "{cfg["wake_phrase"]}"')
    while True:
        buf = mic.stdout.read(CHUNK)
        if not buf:
            log("mic stream ended"); sys.exit(1)
        if claude_is_talking():
            wake.Reset(); continue
        if wake.AcceptWaveform(buf):
            hit = phrase in json.loads(wake.Result()).get("text", "")
        else:
            hit = phrase in json.loads(wake.PartialResult()).get("partial", "")
        if not hit:
            continue
        wake.Reset()
        log("wake phrase heard")
        beep()

        pieces, mode, give_up, t_all = [], "normal", NO_SPEECH_GIVEUP, time.time()
        while time.time() - t_all < 300:
            frames, said = record_piece(give_up)
            if not said:
                break  # nothing more came: send what we have
            text = transcribe(frames)
            log(f"  heard ({mode}): {text!r}")
            if not pieces and mode == "normal":
                m = re.match(r"^\s*open\b[\s,.!]*", text, re.I)
                if m:
                    mode, text = "open", text[m.end():]
                    beep(660, 90); beep(880, 90)
            if mode == "open":
                m = re.search(r"[\s,.!?]*\b(close|send it)[\s.!?]*$", text, re.I)
                if m:
                    pieces.append(text[:m.start()]); break
                if text: pieces.append(text)
                give_up = OPEN_IDLE; continue
            m = re.search(r"[\s,.!?]*\b(pause|hold on|hang on)[\s.!?]*$", text, re.I)
            if m:
                pieces.append(text[:m.start()]); beep(700, 40, 2500)  # soft tick: still listening
                give_up = PAUSE_WAIT; continue
            pieces.append(text); break
        text = " ".join(p.strip() for p in pieces if p.strip()).strip()
        if not text or text.lower().strip(" .!") in ("never mind", "nevermind", "cancel"):
            log(f"dropped: {text!r}"); beep(440, 120); continue
        log(f"sending: {text}")
        beep(660, 70); beep(440, 110)  # falling two-tone: sent
        try:
            type_into_claude(text)
        except Exception as e:
            log(f"couldn't type into tmux session '{target}' (is Claude Code running there?): {e}")
            beep(330, 300)


if __name__ == "__main__":
    main()
