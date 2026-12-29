"""Check the format identity, earlier receipts and the conditional sizing projection."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "phase_68_checkpoint"
SESSION = HERE.parent / "phase_71_session"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def run():
    replay = json.loads((HERE / "replay.json").read_bytes())
    for name, expected in replay["sha256"].items():
        check(Path(name).name == name, "recorded filename")
        check(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected, name)
    option = "-IBO" if sys.flags.optimize else "-IB"
    command = [sys.executable, option]
    fmt = subprocess.check_output(command + [str(HERE / "verify.py"), "--transfer", str(OLD / "transfer.json"),
                                  "--comparison", str(OLD / "compare.json"), "--locate", "204", "205"], cwd=HERE)
    with tempfile.TemporaryDirectory() as tmp:
        edits = Path(tmp).resolve()
        for source, dest in (("projection.json", "receipt.json"), ("cell_bytes.py", "cell_bytes.py"),
                             ("bytes.json", "bytes.json")):
            with (edits / dest).open("xb") as f:
                f.write((SESSION / source).read_bytes())
        # The sizing program imports two pinned sibling modules. Keep the interpreter isolated.
        loader = ("import pathlib,runpy,sys; p=pathlib.Path(sys.argv[1]); "
                  "sys.path.insert(0,str(p.parent)); sys.argv=sys.argv[1:]; "
                  "runpy.run_path(str(p),run_name='__main__')")
        raw = subprocess.check_output(command + ["-c", loader, str(HERE / "verify75.py"),
                                      "--format", str(HERE), "--edits", str(edits),
                                      "--projection", str(HERE / "projection.json"),
                                      "--pins", str(HERE / "pins.json")], cwd=HERE)
    check(json.loads(raw) == json.loads((HERE / "verified.json").read_bytes()), "recorded sizing result")
    check(json.loads(fmt)["observed_npy_roundtrip_matches"] == 208, "physical NPY round-trip")
    return dict(format_record=json.loads(fmt), sizing_recomputed=True, raw_weight_access=False,
                additional_versions_written=0, remote_availability=False, production_enabled=False)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":"), allow_nan=False))
