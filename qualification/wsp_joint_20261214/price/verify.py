"""Rebuild and compare all numerical aggregates, allowing for host timing and library drift."""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile


def check_file(original, rebuilt):
    def equal(a, b):
        if a == b:
            return True
        try:
            return math.isclose(float(a), float(b), abs_tol=5e-10, rel_tol=1e-9)
        except ValueError:
            return False

    ignored = {"solver_ms", "median_ms", "low_ms", "high_ms", "ns"}
    if original.suffix == ".json":
        a, b = [json.loads(f.read_text()) for f in (original, rebuilt)]
        for k in ("python", "numpy", "scipy"):
            a.pop(k)
            b.pop(k)
        for k in a:
            if not equal(a[k], b[k]):
                raise ValueError((original.name, k))
        return
    with original.open() as old, rebuilt.open() as new:
        for i, (a, b) in enumerate(zip(csv.DictReader(old), csv.DictReader(new), strict=True)):
            if a.keys() != b.keys():
                raise ValueError((original.name, "header mismatch"))
            for k in a.keys() - ignored:
                if not equal(a[k], b[k]):
                    raise ValueError((original.name, i, k))


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    source = Path(sys.argv[1]).resolve()
    import os
    subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_price"], check=True,
                   cwd=base, env={**os.environ, "PRICE_INPUT": str(source)})
    with tempfile.TemporaryDirectory() as temp:
        for program in ["run.py", "fast.py", "diagnose.py", "coupled.py"]:
            subprocess.run([sys.executable, "-B", program, str(source), temp], cwd=base, check=True)
        expected = {x.name for x in (base / "results").iterdir()}
        import hashlib
        details = json.loads((base / "detail_checksums.json").read_text())
        for name, digest in details.items():
            if digest != hashlib.sha256((Path(temp)/name).read_bytes()).hexdigest():
                raise ValueError((name, "detail digest"))
        if expected | details.keys() != {x.name for x in Path(temp).iterdir()}:
            raise ValueError("result inventory mismatch")
        for name in sorted(expected):
            check_file(base/"results"/name, Path(temp)/name)
        print(f"{len(expected)} outputs and {len(details)} detail hashes verified. Timings and environment versions excluded.")
