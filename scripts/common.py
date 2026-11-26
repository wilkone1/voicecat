"""Shared paths and settings for VoiceCat."""
import json, os, platform

HOME = os.path.expanduser("~")
DATA = os.environ.get("VOICECAT_HOME", os.path.join(HOME, ".local", "share", "voicecat"))
CONFIG_DIR = os.path.join(HOME, ".config", "voicecat")
CONFIG = os.path.join(CONFIG_DIR, "config.json")
STATE = os.path.join(HOME, ".local", "state", "voicecat")
TOGGLE = os.path.join(STATE, "on")          # exists = read replies aloud
PGID_FILE = os.path.join(STATE, "speaking")  # process group of the voice that's talking right now
LOG = os.path.join(STATE, "listener.log")
VENV = os.path.join(DATA, "venv")
VENV_PY = os.path.join(VENV, "Scripts" if platform.system() == "Windows" else "bin", "python")
VOICES = os.path.join(DATA, "voices")
MODELS = os.path.join(DATA, "models")
VOSK_MODEL_NAME = "vosk-model-small-en-us-0.15"

DEFAULTS = {
    # --- read-aloud ---
    "voice": "en_US-lessac-medium",   # any Piper voice: https://rhasspy.github.io/piper-samples/
    "speed": 1.0,                     # >1 = faster (Piper length_scale = 1/speed)
    "pitch": 1.0,                     # >1 = higher (also a touch faster)
    "max_chars": 900,                 # longer replies get cut at a sentence: "The rest is on screen."
    "strip_patterns": [],             # regexes removed before speaking (e.g. a signature line)
    # --- wake-word listener ---
    "wake_phrase": "hey claude",      # words must be in the Vosk vocabulary; spell sounds out, e.g. "yo see see"
    "strip_regex": "",                # extra regex for how Whisper writes your wake phrase, removed from the start
    "tmux_session": "voicecat",       # the listener types into Claude Code running in this tmux session
    "whisper_model": "base.en",       # tiny.en / base.en / small.en — bigger = better + slower
    "mic_device": "default",          # arecord -D value
}

def load():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG) as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        pass
    return cfg

def voice_path(cfg):
    return os.path.join(VOICES, cfg["voice"] + ".onnx")
