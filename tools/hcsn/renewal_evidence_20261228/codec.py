"""Factor archive for the measured renewal weights. Re-expand and check every byte."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

from .program import EvidenceProgram, SCHEMA
from .runtime import Reader
from ..foundation_20261227.artifacts import write_checkpoint


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for data in iter(lambda:f.read(1<<20), b""):
            h.update(data)
    return h.hexdigest()


def pack(model, archive):
    archive.mkdir(parents=True, exist_ok=False)
    with Reader(model) as source:
        p = EvidenceProgram(source.size)
        # Keep the unrounded DCT so the decoder need not reproduce libm cosines.
        blocks = dict(basis=p.basis, clock=p.clock)
        for key in source.tensors:
            if not key.startswith("blocks."):
                blocks[key] = source.weight(key)
        np.savez_compressed(archive/"factors.npz", **blocks)
        shutil.copyfile(model/"manifest.json", archive/"manifest.json")
        print(source.size, source.identity, digest(archive/"factors.npz"), flush=True)


def unpack(archive, target):
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    m = json.loads((archive/"manifest.json").read_text())
    if m["metadata"]["schema"] != SCHEMA:
        raise ValueError("wrong model type")
    p = EvidenceProgram(m["metadata"]["preset"])
    with np.load(archive/"factors.npz", allow_pickle=False) as packed:
        factors = {k:packed[k] for k in packed.files}
    p.basis, p.clock = factors.pop("basis"), factors.pop("clock")
    if p.basis.shape != (p.d, p.d) or p.clock.shape != (p.d,):
        raise ValueError("invalid basis")
    def fill(s, offset, count):
        if s.name in factors:
            return factors[s.name].reshape(-1)[offset:offset+count]
        return p.fill(s, offset, count)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        out = Path(tmp)/"candidate"
        write_checkpoint(out, p.specs, fill, metadata=m["metadata"], max_chunk_bytes=8<<20)
        if (out/"manifest.json").read_bytes() != (archive/"manifest.json").read_bytes():
            raise ArithmeticError("reconstruction mismatch; no installation")
        if target.exists():
            raise FileExistsError(target)
        out.rename(target)
    print(target.name, digest(target/"manifest.json"), "verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["pack","unpack"])
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("sizes", nargs="+")
    args = parser.parse_args()
    for size in args.sizes:
        if size not in ("smoke", "0.1B", "0.5B", "1B"):
            sys.exit("unknown size")
        (pack if args.operation=="pack" else unpack)(args.source/size, args.dest/size)
