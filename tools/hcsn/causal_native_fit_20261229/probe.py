"""Run a reviewed Rust example on SHA-256-pinned, expanded little-endian F32 files."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

PINS = {
    "0.1B": (403292272, "ca819847affa1045effef51cfedf77678bb1b65207f6b270d414038b0470fe3e"),
    "0.5B": (2014740592, "0e7784ece52e92818d6bd3a6582f7e377e1d97c85a7b16150129112b64105640"),
    "1B": (3986759792, "fa4af915e76e296a77d424abe69d1f1cc68bb363d81a6b7daba76bc10dade386"),
}


def fingerprint(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while data := stream.read(4 << 20):
            h.update(data)
    return path.stat().st_size, h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    base = args.weights.resolve(strict=True)
    if fingerprint(binary)[1] != args.sha256:
        raise ValueError("unexpected executable")
    stamps = {}
    for size, pin in PINS.items():
        p = base / (size + ".f32")
        if p.is_symlink() or fingerprint(p) != pin:
            raise ValueError("expanded weight mismatch " + size)
        stamps[p] = p.stat().st_mtime_ns, p.stat().st_size, p.stat().st_ino
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:
        result = subprocess.run([str(binary), str(base)], env={"HOME": cwd, "TMPDIR": cwd},
                                cwd=cwd, timeout=600, check=True, stdout=subprocess.PIPE)
    for p, stamp in stamps.items():
        if (p.stat().st_mtime_ns, p.stat().st_size, p.stat().st_ino) != stamp:
            raise ValueError("input changed during run")
    print(json.dumps(dict(binary_sha256=args.sha256, weights=PINS, exit=result.returncode,
                          run_seconds=time.monotonic() - start, rows=json.loads(result.stdout)),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
