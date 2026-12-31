"""Native multigeneration reference and manual sparse split. CPU, local inputs only."""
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
PIN = "0194eecb144d254047fa37c0c93709b100cd80ef447880b4e97001833636ce7e"
PAGE = "95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6"
NAMES = ["ownership.rs", "main.rs", "drive.rs", "kernel.rs", "merge.rs", "rank.rs"]


def build_api():
    assert sha256((BASE / "replay.py").read_bytes()).hexdigest() == PIN
    spec = importlib.util.spec_from_file_location("genesis", BASE / "replay.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.D = D
    mod.NAMES = NAMES
    return mod


def prepare(here, work):
    build_api().prepare(here, work)


def run(here, work):
    source = (work / "signal/linked/source34.u8").read_bytes()
    assert len(source) == 71680 and sha256(source).hexdigest() == PAGE
    api = build_api()
    exe = api.compile_local(here)
    result = json.loads(subprocess.check_output([exe], input=source, cwd=here, timeout=240))
    result.update(source=api.SOURCE, rust_files=97, page=PAGE)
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
