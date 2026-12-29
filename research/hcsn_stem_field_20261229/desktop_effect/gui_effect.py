"""Frozen HCSN/HIA weights drive one real isolated X11 form, without training."""

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def read_after(path, timeout=8):
    until = time.monotonic() + timeout
    while not path.exists():
        if time.monotonic() > until:
            raise TimeoutError(str(path.name))
        time.sleep(0.02)
    return json.loads(path.read_text())


def gui_app(root, protocol):
    import tkinter as tk

    window = tk.Tk()
    window.title(protocol["window_title"])
    window.geometry("640x240+10+10")
    tk.Label(window, text="Hepta HCSN: isolated desktop effect", font=("sans", 16)).pack(pady=15)
    tk.Label(window, text="Observe the form, enter the specified text, and submit.").pack()
    entry = tk.Entry(window, font=("sans", 14), width=45)
    entry.pack(pady=15)
    status = tk.Label(window, text="Waiting for input")
    status.pack()
    key_events = []

    def key(event):
        key_events.append({"keysym": event.keysym, "monotonic_ns": time.monotonic_ns()})

    def submit(event=None):
        if event is not None:
            key(event)
        value = entry.get()
        receipt = {"schema": "hepta.hcsn.gui-effect.receipt.v1", "submitted_text": value,
                   "text_sha256": hashlib.sha256(value.encode()).hexdigest(),
                   "matches_expected": value == protocol["expected_text"],
                   "key_events": key_events, "monotonic_ns": time.monotonic_ns()}
        with (root / "gui_receipt.json").open("x") as handle:
            handle.write(json.dumps(receipt, indent=2) + "\n")
        status.config(text="Verified" if receipt["matches_expected"] else "Text mismatch")

    entry.bind("<KeyPress>", key)
    entry.bind("<Return>", submit)
    tk.Button(window, text="Submit", command=submit).pack(pady=5)
    window.update_idletasks()
    entry.focus_set()
    with (root / "gui_ready.json").open("x") as handle:
        json.dump({"window_title": protocol["window_title"], "entry_exists": bool(entry.winfo_exists()),
                   "entry_empty": entry.get() == "", "display_contract": "dedicated Xvfb display"}, handle)
    window.mainloop()


def load_native(root):
    from tools.hcsn.stem_cell_20261229.native import NativeHCSN

    identity = json.loads((root / "native/build.json").read_text())
    binary = root / "native/hcsn_state_readout.so"
    assert hashlib.sha256(binary.read_bytes()).hexdigest() == identity["elf_sha256"]
    backend = NativeHCSN.__new__(NativeHCSN)
    backend.directory = root / "native_execution"
    backend.directory.mkdir()
    backend.identity = identity
    backend.library = ctypes.CDLL(str(binary))
    backend.library.renewal_step.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
    backend.library.renewal_step.restype = ctypes.c_uint64
    backend.library.dense_readout.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
                                             ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t]
    backend.library.dense_readout.restype = ctypes.c_uint64
    backend.library.lowpass_q24.argtypes = [ctypes.c_int64] * 3
    backend.library.lowpass_q24.restype = ctypes.c_int64
    backend.native_calls = {"renewal_step": 0, "dense_readout": 0, "lowpass_q24": 0}
    backend.observations = []
    return backend


