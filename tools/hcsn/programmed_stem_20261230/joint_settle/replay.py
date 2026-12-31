"""Offline build. Only the two private wrapper interfaces are appended in a temporary copy."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent
BASE = D.parent / "joint_balance"
PINS = {
    "reference.rs": "31e2c97e2d9a11a380529270ec0238158132ef77b89fb52271304d2d56462d5e",
    "split.rs": "0cc0b32f0601b3b4b4d5b572f0307c5fbbd48a40aab422f5f40f42f79cc2f006",
    "protocol.rs": "8061e12f5274b2c1868ae5d195a9b88395e1b01019f50b9947d21ca159679215",
    "replay.py": "05870818433b1565f6cc51a1ceb290ca8a3b6483b983bcc817fe4bbfefc40054"
}
NAMES = ["main.rs", "witness.rs", "worker.rs", "framing.rs"]


def balance():
    for key, digest in PINS.items():
        assert sha256((BASE / key).read_bytes()).hexdigest() == digest
    spec = importlib.util.spec_from_file_location("transfer", BASE / "replay.py")
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    prior.D = D
    prior.NAMES = NAMES
    return prior


def prepare(here, work):
    balance().prepare(here, work)
    copy = here / "compiled/src"
    for name, suffix in [("reference.rs", ""), ("protocol.rs", "framing.rs"), ("split.rs", "worker.rs")]:
        original = (BASE / name).read_bytes()
        extension = f'\ninclude!("{suffix}");\n'.encode() if suffix else b""
        (copy / name).write_bytes(original + extension)


def compile_only(here, work):
    prior = balance()
    mod = prior.build_api()
    copy = here / "compiled/src"
    assert (copy / "bank.rs").read_bytes() == (prior.BASE / "bank.rs").read_bytes()
    payload = (work / "binding/chain34.u8").read_bytes()
    assert sha256(payload).hexdigest() == mod.PAGE
    assert sha256(payload[44336:50336]).hexdigest() == mod.SLICE
    exe = mod.compile_local(here)
    return exe, payload, dict(source=mod.SOURCE, rust_files=97, page=mod.PAGE, event_slice=mod.SLICE)


def run(here, work):
    exe, payload, ids = compile_only(here, work)
    sys.path.insert(0, str(D))
    from exercise import exercise
    result = exercise(exe, payload, here)
    result.update(ids)
    return json.dumps(result, sort_keys=True, indent=2)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("python3 -IB replay.py WORK_ROOT")
    work = Path(sys.argv[1]).resolve()
    os.environ.update(TMPDIR=str(D), CARGO_NET_OFFLINE="true")
    with tempfile.TemporaryDirectory(dir=D) as path:
        here = Path(path)
        prepare(here, work)
        print(run(here, work))
