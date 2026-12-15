"""Isolate runs and collect outputs. Run in an empty directory of your choice."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    runs = {}
    for name, script in [("result", []), ("stopping_result", ["bundle.py"]),
                         ("positive_result", ["repair.py"]),
                         ("positive_stopping_result", ["repair.py", "--stop"])]:
        if script:
            source = subprocess.check_output([sys.executable, "-B", *script], cwd=root)
        else:
            source = (root/"train.py").read_bytes()
        job = args.out/name
        job.mkdir()
        (job/"job.py").write_bytes(source)
        subprocess.run([sys.executable, "-B", "job.py"], cwd=job, check=True)
        payload = (job/"result.json").read_bytes()
        key = name+".json"
        (args.out/key).write_bytes(payload)
        runs[key] = dict(source_sha256=digest(source), result_sha256=digest(payload),
                         platform=platform.machine(), python=platform.python_version(), provider="local_cpu")
    (args.out/"runs.json").write_text(json.dumps(runs, indent=2)+"\n")


if __name__ == "__main__":
    main()
