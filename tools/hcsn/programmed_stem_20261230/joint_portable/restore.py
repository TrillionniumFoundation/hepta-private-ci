"""Reconstruct both locked manifests. With --compare, read every original NPY separately."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import numpy as np

from kernels import load, tensors, check, sha, SIZES, MANIFEST, Portable


def header(n):
    prefix = b"\x93NUMPY\x01\x00v\x00"
    body = ("{'descr': '<f4', 'fortran_order': False, 'shape': (%d,), }" % n).encode()
    return prefix + body.ljust(117, b" ") + b"\n"


def write_new(path, blob):
    with path.open("xb") as f:
        check(f.write(blob) == len(blob), "short write")
        f.flush()
        os.fsync(f.fileno())
    path.chmod(0o444)


class Sink:
    def __init__(self, folder=None):
        if folder is not None:
            check(folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir()),
                  "output must be a real empty directory")
        self.folder = folder
        self.saved = {}
        self.unique_bytes = 0
        self.chunks = 0
        self.bytes = 0

    def append(self, values, offset, reference=None):
        count = len(values)
        name = "chunk_%08d.npy" % self.chunks
        blob = header(count) + values.tobytes()
        digest = sha(blob)
        record = dict(file=name, count=count, offset=offset, sha256=digest, file_bytes=len(blob),
                      nonzero=int(np.count_nonzero(values)))
        if reference is not None:
            source, expected = reference
            check(record == expected, "wrong rebuilt chunk " + name)
            p = source / name
            check(p.is_file() and not p.is_symlink() and p.stat().st_size == len(blob),
                  "bad reference chunk " + name)
            original = p.read_bytes()
            check(sha(original) == digest and original == blob, "bad original chunk " + name)
        if self.folder is not None:
            path = self.folder / name
            if digest not in self.saved:
                write_new(path, blob)
            else:
                prior = self.folder / self.saved[digest]
                check(prior.read_bytes() == blob, "different previous chunk")
                os.link(prior, path)
            check(path.read_bytes() == blob, "export readback " + name)
        if digest not in self.saved:
            self.unique_bytes += len(blob)
            self.saved[digest] = name
        self.chunks += 1
        self.bytes += len(blob)
        return record


def run(key, *, compare=None, output=None, blas=False):
    started = time.perf_counter()
    check(not (compare and output), "use --compare and --output separately")
    _, width = SIZES[key]
    limit = width * 128
    source, reference = None, None
    if compare is not None:
        source = compare / key
        original = (source / "manifest.json").read_bytes()
        check(sha(original) == MANIFEST[key], "wrong reference manifest")
        reference = json.loads(original)["tensors"]
        check(len(list(source.glob("chunk_*.npy"))) == sum(len(x["chunks"]) for x in reference),
              "extra or missing reference chunks")
    weights = load(key)
    sink = Sink(output)
    product = np.matmul if blas else Portable()
    entries = []
    for i, (name, shape, owner, pages) in enumerate(tensors(weights, product)):
        recs = []
        dig = hashlib.sha256()
        total = 0
        nz = 0
        for h, page in enumerate(pages):
            values = np.ascontiguousarray(page, dtype="<f4").reshape(-1)
            check(len(values) <= limit and np.isfinite(values).all(), "invalid page")
            dig.update(values)
            ref = (source, reference[i]["chunks"][h]) if reference is not None else None
            rec = sink.append(values, total, ref)
            recs.append(rec)
            nz += rec["nonzero"]
            total += rec["count"]
        check(total == np.prod(shape), "tensor length " + name)
        entry = dict(name=name, shape=list(shape), owner=owner, category="parameter",
                     assignment="typed_dense_direct_v1", dtype="<f4", numel=total,
                     nonzero=nz, payload_sha256=dig.hexdigest(), chunks=recs)
        if reference is not None:
            check(entry == reference[i], "wrong tensor " + name)
        entries.append(entry)
    total = sum(e["numel"] for e in entries)
    counts = dict(buffer_scalars=0, chunks=sink.chunks, materialized_scalars=total,
                  nonzero_buffer_scalars=0, nonzero_parameter_scalars=sum(e["nonzero"] for e in entries),
                  parameter_scalars=total, physical_bytes=sink.bytes)
    manifest = dict(schema="hepta.hcsn.foundation.chunked-parameters.v2", format="npy-v1-f32le",
                    max_chunk_bytes=4*limit + 128, metadata=weights[0], tensors=entries, counts=counts)
    raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    check(sha(raw) == MANIFEST[key], "wrong reconstructed manifest " + key)
    if reference is not None:
        check(original == raw, "reference manifest bytes")
    if output is not None:
        write_new(output / "manifest.json", raw)
        check((output / "manifest.json").read_bytes() == raw, "export manifest")
    return dict(manifest=sha(raw), target=weights[0]["target"], mode="blas" if blas else "portable",
                comparison="every_file" if reference is not None else "manifest_commitment",
                exported=output is not None, counts=counts, tensors=len(entries),
                distinct_chunks=len(sink.saved), unique_bytes=sink.unique_bytes,
                deterministic_checks=None if blas else vars(product),
                seconds=round(time.perf_counter() - started, 6))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tier", choices=list(SIZES))
    p.add_argument("--blas", action="store_true", help="test local BLAS, still require the locked SHA")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--compare", type=Path, help="directory containing the original 05 and 10")
    group.add_argument("--output", type=Path, help="existing empty directory, one explicit tier")
    args = p.parse_args()
    if args.output is not None and not args.tier:
        p.error("select --tier for export")
    print(json.dumps({k:run(k, compare=args.compare, output=args.output, blas=args.blas)
                      for k in ([args.tier] if args.tier else SIZES)}, sort_keys=True, indent=2))
