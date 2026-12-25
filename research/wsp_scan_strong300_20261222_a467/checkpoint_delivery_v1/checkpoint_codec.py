"""Lossless float-word XOR transport, with original NPZ and full-model checks.

No numerical subtraction is used. Original arrays and their NPZ container are
reconstructed, then checked against the already frozen original identities.
"""
from pathlib import Path
import hashlib
import io
import json
import numpy as np


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(params):
    h = hashlib.sha256()
    for key in sorted(params):
        a = np.asarray(params[key])
        for item in (key.encode(), a.dtype.str.encode(),
                     ",".join(map(str, a.shape)).encode()):
            h.update(item)
            h.update(b"\0")
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def load_params(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: np.ascontiguousarray(z[k]) for k in z.files}


def encode(original_npz, sidecar, base, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    raw = Path(original_npz).read_bytes()
    if pin(raw) != sidecar["npz"]:
        raise ValueError("original NPZ does not match frozen record")
    if canonical(base) != sidecar["parent_sha256"]:
        raise ValueError("wrong original parent")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        order = z.files
        arrays = {k: np.ascontiguousarray(z[k]) for k in order}
    by_value = {e["values"]: e for e in sidecar["entries"]}
    records = []
    for i, key in enumerate(order):
        a = arrays[key]
        if a.dtype.kind not in "uf" or a.dtype.itemsize != 4:
            raise ValueError("only original F32 values and U32 indices")
        words = a.view(np.uint32)
        e = by_value.get(key)
        if e:
            p = base[e["name"]]
            if e["mode"] == "sparse":
                p = p.reshape(-1)[arrays[e["indices"]]]
            if p.shape != a.shape or p.dtype != a.dtype:
                raise ValueError("parent value layout")
            words = np.bitwise_xor(words, np.ascontiguousarray(p).view(np.uint32))
        planes = np.ascontiguousarray(words).view(np.uint8).reshape(-1, 4).T.copy().tobytes()
        filename = str(i) + ".bin"
        (output / filename).write_bytes(planes)
        records.append({"key": key, "dtype": a.dtype.str, "shape": list(a.shape),
                        "raw": pin(a.tobytes()), "planes": pin(planes),
                        "file": filename, "xor_parent": e is not None})
    rec = {"schema": "hepta.scan.lossless-word-transport.v1",
           "original_npz": pin(raw), "sidecar": sidecar, "arrays": records}
    (output / "CODEC.json").write_text(json.dumps(rec, sort_keys=True, indent=2) + "\n")
    decoded, child = decode(output, base)
    if decoded != raw:
        raise ValueError("original NPZ byte restoration differs")
    return {"original_npz": pin(raw), "child_sha256": canonical(child),
            "arrays": len(records), "original_npz_byte_equal": True,
            "changed": sidecar["changed"]}


def decode(folder, base):
    folder = Path(folder)
    rec = json.loads((folder / "CODEC.json").read_text())
    side = rec["sidecar"]
    if canonical(base) != side["parent_sha256"]:
        raise ValueError("wrong original parent")
    arrays = {}
    by_value = {e["values"]: e for e in side["entries"]}
    # Sparse indices must exist before reconstructing sparse parameter values.
    for item in sorted(rec["arrays"], key=lambda x: x["xor_parent"]):
        raw = (folder / item["file"]).read_bytes()
        if pin(raw) != item["planes"]:
            raise ValueError("damaged transport word bytes")
        if len(raw) % 4:
            raise ValueError("invalid word length")
        packed = np.frombuffer(raw, dtype=np.uint8).reshape(4, -1).T.copy()
        words = packed.reshape(-1).view(np.uint32).reshape(item["shape"])
        if item["xor_parent"]:
            e = by_value[item["key"]]
            p = base[e["name"]]
            if e["mode"] == "sparse":
                p = p.reshape(-1)[arrays[e["indices"]]]
            words = np.bitwise_xor(words, np.ascontiguousarray(p).view(np.uint32))
        a = np.ascontiguousarray(words.view(np.dtype(item["dtype"])))
        if a.shape != tuple(item["shape"]) or pin(a.tobytes()) != item["raw"]:
            raise ValueError("restored array bytes differ")
        arrays[item["key"]] = a
    child = {k: v.copy() for k, v in base.items()}
    for e in side["entries"]:
        if e["mode"] == "dense":
            child[e["name"]] = arrays[e["values"]].copy()
        elif e["mode"] == "sparse":
            idx = arrays[e["indices"]]
            if idx.dtype != np.uint32 or len(np.unique(idx)) != len(idx):
                raise ValueError("duplicate or wrong sparse indices")
            child[e["name"]].reshape(-1)[idx] = arrays[e["values"]]
        else:
            raise ValueError("unknown candidate mode")
    changed = sum(int(np.count_nonzero(child[k].view(np.uint32) != base[k].view(np.uint32)))
                  for k in base)
    if changed != side["changed"] or canonical(child) != side["child_sha256"]:
        raise ValueError("full restored model identity or changed count differs")
    out = io.BytesIO()
    np.savez_compressed(out, **{x["key"]: arrays[x["key"]] for x in rec["arrays"]})
    original = out.getvalue()
    if pin(original) != rec["original_npz"]:
        raise ValueError("NPZ writer differs; use recorded NumPy/zlib versions for original byte restoration")
    return original, child
