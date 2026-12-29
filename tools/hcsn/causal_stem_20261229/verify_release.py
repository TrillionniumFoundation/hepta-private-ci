"""Verify a frozen causal-stem package with a trusted copy of this script.

Producer, once in a clean final folder: python -I -B verify_release.py --seal
Reader: python -I -B verify_release.py --sha256 EXTERNAL_SHA256 [--expand] [--self-test]

Obtain the digest *independently* from a trusted publisher. Sealing a local
directory only inventories it. This checks byte identity and consistency of
saved evidence, not authorship, past execution or production authorization.
No model code is imported. --expand independently regenerates the F32 tensor
stream from the supplied codebook, one array at a time, without running HIA.
Keep the package immutable while checking it. Logs and caches are excluded.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re

import numpy as np


SIZES = {"compact": (6, 192), "0.1B": (24, 1024), "0.5B": (30, 2048), "1B": (38, 2560)}
SCHEMA = "hepta.causal-stem.release.1"
INDEX = "RELEASE.json"
SUFFIXES = {".py", ".hepta", ".md", ".json", ".jsonl", ".npz", ".sha256"}
SOURCES = ("stem.py", "program.py", "protected.py", "native.py", "run.py",
           "q24_renewal.hepta", "panel.json", "commit_trial/commits.json")
CELLS = ("M0A0", "M0A1", "M1A0", "M1A1")
HEX = re.compile("[0-9a-f]{64}")


def require(ok, name):
    if not ok:
        raise ValueError(name)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def parse(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(pairs) == len(obj), "duplicate JSON field")
        return obj

    def reject(_):
        raise ValueError("nonfinite JSON value")

    return json.loads(data, object_pairs_hook=unique, parse_constant=reject)


def path_ok(path):
    return (0 < len(path) <= 240 and
            all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,126}", p)
                for p in path.split("/")))


def snapshot(root):
    files = {}
    total = 0
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        name = rel.as_posix()
        require(not p.is_symlink(), "symlink: " + name)
        if p.is_dir() or p.suffix not in SUFFIXES or name == INDEX:
            continue
        require(path_ok(name) and p.is_file(), "invalid package path: " + name)
        size = p.stat().st_size
        total += size
        require(size <= 16 << 20 and total <= 128 << 20 and len(files) < 2048, "inventory limit")
        data = p.read_bytes()
        require(len(data) == size, "size changed: " + name)
        files[name] = data
    return files


def inventory(files):
    return {"schema": SCHEMA, "files": {k: [len(v), sha(v)] for k, v in files.items()}}


def bind(blob, expected, files):
    require(HEX.fullmatch(expected) and sha(blob) == expected, "external manifest digest")
    obj = parse(blob)
    require(obj == inventory(files), "changed, missing or extra release files")
    return obj["files"]


def tensor_digest(a):
    return sha(np.ascontiguousarray(a, dtype="<f4").tobytes())


def arrays(data):
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        require(len(archive.files) == len(set(archive.files)), "duplicate NPZ entry")
        return {k: archive[k] for k in archive.files}


def profile(w, size, d):
    require(set(w) == {"book", "head", "gain", "version", "preset"}, "weight fields")
    for key, dtype, value in (("version", "<i8", 1), ("preset", f"<U{len(size)}", size),
                              ("gain", "<f4", .25)):
        a = w[key]
        require(a.shape == () and a.dtype.str == dtype and a.item() == value, key)
    for key, shape in (("book", (4*d+1,)), ("head", (28, d+1))):
        a = w[key]
        require(a.shape == shape and a.dtype.str == "<f4" and np.isfinite(a).all(), key)


def layout(layers, d):
    yield "input", [d, 32]
    for layer in range(layers):
        for site in range(4):
            yield f"block.{layer}.{site}.W", [d, d]
            yield f"block.{layer}.{site}.bias", [d]
    yield "head", [28, d+1]


def expand(w, layers, d):
    # Independent index arithmetic in place of np.roll.
    row = np.arange(d)
    ix = np.outer(2*row+1, row) % (4*d)
    ix[:, 0] = 4*d
    basis = w["book"][ix]
    sign = np.where((73*row + 17*row*row) % 199 < 99, 1, -1).astype("<f4")
    yield (basis[:, :32]*sign[:, None])*np.float32(math.sqrt(d)/4)
    for layer in range(layers):
        position = ((row + 37*layer) % d + .5)/d
        for site in range(4):
            s = layer*4 + site + 1
            src = basis.T if site == 3 else basis
            a = src[np.ix_((row-17*s-1) % d, (row-31*s-3) % d)]
            a *= sign[(row-13*s) % d, None]
            a *= sign[None, (row+7*s) % d]
            a *= (.25, .125, .25, 1.)[site]
            yield a
            if site == 1:
                yield (4*position - 2.5).astype("<f4")
            elif site == 2:
                yield (.25 - .5*position).astype("<f4")
            else:
                yield np.zeros(d, "<f4")
    yield w["head"]


def check_fields(w, build, field, layers, d, full):
    count = 32*d + (4*layers*d + 28)*(d+1)
    require(build["weights"] == field["weights"] == count and
            build["bytes"] == field["bytes"] == 4*count and
            build["expanded_sha256"] == field["sha256"] and HEX.fullmatch(field["sha256"]),
            "expanded identity")
    for entry, (name, shape) in zip(field["tensors"], layout(layers, d), strict=True):
        require(entry[:3] == [name, shape, math.prod(shape)] and
                len(entry) == 4 and HEX.fullmatch(entry[-1]), "tensor identity: " + name)
    require(tensor_digest(w["head"]) == field["tensors"][-1][-1], "stored head")
    if full:
        stream = hashlib.sha256()
        for entry, a in zip(field["tensors"], expand(w, layers, d), strict=True):
            raw = memoryview(np.ascontiguousarray(a, dtype="<f4")).cast("B")
            require(list(a.shape) == entry[1] and sha(raw) == entry[3], "expansion: " + entry[0])
            stream.update(raw)
        require(stream.hexdigest() == field["sha256"], "expanded stream")


def check_edits(head, data, doc):
    old = arrays(data("act_heads.npz"))
    local = doc("locality.json")
    new = arrays(data("constrained_heads.npz"))
    constrained = doc("constrained.json")
    require(set(old) == {"M0", "M1", *CELLS} and
            set(new) == {k+"_"+c for k in ("transfer", "repaired") for c in CELLS},
            "ACT patch inventory")
    for a in (*old.values(), *new.values()):
        require(a.shape == head.shape and a.dtype.str == "<f4" and np.isfinite(a).all(),
                "ACT tensor")
    require(np.array_equal(old["M0"], head) and tensor_digest(head) == local["parent"], "ACT parent")
    for cell in CELLS:
        require(tensor_digest(old[cell]) == local["g2"][cell]["sha256"], "ACT second generation")
        for kind in ("repaired", "transfer"):
            a = new[kind+"_"+cell]
            record = constrained[kind][cell]
            require(tensor_digest(a) == record["sha256"], "ACT constrained")
            diff = float(np.linalg.norm(a.astype("d") - old[cell[:2]]))
            require(diff <= 1 and (record["admitted"] or diff == 0), "ACT radius or rejection")


def verify(files, index, full):
    required = {*SOURCES, "verify_release.py", "locality.py", "constrained.py",
                "commit_trial/encoder.py", "commit_trial/PROTOCOL.md", "protocol.md"}
    require(required <= files.keys(), "missing release source or protocol")
    result = {}
    for name, (layers, d) in SIZES.items():
        prefix = "results/" + name + "/"

        def data(path):
            return files[prefix + path]

        def doc(path):
            return parse(data(path))

        ledger = doc("receipt.json")
        require(ledger["name"] == name and ledger["status"] == "measured" and
                ledger["device"] == "cpu" and ledger["gpu"] is False and
                ledger["backprop_steps"] == ledger["optimizer_steps"] == 0, "execution ledger")
        require(ledger["files"] == {Path(k).name: index[k][1] for k in SOURCES} and
                ledger["native"]["source_sha256"] == index["q24_renewal.hepta"][1], "source ledger")
        for stage in ("build", "controlled", "intent", "panel"):
            require(doc(stage + ".json") == ledger[stage], "stage ledger: " + stage)
        for file in ("simulation.npz", "intent.npz", "panel.npz"):
            require(len(data(file)) > 0, "missing output: " + file)
        build = ledger["build"]
        require(index[prefix+"weights.npz"] == [build["blob_bytes"], build["blob_sha256"]],
                "weight file ledger")
        w = arrays(data("weights.npz"))
        profile(w, name, d)
        check_fields(w, build, doc("manifest.json"), layers, d, full)
        check_edits(w["head"][20:24], data, doc)
        result[name] = build["weights"]
    return result


def negative_tests(blob, expected, files):
    changed = dict(files)
    changed["panel.json"] += b" "
    bad = arrays(files["results/compact/weights.npz"])
    bad["gain"] = np.array(.5, "<f4")
    for fn, args in ((bind, (blob+b" ", expected, files)), (bind, (blob, expected, changed)),
                     (profile, (bad, "compact", 192))):
        try:
            fn(*args)
        except ValueError:
            continue
        raise AssertionError("tamper case accepted")
    require(not path_ok("../results") and not path_ok("x"*241), "unsafe path accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seal", action="store_true")
    mode.add_argument("--sha256")
    parser.add_argument("--expand", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    path = args.root / INDEX
    require(not args.root.is_symlink() and not path.is_symlink(), "symlink root or index")
    if not args.seal:
        require(path.is_file() and path.stat().st_size <= 1 << 20, "release manifest")
        blob = path.read_bytes()
        require(sha(blob) == args.sha256, "external manifest digest")
    files = snapshot(args.root)
    if args.seal:
        blob = (json.dumps(inventory(files), sort_keys=True, indent=2) + "\n").encode()
    expected = sha(blob) if args.seal else args.sha256
    index = bind(blob, expected, files)
    sizes = verify(files, index, args.expand)
    if args.self_test:
        negative_tests(blob, expected, files)
    if args.seal:
        with path.open("xb") as handle:
            handle.write(blob)
    print(json.dumps(dict(action="sealed" if args.seal else "verified", sha256=expected,
                          files=len(index), weights=sizes, expanded=args.expand,
                          negative_tests=args.self_test), sort_keys=True))


if __name__ == "__main__":
    main()
