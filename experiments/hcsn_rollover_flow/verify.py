"""Offline checks for the rollover-flow research package. Run from this folder."""
import argparse
import collections
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(*args, cwd=ROOT, capture=False):
    print("+", *args, flush=True)
    return subprocess.run(
        args, cwd=cwd, check=True, stdout=subprocess.PIPE if capture else None
    ).stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--proof", action="store_true", help="recompute integer enclosures")
    parser.add_argument("--data", type=Path, help="R10 extracted input root")
    opt = parser.parse_args()
    assert __debug__, "run with Python assertions enabled"
    for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[key] = "1"
    py = [sys.executable, "-B"]
    for file in ROOT.rglob("*.py"):
        compile(file.read_bytes(), str(file), "exec")
    for md in ROOT.rglob("*.md"):
        for path in re.findall(r'\]\(([^ )#]+)\)', md.read_text()):
            if not path.startswith(("https:", "http:")) and "." in path and path.isascii() and chr(92) not in path:
                assert (md.parent/path).exists(), (md, path)
    with (ROOT/"audit/issues.csv").open() as f:
        issues = list(csv.reader(f))[1:]
        assert len(issues) == 54 == len(set(r[0] for r in issues))
        for row in issues:
            assert row[4] == '上轮' or (ROOT/row[4]).exists()
        print("Issue register", collections.Counter(r[3] for r in issues))
    run(*py, "audit/verify.py")
    run(*py, "bench/verify.py")
    run(*py, "bench/av.py", "--check")
    run(*py, "-m", "unittest", "-v", "test_local.py", cwd=ROOT/"editing")
    run(*py, "-m", "flow.check")
    run(*py, "rewrite/verify.py")
    run(*py, "-m", "robust.circuits")
    run(*py, "-m", "native.check")
    if opt.proof:
        with tempfile.TemporaryDirectory() as build:
            for stem in ("proof", "fast"):
                exe = str(Path(build)/stem)
                run("g++", "-O3", "-std=c++17", "theory/"+stem+".cpp", "-lgmpxx", "-lgmp", "-o", exe)
                assert run(exe, capture=True) == (ROOT/"theory"/(stem+".jsonl")).read_bytes()
    if opt.data:
        data = str(opt.data.resolve())
        run(*py, "-m", "adaptive.check", data)
        results = json.loads(run(*py, "-m", "native.replay", data, capture=True))
        for key, record in json.loads((ROOT/"native/replay.json").read_text()).items():
            assert all(results[key][k] == v for k, v in record.items() if k != 'max_abs')
            assert results[key]['max_abs'] < 2e-12
    print("Passed selected checks. Timed training, remote execution and HIA services are separate.")


if __name__ == "__main__":
    main()
