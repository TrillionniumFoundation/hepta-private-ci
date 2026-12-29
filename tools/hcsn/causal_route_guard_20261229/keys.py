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
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('binary', type=Path)
    ap.add_argument('weights', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--sha256', required=True)
    args = ap.parse_args()
    binary = args.binary.resolve(strict=True)
    if fingerprint(binary)[1] != args.sha256:
        raise ValueError('test executable')
    source = args.weights.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    result = {}
    for tag, layers, width in [('0.1B',24,1024),('0.5B',30,2048),('1B',38,2560)]:
        src, dst = source/(tag+'.f32'),output/(tag+'.f32')
        if src.is_symlink() or fingerprint(src) != PINS[tag]:
            raise ValueError(tag)
        with tempfile.TemporaryDirectory() as cwd:
            subprocess.run([str(binary),str(layers),str(width),str(src),str(dst)],cwd=cwd,
                           env={'HOME':cwd,'TMPDIR':cwd},timeout=450,check=True)
        raw = dst.read_bytes()
        with src.open('rb') as f:
            f.seek(-8*(width+1)*4,2)
            head = f.read(4*(width+1)*4)
        if len(raw) != 16*(2*width+1) or raw[16*width:] != head:
            raise ValueError('ACT layout')
        result[tag] = dict(bytes=len(raw), layers=layers, width=width, sha256=hashlib.sha256(raw).hexdigest(),
                           key_sha256=hashlib.sha256(raw[:16*width]).hexdigest(),
                           act_sha256=hashlib.sha256(head).hexdigest(), base_sha256=PINS[tag][1])
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == '__main__':
    main()
