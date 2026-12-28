"""Offline packer for approved stable HCSN checkpoint directories.

A directory is published under a previously unused name only after every
source NPY frame agrees with the pinned manifest. Requires one local writer.
"""
import argparse
from hashlib import sha256
from itertools import groupby
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.hcsn.foundation_20261227.artifacts import read_manifest

MAX_PACK = 64 << 20


def chunks(length, width):
    return (length + width - 1) // width


def partition(frames, width):
    """Minimize (piece count, pack count) for one ordered owner run."""
    best = [(0, 0, 0)]
    for end in range(1, len(frames) + 1):
        options = []
        size = 0
        for start in reversed(range(end)):
            size += frames[start]["file_bytes"]
            if size > MAX_PACK:
                break
            pieces, packs, _ = best[start]
            options.append((pieces + chunks(size, width), packs + 1, start))
        best.append(min(options))
    order = []
    end = len(frames)
    while end:
        start = best[end][2]
        order.append(frames[start:end])
        end = start
    return order[::-1]


def plan(manifest, width):
    if not (1 << 14 <= width <= 1 << 22) or width & (width - 1):
        raise ValueError("expected power of two width from 16 KiB to 4 MiB")
    runs = groupby(manifest["tensors"], key=lambda tensor: tensor["owner"])
    packs = []
    for _, run in runs:
        frames = [frame for tensor in run for frame in tensor["chunks"]]
        if len(frames) > 4096:
            raise ValueError("research planner limited to 4096 frames per run")
        packs.extend(partition(frames, width))
        if len(packs) > 255:
            raise ValueError("model file budget including manifest")
    return packs


def pack(directory, destination, pin, width):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    manifest = read_manifest(directory)
    raw = (directory / "manifest.json").read_bytes()
    if manifest != json.loads(raw) or sha256(raw).hexdigest() != pin:
        raise ValueError("manifest identity")
    packs = plan(manifest, width)
    lengths = [[c["file_bytes"] for c in pack] for pack in packs]
    total = sum(map(sum, lengths))
    if total != manifest["counts"]["physical_bytes"]:
        raise ValueError("physical length")
    pieces = chunks(len(raw), width) + sum(chunks(sum(row), width) for row in lengths)
    if pieces > 4096:
        raise ValueError("model-only piece budget")
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "model"
        staged.mkdir()
        (staged / "manifest.json").write_bytes(raw)
        for i, group in enumerate(packs):
            with (staged / f"pack_{i:08}.bin").open("xb") as out:
                for frame in group:
                    name = directory / frame["file"]
                    if name.is_symlink() or not name.is_file():
                        raise ValueError("expected immutable regular file")
                    digest = sha256()
                    left = frame["file_bytes"]
                    with name.open("rb") as src:
                        while left:
                            data = src.read(min(left, 1 << 20))
                            if not data:
                                raise ValueError("incomplete frame")
                            out.write(data)
                            digest.update(data)
                            left -= len(data)
                        if src.read(1) or digest.hexdigest() != frame["sha256"]:
                            raise ValueError("frame identity")
                if out.tell() != sum(lengths[i]):
                    raise ValueError("pack length")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        os.rename(staged, destination)
    return dict(manifest=pin, width=width, model_pieces=pieces,
                model_files=len(packs)+1, payload=total, lengths=lengths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("manifest_sha256")
    parser.add_argument("width", type=int)
    args = parser.parse_args()
    receipt = pack(args.source, args.destination, args.manifest_sha256, args.width)
    print(json.dumps(receipt, separators=(",", ":")))


if __name__ == "__main__":
    main()
