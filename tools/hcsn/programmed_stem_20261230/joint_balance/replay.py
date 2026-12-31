"""Rebuild the reference kernels offline and link one disposable split experiment."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent
BASE = D.parent / "joint_genesis"
PINS = {
    "replay.py": "0194eecb144d254047fa37c0c93709b100cd80ef447880b4e97001833636ce7e",
    "bank.rs": "7babdafb3d4d8f789d9fdcb09acd0764091db29342ae074cd4a17ebcc208fb36",
}
NAMES = ["main.rs", "reference.rs", "split.rs", "protocol.rs", "cases.rs"]


def build_api():
    for name, expected in PINS.items():
        assert sha256((BASE / name).read_bytes()).hexdigest() == expected
    spec = importlib.util.spec_from_file_location("reference", BASE / "replay.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.D = D
    mod.NAMES = NAMES
    return mod


def prepare(here, work):
    mod = build_api()
    mod.prepare(here, work)
    (here / "compiled/src/bank.rs").write_bytes((BASE / "bank.rs").read_bytes())


def summarize(result):
    metrics = ["wrong_steps", "differences", "first_age", "rounds", "messages",
               "payload_bits", "wire_bytes", "max_step_bits", "max_step_bytes"]
    totals = {}
    for case in result["tests"].values():
        for name, arm in tuple(case.items()):
            if not isinstance(arm, dict):
                continue
            assert set(arm) == set(metrics)
            case[name] = [arm[k] for k in metrics]
            row = totals.setdefault(name, [0] * 7)
            values = [case["steps"], arm["wrong_steps"], sum(arm["differences"]),
                      arm["rounds"], arm["messages"], arm["payload_bits"], arm["wire_bytes"]]
            totals[name] = [a + b for a, b in zip(row, values)]
    result.update(
        columns=metrics,
        planes=["time", "activation", "activity", "threshold", "eligibility"],
        total_columns=["steps", "wrong_steps", "wrong_coordinates", "rounds",
                       "messages", "payload_bits", "wire_bytes"],
        totals=totals,
    )
    for key in ["Boundary", "Sparse", "Checked", "Confirmed"]:
        assert totals[key][:3] == [2846, 0, 0]
    # Preserve each row on one line for diffing and independent replay.
    def pack(obj, level=0):
        if not isinstance(obj, dict):
            return json.dumps(obj, separators=(",", ":"))
        indent = "  " * level
        pairs = [indent + "  " + json.dumps(k) + ": " + pack(v, level+1)
                 for k, v in sorted(obj.items())]
        return "{\n" + ",\n".join(pairs) + "\n" + indent + "}"
    return pack(result)


def replay(here, work):
    mod = build_api()
    payload = (work / "binding/chain34.u8").read_bytes()
    assert sha256(payload).hexdigest() == mod.PAGE
    assert sha256(payload[44336:50336]).hexdigest() == mod.SLICE
    assert (here / "compiled/src/bank.rs").read_bytes() == (BASE / "bank.rs").read_bytes()
    exe = mod.compile_local(here)
    out = subprocess.check_output([exe], input=payload, cwd=here, timeout=180)
    result = json.loads(out)
    result.update(source=mod.SOURCE, source_count=97, page=mod.PAGE, event_slice=mod.SLICE)
    return summarize(result)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("python3 -IB replay.py WORK_ROOT")
    work = Path(sys.argv[1]).resolve()
    os.environ.update(TMPDIR=str(D), CARGO_NET_OFFLINE="true")
    with tempfile.TemporaryDirectory(dir=D) as path:
        here = Path(path)
        prepare(here, work)
        print(replay(here, work))
