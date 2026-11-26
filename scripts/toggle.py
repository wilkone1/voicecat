#!/usr/bin/env python3
"""toggle.py on|off|status: flip VoiceCat read-aloud."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

arg = (sys.argv[1:] or ["status"])[0]
os.makedirs(common.STATE, exist_ok=True)
if arg == "on":
    open(common.TOGGLE, "a").close()
elif arg == "off":
    if os.path.exists(common.TOGGLE):
        os.remove(common.TOGGLE)
    try:
        os.killpg(int(open(common.PGID_FILE).read()), 15)  # stop mid-sentence too
    except Exception:
        pass
ready = os.path.exists(common.VENV_PY) and os.path.exists(common.voice_path(common.load()))
print(f"VoiceCat read-aloud: {'ON' if os.path.exists(common.TOGGLE) else 'OFF'}"
      + ("" if ready else " (not set up yet: run /voicecat:setup; using the system voice until then)"))
