"""Materialize a frozen bundle into a new directory, then run its CPU checks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    bundle_path = Path(__file__).resolve().with_name("BUNDLE.json")
    assert hashlib.sha256(bundle_path.read_bytes()).hexdigest() == "732be16114d4e4ad2317a396c3fbde807b79ab3cf083969a502d345f6c2abab9"
    bundle = json.loads(bundle_path.read_text())
    output = args.output.absolute()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name, content in bundle["files"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid frozen bundle path")
        expected = bundle["file_sha256"][name]
        if hashlib.sha256(content.encode()).hexdigest() != expected:
            raise ValueError("frozen bundle SHA mismatch")
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as handle:
            handle.write(content)
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise ValueError("materialized file SHA mismatch")
    if args.prepare_only:
        print(json.dumps({"prepared": str(output), "numerical_execution": False,
                          "files_verified": len(bundle["files"])}))
        return
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    completed = subprocess.run([args.python, "-I", "-B", str(output / "runner.py")],
                               cwd=output, env=env, timeout=180, check=False)
    raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
