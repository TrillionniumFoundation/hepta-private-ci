"""Single-purpose isolated transport test. Never accepts HCU1 actions or user text.

Run with the Python standard library inside xvfb-run -a, which provides a
separate X server. Optional Android file round-trip uses an already-authorized
device and a fresh private test folder. It does not interact with any app.
"""
from hashlib import sha256
import json
import os
import subprocess
import sys
import tkinter as tk

# These are the first 20 predicted digits from ORGAN_TEST.json, not actions.
FIXTURE = "82901365734988261510"


def cmd(argv, data=None):
    return subprocess.run(argv, input=data, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=True, timeout=10).stdout


def isolated_form():
    if not os.environ.get("XAUTHORITY") or "xvfb-run" not in os.environ["XAUTHORITY"]:
        raise RuntimeError("separate xvfb-run server required")
    app = tk.Tk()
    app.title("Hepta private digit test")
    buffer = tk.Entry(app,width=28)
    buffer.pack()
    submitted = []
    buffer.bind("<Return>",lambda _:submitted.append(buffer.get()))
    app.update()
    buffer.focus_force()
    app.update()
    if app.focus_get()!=buffer:
        raise RuntimeError("test entry is not focused")
    cmd(["xdotool","type","--delay","8",FIXTURE])
    cmd(["xdotool","key","Return"])
    app.update()
    app.destroy()
    if submitted!=[FIXTURE]:
        raise RuntimeError("test form did not receive the expected digits")
    return submitted[0]


def android_file(payload):
    if payload!=FIXTURE:
        raise ValueError("fixed test vector required")
    # One literal shell program. No host, device, path or shell syntax from model output.
    src = """set -eu
umask 077
work=$(mktemp -d /data/local/tmp/hepta-digit.XXXXXXXX)
trap 'rm -f "$work"/form.txt; rmdir "$work"' EXIT
cat > "$work"/form.txt
cat "$work"/form.txt"""
    raw = cmd(["adb","shell","-T",src],payload.encode("ascii"))
    if raw!=FIXTURE.encode("ascii"):
        raise RuntimeError("Android readback mismatch")
    return raw.decode("ascii")


if __name__=="__main__":
    if sys.argv[1:] not in ([],["--android-file"]):
        raise ValueError("unknown mode")
    observed = isolated_form()
    out = dict(typed_and_submitted=len(observed),host_form_exact=observed==FIXTURE,
               xserver="xvfb",android_app_control=False,executed_proposals=0,
               input_sha256=sha256(observed.encode()).hexdigest())
    if sys.argv[1:]:
        from_device = android_file(observed)
        out["android_file_exact"] = from_device==FIXTURE
        out["android_file_sha256"] = sha256(from_device.encode()).hexdigest()
    print(json.dumps(out,sort_keys=True))
