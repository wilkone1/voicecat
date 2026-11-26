#!/usr/bin/env python3
"""VoiceCat setup: everything installs under ~/.local/share/voicecat (no sudo).

  setup.py              read-aloud only (Piper + one voice, ~270 MB)
  setup.py --listener   also the wake-word listener (Vosk + Whisper, ~350 MB more; Linux)
  setup.py --voice en_GB-alan-medium   pick a different Piper voice
Safe to run again; finished steps are skipped.
"""
import argparse, json, os, platform, shutil, subprocess, sys, urllib.request, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOSK_URL = f"https://alphacephei.com/vosk/models/{common.VOSK_MODEL_NAME}.zip"


def step(msg):
    print(f"==> {msg}", flush=True)


def run(cmd):
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listener", action="store_true", help="also install the wake-word listener")
    ap.add_argument("--voice", help="Piper voice name, e.g. en_GB-alan-medium")
    args = ap.parse_args()
    linux = platform.system() == "Linux"

    # config first, so the voice choice sticks
    os.makedirs(common.CONFIG_DIR, exist_ok=True)
    cfg = {}
    if os.path.exists(common.CONFIG):
        cfg = json.load(open(common.CONFIG))
    if args.voice:
        cfg["voice"] = args.voice
    cfg.setdefault("voice", common.DEFAULTS["voice"])
    json.dump(cfg, open(common.CONFIG, "w"), indent=2)
    full = common.load()

    if not os.path.exists(common.VENV_PY):
        step(f"creating Python environment in {common.VENV}")
        try:
            run([sys.executable, "-m", "venv", common.VENV])
        except subprocess.CalledProcessError:
            sys.exit("Could not create a Python venv. On Debian/Ubuntu: sudo apt install python3-venv")

    pkgs = ["piper-tts"] + (["vosk", "faster-whisper", "numpy"] if args.listener else [])
    step("installing " + ", ".join(pkgs))
    run([common.VENV_PY, "-m", "pip", "install", "-q", "--upgrade", "pip"] + pkgs)

    if not os.path.exists(common.voice_path(full)):
        step(f"downloading voice {full['voice']}")
        os.makedirs(common.VOICES, exist_ok=True)
        run([common.VENV_PY, "-m", "piper.download_voices", "--download-dir", common.VOICES, full["voice"]])

    if args.listener:
        dest = os.path.join(common.MODELS, common.VOSK_MODEL_NAME)
        if not os.path.isdir(dest):
            step("downloading wake-word model (Vosk, ~40 MB)")
            os.makedirs(common.MODELS, exist_ok=True)
            zpath = dest + ".zip"
            urllib.request.urlretrieve(VOSK_URL, zpath)
            zipfile.ZipFile(zpath).extractall(common.MODELS)
            os.remove(zpath)
        step(f"downloading speech-to-text model (Whisper {full['whisper_model']})")
        run([common.VENV_PY, "-c",
             f"from faster_whisper import WhisperModel; WhisperModel({full['whisper_model']!r}, device='cpu', compute_type='int8')"])
        # The plugin folder moves on every update, so the listener + launcher get copied
        # somewhere stable. Re-run setup after an update to refresh them.
        app = os.path.join(common.DATA, "app")
        os.makedirs(app, exist_ok=True)
        for name in ("common.py", "listener.py"):
            shutil.copy(os.path.join(ROOT, "scripts", name), app)
        bindir = os.path.expanduser("~/.local/bin")
        os.makedirs(bindir, exist_ok=True)
        launcher = os.path.join(bindir, "voicecat")
        shutil.copy(os.path.join(ROOT, "bin", "voicecat"), launcher)
        os.chmod(launcher, 0o755)
        step(f"installed the launcher: {launcher}")
        if bindir not in os.environ.get("PATH", "").split(os.pathsep):
            print(f"   note: {bindir} isn't on your PATH yet; add it, or run {launcher} directly", flush=True)

    missing = []
    if linux:
        missing += [t for t in (["aplay"] + (["arecord", "tmux"] if args.listener else [])) if not shutil.which(t)]
    if missing:
        print("\nMissing system tools: " + " ".join(missing) +
              "\n  Debian/Ubuntu: sudo apt install alsa-utils tmux", flush=True)

    os.makedirs(common.STATE, exist_ok=True)
    open(common.TOGGLE, "a").close()
    step("done. Read-aloud is ON.")
    if args.listener:
        print(f'   wake phrase: "{full["wake_phrase"]}"   start Claude with: voicecat', flush=True)
    run([sys.executable, os.path.join(ROOT, "scripts", "speak.py"), "--say",
         "VoiceCat is ready. I'll read my replies out loud."])


if __name__ == "__main__":
    main()
