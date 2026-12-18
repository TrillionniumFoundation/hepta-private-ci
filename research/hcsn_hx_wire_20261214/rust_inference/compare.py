"""Compile and verify the Rust HX predictor. Only the Python standard library is used."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

SRC = Path(__file__).with_name("hx.rs")


def doubles(buf):
    values = [x for x, in struct.iter_unpack("<d", buf)]
    if not all(map(math.isfinite, values)):
        raise ValueError("inference produced nonfinite output")
    return values


def verify(root, rustc, tmp):
    meta = json.loads((root / "fixtures.json").read_text())
    table = root / "table.bin"
    if sha256(table.read_bytes()).hexdigest() != meta["table_sha256"]:
        raise ValueError("table digest mismatch")
    report = dict(rustc=subprocess.check_output([rustc, "--version"], text=True).strip(),
                  source_sha256=sha256(SRC.read_bytes()).hexdigest(), fixtures=meta)
    common = [rustc, "--edition=2021", "-Dwarnings", "-O", "-Cstrip=symbols", str(SRC)]
    if "linux-gnu" in subprocess.check_output([rustc, "-vV"], text=True):
        common.append("-Clink-arg=-fuse-ld=bfd")
    report["flags"] = [flag for flag in common[1:] if flag != str(SRC)]
    tests = tmp / "hx_tests"
    exe = tmp / "hx"
    subprocess.run([*common, "--test", "-o", tests], check=True)
    testlog = subprocess.check_output([tests, "--test-threads=1"], text=True)
    tests.unlink()
    report["tests"] = [line for line in testlog.splitlines() if line.endswith(" ... ok")]
    if len(report["tests"]) != 3:
        raise AssertionError(testlog)
    subprocess.run([*common, "-o", exe], check=True)
    for name in ("digits", "audio"):
        model = root / f"{name}.bin"
        if sha256(model.read_bytes()).hexdigest() != meta[name]["model_sha256"]:
            raise ValueError("weight digest mismatch")
        rows = []
        for i in range(meta[name]["items"]):
            inp = root / f"{name}{i}.x"
            expected = doubles((root / f"{name}{i}.y").read_bytes())
            actual = doubles(subprocess.check_output([exe, table, model, inp]))
            size = 16 * meta[name]["steps"] + 10
            if len(actual) != size or len(expected) != size:
                raise ValueError("unexpected number of FP64 outputs")
            errors = [abs(x - y) for x, y in zip(actual, expected)]
            a, b = actual[-10:], expected[-10:]
            pred = a.index(max(a))
            if max(errors) > 2e-12 or pred != b.index(max(b)):
                raise AssertionError(f"{name}{i} inference parity failed")
            rows.append(dict(wire_max_abs=max(errors[:-10]), logits_max_abs=max(errors[-10:]),
                             predicted=pred))
        report[name] = rows
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--rustc", default="rustc")
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        print(json.dumps(verify(args.directory, args.rustc, Path(scratch)), indent=2))
