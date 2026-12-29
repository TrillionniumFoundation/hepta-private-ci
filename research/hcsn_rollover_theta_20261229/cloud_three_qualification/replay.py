"""Replay the exact submitted source in a new local working directory."""
import argparse
import gzip
import hashlib
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--work", type=Path, required=True)
args = parser.parse_args()
source = gzip.decompress(Path(__file__).with_name("job.py.gz").read_bytes())
expected = "ffa941965d091ee29b88f008293bff7e10c5d3a5cd1666366e064c6688e61cfa"
if hashlib.sha256(source).hexdigest() != expected:
    raise ValueError("submitted source SHA256 mismatch")
destination = args.work.resolve()
destination.mkdir(parents=True, exist_ok=False)
(destination / "job.py").write_bytes(source)
raise SystemExit(subprocess.run([sys.executable, "-B", str(destination / "job.py")],
                                cwd=destination, check=False).returncode)
