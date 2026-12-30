"""Round-trip actual NPZ row patches through a small human-inspectable envelope.

Run as a module with --pack NEW_FILE --source EXISTING_DIRECTORY to wrap the
verified original files, or with --restore NEW_DIRECTORY for a cold readback.
"""
import argparse
import base64
import io
import json
from pathlib import Path
import zlib

import numpy as np

from .scale_replay import digest, require
from .scale_visit import SCALES

HERE = Path(__file__).resolve().parent
BUNDLE = HERE / "physical_rows.json"
REPORT = HERE / "physical_refresh_results.json"
FORMAT = "hepta.research.refresh-row-npz-zlib-base64.v1"


def pack(folder, dest, refs):
    records = {}
    for scale in SCALES:
        raw = (folder / (scale + "_refresh_rows.npz")).read_bytes()
        ref = refs[scale]
        require(digest(raw) == ref["archive_sha256"] and len(raw) == ref["patch_bytes"], "source")
        b64 = base64.b64encode(zlib.compress(raw, level=9)).decode("ascii")
        records[scale] = {
            "parent_sha256": ref["parent"], "child_sha256": ref["child"],
            "npz_sha256": digest(raw), "npz_bytes": len(raw),
            "base64": [b64[i:i + 4096] for i in range(0, len(b64), 4096)],
        }
    data = (json.dumps(dict(format=FORMAT, scales=records), indent=2) + "\n").encode("ascii")
    require(len(data) < 100_000 and max(map(len, data.splitlines())) < 8192, "envelope size")
    with dest.open("xb") as fp:
        fp.write(data)


def unpack(bundle, refs, dest=None, original=None):
    raw = bundle.read_bytes()
    require(len(raw) < 100_000 and max(map(len, raw.splitlines())) < 8192, "envelope size")
    info = json.loads(raw)
    require(info["format"] == FORMAT and set(info["scales"]) == set(SCALES), "identity")
    checked = {}
    arrays = {}
    for scale in SCALES:
        rec, ref = info["scales"][scale], refs[scale]
        require(rec["parent_sha256"] == ref["parent"] and rec["child_sha256"] == ref["child"],
                "model identity")
        size = rec["npz_bytes"]
        require(type(size) is int and 0 < size <= 3_000_000 and size == ref["patch_bytes"], "size")
        codec = zlib.decompressobj()
        buf = codec.decompress(base64.b64decode("".join(rec["base64"]), validate=True), size + 1)
        require(codec.eof and not codec.unused_data and not codec.unconsumed_tail, "zlib")
        require(len(buf) == size and digest(buf) == rec["npz_sha256"] == ref["archive_sha256"],
                "archive identity")
        cnt = slots = 0
        with np.load(io.BytesIO(buf), allow_pickle=False) as archive:
            for name in archive.files:
                a = archive[name]
                require(a.dtype == np.dtype("<f4") and np.isfinite(a).all(), "array")
                cnt += 1
                slots += a.size
        if original:
            require(buf == (original / (scale + "_refresh_rows.npz")).read_bytes(), "original")
        checked[scale] = dict(sha256=digest(buf), bytes=size, f32_arrays=cnt,
                              f32_scalars=slots, compared_original=bool(original))
        arrays[scale] = buf
    if dest:
        dest.mkdir(parents=True, exist_ok=False)
        for scale, buf in arrays.items():
            path = dest / (scale + "_refresh_rows.npz")
            with path.open("xb") as f:
                f.write(buf)
            require(path.read_bytes() == buf, "cold destination")
    return dict(bundle_sha256=digest(raw), bytes=len(raw),
                longest_line_bytes=max(map(len, raw.splitlines())),
                wrote_and_read_cold_directory=bool(dest), scales=checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--restore", type=Path)
    args = parser.parse_args()
    refs = json.loads(REPORT.read_bytes())["scales"]
    if args.pack:
        require(args.source is not None, "source needed")
        pack(args.source, args.pack, refs)
    output = unpack(args.pack or BUNDLE, refs, args.restore, args.source)
    output["reader_sha256"] = digest(Path(__file__).read_bytes())
    print(json.dumps(output, indent=2, allow_nan=False))
