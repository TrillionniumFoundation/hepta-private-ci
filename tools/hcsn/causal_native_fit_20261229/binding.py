"""Construct only SHA-256 and size references to a split backbone and both PRED head versions."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

# Original expanded stream, original head, single-row intervention from causal_execute.
INFO = {
    "0.1B": (1024, 403292272, "ca819847affa1045effef51cfedf77678bb1b65207f6b270d414038b0470fe3e",
             "a08c3375a94097da687b3cdbf984ca8a4c4ddf14c0fe893fd1597987fb9201b9",
             "185c55e94bf9d2b472d55d61b366dc91eaf2103fac2efe458d93182e6f0d5220"),
    "0.5B": (2048, 2014740592, "0e7784ece52e92818d6bd3a6582f7e377e1d97c85a7b16150129112b64105640",
             "d3beaf1a1167c6bec1a77c144eac14b94f7d33044bc1e60ebecdad8cedf7397d",
             "d60a4c050bdc403059263fdf58b6cf09f290592ca5e576f334b84d3189b7abb3"),
    "1B": (2560, 3986759792, "fa4af915e76e296a77d424abe69d1f1cc68bb363d81a6b7daba76bc10dade386",
           "e31eacc9f55bb3358ec379863d2929892447f83eb02421e136095e5177cb1f3b",
           "96646173827ed8511eced8b0899d2052db8d2140c7ff000ffad22e913d9146d5"),
}


def sha(x):
    return hashlib.sha256(x).hexdigest()


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def references(parent, tag):
    d, length, expected, head, child = INFO[tag]
    n = 28 * (d + 1) * 4
    prefix = length - n
    p = parent / (tag + ".f32")
    if p.is_symlink() or p.stat().st_size != length:
        raise ValueError("unexpected length")
    h = hashlib.sha256()
    with p.open("rb") as stream:
        left = prefix
        while left:
            block = stream.read(min(left, 4 << 20))
            if not block:
                raise ValueError("short prefix")
            h.update(block)
            left -= len(block)
        raw = stream.read(n)
    whole = h.copy()
    whole.update(raw)
    if whole.hexdigest() != expected or sha(raw) != head:
        raise ValueError("original")
    candidate = bytearray(raw)
    for k in range(d + 1):
        off = 4 * (8 * (d + 1) + k)
        value = f32(.75 * struct.unpack_from("<f", raw, off)[0])
        struct.pack_into("<f", candidate, off, value + (f32(.225) if k == d else 0.))
    if sha(candidate) != child:
        raise ValueError("candidate")
    changed = h.copy()
    changed.update(candidate)
    return dict(size=tag, width=d, prefix_bytes=prefix, prefix_sha256=h.hexdigest(),
                head_bytes=n, head=head, child=child, whole=expected, changed=changed.hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    parent = args.weights.resolve(strict=True)
    if sha(binary.read_bytes()) != args.sha256:
        raise ValueError("unexpected executable")
    refs = [references(parent, tag) for tag in INFO]
    with tempfile.TemporaryDirectory() as cwd:
        result = subprocess.run([str(binary), str(parent)], env={"HOME": cwd, "TMPDIR": cwd},
                                cwd=cwd, timeout=90, input=json.dumps(refs).encode(),
                                check=True, stdout=subprocess.PIPE)
    print(json.dumps(dict(binary_sha256=args.sha256, references=refs, exit=result.returncode,
                          rows=json.loads(result.stdout)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