def execute(root, protocol):
    sys.path.insert(0, str(root))
    from tools.hcsn.stem_cell_20261229.model import Event, StemCell

    sources = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    for record in sources["files"]:
        assert hashlib.sha256((root / record["path"]).read_bytes()).hexdigest() == record["sha256"]
    assert os.environ.get("DISPLAY"), "isolated X11 display required"
    backend = load_native(root)
    model = StemCell.load(root / "model-after", backend=backend)
    parent = StemCell.load(root / "model-before", backend=backend)
    original_weights = model.weights.tobytes()
    records, effects = [], []
    app = subprocess.Popen([sys.executable, str(root / "gui_effect.py"), "--root", str(root), "--app"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        ready = read_after(root / "gui_ready.json")
        assert ready["window_title"] == protocol["window_title"]
        search = subprocess.run(["/usr/bin/xdotool", "search", "--sync", "--onlyvisible", "--name",
                                 "^" + protocol["window_title"] + "$"],
                                check=True, capture_output=True, text=True, timeout=8)
        windows = search.stdout.split()
        assert len(windows) == 1, "exactly one owned test window required"
        state, observed, last_time = model.initial_state(), False, time.monotonic()
        for _ in range(protocol["maximum_model_steps"]):
            now = time.monotonic()
            uncertainty = protocol["uncertainty_after_observation"] if observed else protocol["uncertainty_before_observation"]
            event = Event(risk=0, evidence=1, progress=0, uncertainty=uncertainty, budget=1, dt=now-last_time)
            last_time = now
            result = model.step(event, state)
            state = result.state
            record = {"event": event.__dict__, "action": result.action,
                      "decision": result.heads["Decision"].tolist(), "features": result.features.tolist(), "clock": state.clock}
            if not records:
                record["parent_action_same_event"] = parent.step(event, parent.initial_state()).action
            records.append(record)
            if result.action == "OBSERVE":
                assert not observed, "repeated observation exceeds finite task contract"
                current = json.loads((root / "gui_ready.json").read_text())
                assert current["entry_exists"] and current["entry_empty"]
                observed = True
            elif result.action == "ACT":
                assert observed, "task requires observation before effects"
                commands = [["/usr/bin/xdotool", "windowfocus", "--sync", windows[0]],
                            ["/usr/bin/xdotool", "type", "--window", windows[0], "--clearmodifiers", "--delay", "4", protocol["expected_text"]],
                            ["/usr/bin/xdotool", "key", "--window", windows[0], "Return"]]
                for command in commands:
                    actual = subprocess.run(command, check=True, capture_output=True, text=True, timeout=8)
                    effects.append({"argv": command, "exit_code": actual.returncode, "stdout": actual.stdout, "stderr": actual.stderr})
                break
            else:
                raise AssertionError("model did not choose an accepted task action")
        receipt = read_after(root / "gui_receipt.json")
        actions = [record["action"] for record in records]
        assert actions == protocol["required_actions"]
        assert records[0]["parent_action_same_event"] == protocol["parent_first_action"]
        assert receipt["matches_expected"] and receipt["submitted_text"] == protocol["expected_text"]
        assert len(receipt["key_events"]) >= len(protocol["expected_text"]) + 1
        assert receipt["key_events"][-1]["keysym"] == "Return"
        assert model.weights.tobytes() == original_weights
        try:
            from PIL import ImageGrab
            image = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
            image.save(root / "gui_result.png")
            screenshot = {"captured": True, "size": list(image.size), "sha256": hashlib.sha256((root / "gui_result.png").read_bytes()).hexdigest()}
        except (ImportError, OSError) as exc:
            screenshot = {"captured": False, "reason": type(exc).__name__}
        result = {"schema": "hepta.hcsn.gui-effect.result.v1", "passed": True,
                  "protocol_sha256": hashlib.sha256((root / "PROTOCOL.json").read_bytes()).hexdigest(),
                  "model_id": model.model_id, "parent_model_id": parent.model_id, "actual_model_actions": actions,
                  "parent_first_action": records[0]["parent_action_same_event"], "model_steps": len(records),
                  "actual_x11_commands": len(effects), "gui_key_events": len(receipt["key_events"]),
                  "weights_unchanged": True, "optimizer_steps": 0, "backward_calls": 0, "gpu_used": False,
                  "native_calls": backend.native_calls, "screenshot": screenshot,
                  "interpretation": "Finite structured GUI contract and explicit motor program; no raw-screen semantic encoder, Agentd dispatch, phone or general device claim."}
        for filename, value in [("EVENTS.json", records), ("EFFECTS.json", effects), ("RESULT.json", result)]:
            (root / filename).write_text(json.dumps(value, indent=2) + "\n")
        backend.write_observations()
        print(json.dumps(result, sort_keys=True))
    finally:
        (root / "EVENTS.json").write_text(json.dumps(records, indent=2) + "\n")
        (root / "EFFECTS.json").write_text(json.dumps(effects, indent=2) + "\n")
        backend.write_observations()
        app.terminate()
        stdout, stderr = app.communicate(timeout=5)
        (root / "gui_stdout.txt").write_text(stdout)
        (root / "gui_stderr.txt").write_text(stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--app", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    if args.app:
        gui_app(root, protocol)
    else:
        execute(root, protocol)
