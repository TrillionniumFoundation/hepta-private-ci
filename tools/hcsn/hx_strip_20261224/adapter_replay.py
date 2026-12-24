"""Reversible SHD adapter edit. This path is limited to the single fixed 20x21 tensor."""

import argparse
from base64 import b64decode
import json
from pathlib import Path
import struct

import numpy as np
from score_adapter import KEY, digest, encode, patch, weights, sequential

HERE = Path(__file__).resolve().parent


def change(blob, recipe, reverse=False):
    names = ["expected_sha256", "target"]
    prior, after = (
        ("replacement_hex", "expected_hex") if reverse else ("expected_hex", "replacement_hex")
    )
    if reverse:
        names.reverse()
    if digest(blob) != recipe[names[0]] or recipe["tensor_name"] != KEY:
        raise ValueError("wrong adapter")
    n = struct.unpack("<Q", blob[:8])[0]
    if n + 8 + 20 * 21 * 4 != len(blob):
        raise ValueError("wrong length")
    header = json.loads(blob[8 : 8 + n])
    if header != {KEY: {"dtype": "F32", "shape": [20, 21], "data_offsets": [0, 1680]}}:
        raise ValueError("expected the single score adapter")
    result = bytearray(blob)
    last = -1
    for op in recipe["edits"]:
        i = op["index"]
        if type(i) != int or not last < i < 420:
            raise ValueError("bad change order")
        last = i
        start = n + 8 + 4 * i
        if blob[start : start + 4].hex() != op[prior]:
            raise ValueError("wrong old word")
        word = bytes.fromhex(op[after])
        if len(word) != 4 or not np.isfinite(struct.unpack("<f", word)[0]):
            raise ValueError("invalid float32")
        result[start : start + 4] = word
    if digest(result) != recipe[names[1]]:
        raise ValueError("incorrect target")
    return bytes(result)


def replay(out, rows=None):
    import safetensors
    from safetensors.torch import load_file

    recipe = patch()
    src = b64decode(recipe["source"], validate=True)
    dst = change(src, recipe)
    back = change(dst, recipe, True)
    assert src == back
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = dict(version=safetensors.__version__, edits=len(recipe["edits"]), files={})
    records = json.loads((HERE / "score_adapter.json").read_bytes())
    for i, (name, buf) in enumerate(
        zip(("base", "edit", "restore"), (src, dst, back), strict=True)
    ):
        file = out / (name + ".safetensors")
        with file.open("xb") as f:
            f.write(buf)
        M = load_file(file)[KEY].numpy()
        assert encode(M) == buf and np.array_equal(M, weights()[i % 2])
        entry = dict(sha256=digest(buf), size=len(buf))
        if rows is not None:
            shards = []
            for j, part in enumerate(records["parts"]):
                packet = b64decode((rows / f"x{j}").read_bytes().strip(), validate=True)
                assert digest(packet) == part["x"]
                x = np.frombuffer(packet, dtype="<f4").reshape(part["count"], 21)
                scores = sequential(x, M)
                if i == 1:
                    assert digest(scores.tobytes()) == part["y"]
                shards.append(scores)
            full = np.concatenate(shards)
            ref = records["new" if i == 1 else "old"]
            assert digest(full.tobytes()) == ref["scores"]
            assert digest(full.argmax(1).astype("u1").tobytes()) == ref["pred"]
            entry.update(ref)
        info["files"][name] = entry
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--rows", type=Path)
    a = p.parse_args()
    print(json.dumps(replay(a.out, a.rows), allow_nan=False, separators=(",", ":")))
