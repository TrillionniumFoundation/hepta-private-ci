"""Build the offline Chain example inventory without disclosing any weights.

Run from the parent reader directory with the repository root on PYTHONPATH.
The previous loose readback and index must be bound by the local test host.
"""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re

from pack_checkpoint import plan
from tools.hcsn.foundation_20261227.artifacts import read_manifest


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def item(directory, scale, width, readback, index):
    require(re.fullmatch(r"[a-zA-Z0-9_.-]{1,48}",scale), "fixture label")
    parts = readback.split()
    require(len(parts) == 11, "one native readback line")
    manifest, digest, flat = parts[:3]
    require(all(re.fullmatch(r"[a-f0-9]{64}", p) for p in parts[:3]), "readback digests")
    observed = list(map(int, parts[3:]))
    loaded = read_manifest(directory)
    raw = (directory / "manifest.json").read_bytes()
    require(sha256(raw).hexdigest() == manifest and json.loads(raw) == loaded, "manifest")
    with index.open("rb") as stream:
        data = stream.read((32 << 20)+1)
    require(0 < len(data) <= 32 << 20 and sha256(data).hexdigest() == digest, "binary index")
    tensors = loaded["tensors"]
    c = loaded["counts"]
    want = [len(tensors), c["chunks"], len({t["owner"] for t in tensors})]
    want += [c[k] for k in ["physical_bytes", "parameter_scalars", "buffer_scalars",
                            "nonzero_parameter_scalars", "nonzero_buffer_scalars"]]
    require(want == observed, "counts")
    packs = plan(loaded, width)
    frames = [[frame["file_bytes"] for frame in group] for group in packs]
    sizes = [len(raw)] + list(map(sum, frames))
    layout = "".join(" ".join(map(str, row)) + "\n" for row in frames)
    pieces = sum((n+width-1)//width for n in sizes)
    require(pieces+1 <= 4096, "complete version pieces")
    require(sum(sizes)+20 <= 5 << 30, "local test fixture's logical cache limit")
    for i,n in enumerate(sizes[1:]):
        file = directory / f"pack_{i:08}.bin"
        require(not file.is_symlink() and file.is_file() and file.stat().st_size == n, "pack size")
    return dict(env_bytes=20, flat_f32le=flat, frames=frames, index=digest, index_bytes=len(data),
                manifest=manifest, model_bytes=sizes, model_files=len(sizes), model_pieces=pieces,
                observed=observed, observed_bytes=sum(sizes), payload=c["physical_bytes"],
                plan_sha256=sha256(layout.encode()).hexdigest(), scale=scale, width=width)


def render(rows):
    table = {r["scale"]: r for r in rows}
    require(len(table) == len(rows) and len(rows)>0, "unique fixture labels")
    return json.dumps(table, sort_keys=True, separators=(",",":")) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = [item(Path(p["packed"]), p["label"], p["width"],
                 Path(p["readback"]).read_text(), Path(p["index"]))
            for p in json.loads(args.spec.read_bytes())]
    with args.output.open("x") as out:
        out.write(render(rows))


if __name__ == "__main__":
    main()
