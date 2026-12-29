"""Offline exact F32 head edit, disk restore and independent projection checks."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import struct
import sys
import tempfile

import numpy as np


HERE = Path(__file__).resolve().parent
WEIGHTS = HERE.with_name("causal_safetensors_20261229")
STEM = HERE.with_name("causal_stem_20261229")
NAME = "hepta.cell.head"
ROW = 24
LIMIT = 400_000
BASE = "0000803d"
HALF = "0000003d"
PROBE = "8d48389df7361a1fa13adaadf8d7b92a76af43fe84eb5f104a35e8650eda8f2b"
PIN = {
    "0.1B": (1026, "36d47e7737b60562afb31223669d6d33521b7887f9da84ed40ca41cd3e5e0e14",
             "7a128884da998bdef91a6265840a4c6e9f6f71a93dd95ecd1e82895c6a846565",
             "41a03b8bef369ba16e43e6dad44727caeef4a1c9032c6af6cbe34ba7c789b58c"),
    "0.5B": (2050, "9ebf2514a9d23d234952c569b75d9e3e16a020eef876fe0b8f20aa5e1dffe7ee",
             "33b7f575be9e41b599269974303e248ff82506a494051bf0e89e16d51b1c4723",
             "9608726242d8ed2666b0bb22767d1b50e2ca80a7b7502e21bf3a11715437fb32"),
    "1B": (2562, "2f3e28d104bcda710cb58b63276eb107c57343e0cae6a6ebbfcfffaf5368517d",
           "e900f4a951b61c530ed096d8ec293e8d6c69f098cec3980f8808fedebbb44f20",
           "a70b49f54a0c117c788e6109436ec5736b17eccb4a3e4fcd4e16a0aa18c94304"),
}


def check(ok, what):
    if not ok:
        raise ValueError(what)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, digest):
    raw = path.read_bytes()
    check(sha(raw) == digest, path.name)
    return raw


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def upstream(root, tmp):
    """Stage only the reviewed public files under their original names."""
    meta = json.loads(pinned(HERE/"SOURCE.json",
        "13366ade77b4fcb5037a16d2f4d2396a8edd219b6376a22c9a515610a74ae6b7"))
    for name, digest in meta["blobs"].items():
        if not (name.endswith(".py") or name.endswith("weight_forward.rs")):
            continue
        raw = (root / name).read_bytes()
        check(hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == digest, name)
        if name.endswith(".rs"):
            kernel = b"".join(raw.splitlines(keepends=True)[125:189])
            check((HERE/"probe.rs").read_bytes().count(kernel) == 1, "upstream F32 arithmetic")
            continue
        local = tmp / Path(name).name
        with local.open("xb") as f:
            f.write(raw)
    module("_runtime_fixture", tmp/"__init__.py")
    module("_runtime_fixture.errors", tmp/"errors.py")
    policy = module("_runtime_fixture.artifacts", tmp/"artifacts.py").PathPolicy
    return module("_runtime_numpy", tmp/"st_numpy.py"), policy([str(WEIGHTS/"results")], str(tmp))


def unique(pairs):
    check(len(dict(pairs)) == len(pairs), "duplicate name")
    return dict(pairs)


def tensor(raw, cols):
    # Only this known, dense, little-endian, single-tensor file profile is accepted.
    check(8 < len(raw) <= LIMIT, "size")
    n = struct.unpack_from("<Q", raw)[0]
    check(n <= 4096 and n % 8 == 0 and raw[8:9] == b"{", "header size")
    offset = 8+n
    check(len(raw) == offset + 28*cols*4, "extent")
    h = json.loads(raw[8:offset], object_pairs_hook=unique)
    check(isinstance(h, dict) and list(h) == [NAME], "tensor name")
    d = h[NAME]
    check(isinstance(d, dict) and set(d) == {"dtype", "shape", "data_offsets"}, "descriptor")
    check(d["dtype"] == "F32" and d["shape"] == [28, cols]
          and d["data_offsets"] == [0, len(raw)-offset], "F32 layout")
    check(all(type(i) is int for i in d["shape"] + d["data_offsets"]), "integer extent")
    w = np.frombuffer(raw, dtype="<f4", offset=offset).reshape(28, cols)
    check(np.isfinite(w).all(), "non-finite")
    return offset, w


def exact(raw, cols, pin, expected, replacement, index):
    check(sha(raw) == pin, "full-file identity")
    start, weights = tensor(raw, cols)
    check(type(index) is int and index == (ROW+1)*cols-1, "unregistered word")
    check((expected, replacement) in ((BASE, HALF), (HALF, BASE), (BASE, BASE)), "word pair")
    off = start + 4*index
    check(raw[off:off+4].hex() == expected, "old word")
    next_raw = raw[:off] + bytes.fromhex(replacement) + raw[off+4:]
    _, updated = tensor(next_raw, cols)
    check(updated[:, :-1].tobytes() == weights[:, :-1].tobytes(), "original head")
    return next_raw


def physical(path, expected, cols, policy):
    check(not path.is_symlink() and path.is_file() and path.stat().st_size <= LIMIT, "file")
    if policy:
        check(policy[1].bound(path, expected, max_bytes=LIMIT) == path, "PathPolicy.bound")
    raw = pinned(path, expected)
    off, w = tensor(raw, cols)
    if policy:
        io = policy[0]
        check(io.read_header(path)[1] == off, "read_header")
        typ, other = io.load(path)[NAME]
        check(typ == "F32" and other.shape == w.shape and other.tobytes() == w.tobytes(), "load")
    return raw, off, w


def save_and_read(path, raw, cols, expected, policy):
    check(not path.exists() and not path.is_symlink(), "exclusive destination")
    _, weights = tensor(raw, cols)
    if policy:
        policy[0].save(path, {NAME: ("F32", weights)})
    else:
        with path.open("xb") as f:
            f.write(raw)
    with path.open("rb") as f:
        os.fsync(f.fileno())
    actual, _, w = physical(path, expected, cols, policy)
    check(actual == raw, "saved bytes")
    return actual, w


def negatives(raw, off, cols, index):
    pin = sha(raw)
    tests = [
        lambda: exact(raw, cols, "0"*64, BASE, HALF, index),
        lambda: exact(raw, cols, pin, HALF, BASE, index),
        lambda: exact(raw, cols, pin, BASE, HALF, index-1),
        lambda: exact(raw, cols, pin, BASE, "0000807f", index),
        lambda: tensor(raw[:-1], cols),
        lambda: tensor(raw+b"!", cols),
        lambda: tensor(raw.replace(b'"F32"', b'"I32"', 1), cols),
        lambda: tensor(raw.replace(b'"hepta.cell.head"', b'"hepta.cell.fake"', 1), cols),
        lambda: tensor(raw[:off] + bytes.fromhex("0000c07f") + raw[off+4:], cols),
        lambda: tensor(raw, cols+1),
    ]
    for case in tests:
        try:
            case()
        except ValueError:
            continue
        raise AssertionError("negative test accepted")
    return len(tests)


def inputs(cols, stem, size, weight_digest):
    # Same twelve deterministic linear probes as the Rust fixture.
    x = np.zeros((64, cols), dtype="<f4")
    for n in range(12):
        if n >= 4:
            x[n, :-2] = ((np.arange(cols-2)*13+n*17)%127-63)/128.
            x[n, -2] = 1
        x[n, -1] = (1., .5, 0., .375)[n%4]
    # Thirteen independent actual recurrent sequences, each four frames long.
    events = np.random.default_rng(932170).integers(-128, 129, (13, 4, 32)).astype("<f4")/128
    events[:, :, 4:8] = np.maximum(abs(events[:, :, 4:8]), np.float32(1/128))
    events[:, :, 12:16] = abs(events[:, :, 12:16])
    events[:, :, 16:20] = events[:, :, 16:20] > 0
    events[:, :, 24:] = abs(events[:, :, 24:])
    events[0] = json.loads(pinned(WEIGHTS/"example.json",
        "a5ede2047765ae7a2a67553e428cd436bb8b9b5e502f0a366d0eaa40ae975e1e"))
    path = STEM/"results"/size/"weights.npz"
    pinned(path, weight_digest)
    model = stem.Stem.load(path)
    check(model.preset == size and model.d == cols-2, "model shape")
    h, state = model.run(events)
    x[12:, :-1] = h.reshape(52, cols-1)
    q = 1 << 24
    u = np.rint(events[:, :, [0, 8]].astype(np.float64)*q).astype(np.int64)
    x[12:, -1] = np.maximum(-u[:, :, 0]*u[:, :, 1], 0).reshape(-1).astype(np.float64)/(q*q)
    return x, model.head, model.predict(h).reshape(52, 28), sha(state.tobytes())


def sequential(w, x):
    # Distinct multiply then add, with a binary32 rounding after each. The
    # vectorized axes cover only independent input rows and output channels.
    rows, cols = x.shape
    check(0 < rows <= 64 and 0 < cols <= 4096 and w.shape == (28, cols), "dimensions")
    check(w.size <= 1_048_576 and rows*w.size <= 16_777_216 and rows*28 <= 16_384, "budget")
    check(np.isfinite(x).all() and x.dtype == w.dtype == np.float32, "input")
    out = np.zeros((rows, 28), dtype="<f4")
    for j in range(cols):
        out += x[:, j, None] * w[:, j]
    check(np.isfinite(out).all(), "overflow")
    return out


def run(size, stem, tmp, policy, words):
    cols, original, candidate, npz = PIN[size]
    source = WEIGHTS/"results"/size/"learn.safetensors"
    meta = json.loads((source.parent/"port.json").read_bytes())
    check(meta["sha256"] == original and meta["shape"] == [28, cols], "port registration")
    raw, off, weights = physical(source, original, cols, policy)
    index = (ROW+1)*cols-1
    where = off + 4*index
    check(exact(raw, cols, original, BASE, BASE, index) == raw, "no-op")
    edited = exact(raw, cols, original, BASE, HALF, index)
    changed = [i for i, (a,b) in enumerate(zip(raw, edited, strict=True)) if a != b]
    check(changed == [where+2], "changed bytes")
    on_disk, updated = save_and_read(tmp/(size+".edited"), edited, cols, candidate, policy)
    # Use the reloaded child as inverse input. Never copy back the source.
    inverse = exact(on_disk, cols, candidate, HALF, BASE, index)
    back, restored = save_and_read(tmp/(size+".restored"), inverse, cols, original, policy)
    check(raw == back and pinned(source, original) == raw, "restore")
    x, old, blas, state = inputs(cols, stem, size, npz)
    check(old.tobytes() == weights[:, :-1].tobytes(), "original NPZ head")
    check(np.flatnonzero(weights[:, -1]).tolist() == [ROW], "isolated extra column")
    base = sequential(weights, x)
    half = sequential(updated, x)
    redo = sequential(restored, x)
    check(base.tobytes() == redo.tobytes(), "bitwise restored outputs")
    equal = base.view("<u4") == half.view("<u4")
    check(equal[:, np.arange(28) != ROW].all(), "protected readouts")
    check(np.array_equal(~equal[:, ROW], x[:, -1] > 0), "activation mismatch")
    prefix = sequential(old, x[:, :-1])
    for output, gain in ((base, .0625), (half, .03125)):
        expected = prefix.copy()
        expected[:, ROW] += x[:, -1]*np.float32(gain)
        check(expected.tobytes() == output.tobytes(), "last column change")
    delta = half[:, ROW].astype(np.float64) - base[:, ROW]
    err = np.abs(delta + x[:, -1].astype(np.float64)/32)
    check(err.max() < 1e-6, "response tolerance")
    original_host = blas.copy()
    original_host[:, ROW] += x[12:, -1]*np.float32(.0625)
    ref = x.astype(np.float64) @ weights.astype(np.float64).T
    host_dist = abs(original_host.astype(np.float64)-base[12:])
    line = [str(cols)]
    for result in (base, half):
        line.extend(f"{word:08x}" for word in result[:12].view("<u4").ravel())
    words.update((" ".join(line)+"\n").encode("ascii"))
    return dict(shape=list(weights.shape), bytes=len(raw), original=original, edited=sha(on_disk),
                restored=sha(back), original_npz_sha256=npz, header_sha256=sha(raw[:off]),
                payload_sha256=sha(raw[off:]), edit_index=index, word_offset=where,
                old_le=BASE, new_le=HALF, changed_byte_offsets=changed, active=int((~equal[:, ROW]).sum()),
                protected_identical=int(equal[:, np.arange(28) != ROW].sum()), restored_identical=base.size,
                max_delta_error=float(err.max()), max_f32_vs_f64=float(abs(ref-base).max()),
                max_f32_vs_existing_blas=float(host_dist.max()),
                different_f32_vs_existing_blas=int(np.count_nonzero(host_dist)),
                input_f32_sha256=sha(x.tobytes()), stem_state_sha256=state,
                f32_output_sha256=[sha(z.tobytes()) for z in (base, half, redo)],
                negative_cases=negatives(raw, off, cols, index), macs_per_pass=x.shape[0]*weights.size)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--upstream", type=Path, help="Optional pinned hepta-runtime checkout")
    args = ap.parse_args()
    check(sys.byteorder == "little", "little-endian CPU required")
    pinned(STEM/"stem.py", "4b022b2287d34e19db6cb57604ebe4563e519f546c6a117ecd7b2c0e23de2239")
    stem = module("_frozen_stem", STEM/"stem.py")
    words = hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=HERE) as dirname:
        tmp = Path(dirname)
        policy = upstream(args.upstream, tmp) if args.upstream else None
        runs = {size: run(size, stem, tmp, policy, words) for size in PIN}
    check(words.hexdigest() == PROBE, "Rust fixture comparison target")
    print(json.dumps(dict(
        platform=[platform.system(), platform.machine()], numpy=np.__version__, mode="CPU",
        source_learn_files=3, separate_restored_files=3, independent_linear_rows_per_size=12,
        actual_stem_event_rows_per_size=52, mcp_invocations=0, runtime_publications=0,
        production_eligible=False, authority="DENY_ALL", upstream_python=bool(args.upstream),
        upstream_git_blobs_rechecked=5 if args.upstream else 0,
        retained_functions_identical=bool(args.upstream), rust_executed_by_this_program=False,
        rust_probe_expected_stdout_sha256=words.hexdigest(), results=runs,
        checksums={f:sha((HERE/f).read_bytes()) for f in
                   ("SOURCE.json", "verify.py", "probe.rs", "LICENSE-APACHE-2.0")}
    ), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
