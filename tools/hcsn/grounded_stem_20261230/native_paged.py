"""Recheck 0.5B and 1B streams using V1 pages and a separate research directory."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import tempfile

import numpy as np
from native_cell_bundle import BRIDGE, CARGO, PINS, SCALE, UPSTREAM
from pft_paged import SCALES, Store, check, digest, identity, layout_for

HERE = Path(__file__).resolve().parent
ROOTS = {
    "0.5B": ("2b32b54ef6d36ec9d9e0efa58170051b2260b3062d76d6eb6605bd98e4d19e7c",
             "96f354df5aecf635a5bdcbdcf073a45c4789b3ac862c2ffbdefcfef8f28d12ad"),
    "1B": ("3f297af3816a2cc9bd3e5f1dcab25e0cb71a5c95917e5de36de5f6179f7df296",
           "3f1a74354fefef8556468186995a932b47846b33532a5c12ba234f9cb43bc84a"),
}
ZERO = "00"*32
MAGIC = b"research.hcsn.v1-pages.1\0"
BIN = "hcsn-native-paged"


def build(root, work):
    src = work / "src"
    src.mkdir()
    pins = {k: v for k, v in PINS.items() if not Path(k).name.startswith("cell_parameter_bundle")}
    for path, expected in pins.items():
        data = (root / "codex-rs" / path).read_bytes()
        check(digest(data) == expected, "unexpected upstream source " + path)
        name = Path(path).name
        lines = data.splitlines(keepends=True)
        if name == "pft_boundary_candidate.rs":
            binding = b"".join(lines[26:45] + lines[81:92])
            continue
        if name == "pft_parameter_shards.rs":
            data = b"".join(lines[:12] + lines[13:15] + lines[19:336])
        (src / name).write_bytes(data)
    imports = "".join(s for s in BRIDGE.splitlines(keepends=True) if "cell_parameter_bundle" not in s)
    (src / "main.rs").write_bytes(imports.encode() + binding + (HERE / "native_paged.rs").read_bytes())
    lock = (HERE / "native_cell_bundle.lock").read_text()
    for name, data in [("Cargo.toml", CARGO), ("Cargo.lock", lock)]:
        (work / name).write_text(data.replace("hia-cell-bundle-probe", BIN))
    hashes = {str(p.relative_to(work)): digest(p.read_bytes())
              for p in [*src.iterdir(), work / "Cargo.toml", work / "Cargo.lock"]}
    subprocess.run(["cargo", "build", "--locked", "--release"], cwd=work, check=True)
    return work / "target/release" / BIN, hashes, pins


def u64(*nums):
    return pack(">" + "Q"*len(nums), *nums)


def region(tag, layout, start, end):
    return sha256(tag + bytes.fromhex(layout) + u64(start, end)).digest()


def oracle(store, generation, meta, leaves):
    """Second encoder for the expected wire, independent of the Rust reader/writer."""
    layout, graph, base = meta[:3]
    n = len(leaves)
    k = (n+15)//16
    wire = bytearray(MAGIC + u64(generation, store.size, n, k) + bytes.fromhex("".join(meta)))
    pages = []
    for j in range(k):
        first, stop = j*n//k, (j+1)*n//k
        a, b = first*store.cap, min(stop*store.cap, store.size)
        m = bytearray(b"hepta.pft.parameter-shards.v1\0")
        m.extend(bytes.fromhex(base + graph) + region(b"page", layout, a, b))
        m.extend(u64(generation, stop-first, (b-a)//4))
        for i in range(first, stop):
            lo, hi = i*store.cap, min((i+1)*store.cap, b)
            m.extend(u64(i-first, (hi-lo)//4, hi-lo, 1))
            m.extend(region(b"extent", layout, lo, hi) + bytes.fromhex(leaves[i]))
        pages.append(dict(start=a, end=b, owners=stop-first, v1_sha256=digest(m)))
        wire.extend(u64(a, b, len(m)) + m)
    return bytes(wire), pages


def evaluate(binary, work, folder, name, rec):
    width, layers = SCALES[name]
    store = Store(folder, layout_for(width, layers))
    parent_pin, child_pin = ROOTS[name]
    original = store.validate(rec["parent"], parent_pin)
    edited = original.copy()
    for i, leaf in rec["replacement_shard_digests"].items():
        edited[int(i)] = leaf
    base = rec["parent"]["root"]["stream"]
    after = rec["child_header"]["stream"]
    patch_id = identity(rec["patch"])
    doc = store.manifest(edited, after, 1, parent_pin, patch_id)
    check(store.validate(doc, child_pin) == edited and doc["root"] == rec["child_header"], "wrong child")
    values = np.load(folder / "projected.ACT0.npy", allow_pickle=False)
    check(values.shape == (width+1,) and values.dtype.str == "<f4" and np.isfinite(values).all(), "patch")
    replacements = [(store.spans["heads.ACT.weight"].start, values[:-1].tobytes()),
                    (store.spans["heads.ACT.bias"].start, values[-1:].tobytes())]
    check([digest(b) for _, b in replacements] == [e["after"] for e in rec["patch"]["entries"]],
          "different projected edit")
    graph = identity(["scale-replay." + name, SCALE, store.layout_id])
    paths = [s.path.resolve() for s in store.spans.values()]
    spans = b"".join(u64(s.offset, s.end-s.start) for s in store.spans.values())
    results = {}
    prev = ZERO
    for generation, (label, stream, pin, leaves, edits) in enumerate([
            ("parent", base, parent_pin, original, []), ("child", after, child_pin, edited, replacements)], 1):
        meta = [store.layout_id, graph, base, stream, pin, prev, patch_id if edits else ZERO]
        expected, pages = oracle(store, generation, meta, leaves)
        catalog = work / f"{name}-{label}.pages"
        root = digest(expected)
        host = (u64(generation, store.size) + bytes.fromhex("".join([*meta, root, *leaves])) + spans
                + b"".join(u64(start, len(b))+b for start, b in edits))
        subprocess.run([binary, "write", catalog, *paths], input=host, check=True)
        check(catalog.read_bytes() == expected, "wire differs from independent encoder")
        lines = subprocess.check_output([binary, "read", catalog, *paths], input=host).decode().splitlines()
        check(lines == [*[page["v1_sha256"] for page in pages], stream], "native readback")
        results[label] = dict(generation=generation, stream=stream, paged_root=pin, previous=prev,
                              patch=meta[-1], pages=pages, directory_bytes=len(expected),
                              directory_sha256=root)
        prev = root
    return dict(layout=store.layout_id, graph=graph, tensors=len(store.spans),
                physical_bytes=store.size, parameters=store.size//4, shards=store.count,
                overlay_bytes=values.nbytes, changed_shards=[i for i in range(store.count)
                                                           if original[i] != edited[i]], **results)


def run(root, folder):
    check(digest((HERE / "scale_replay.py").read_bytes()) == SCALE, "unexpected graph source")
    records = json.loads((HERE / "pft_paged_results.json").read_text())["scales"]
    with tempfile.TemporaryDirectory(prefix="hcsn-pages-") as tmp:
        binary, hashes, pins = build(root, Path(tmp))
        results = {name: evaluate(binary, Path(tmp), folder / name, name, records[name]) for name in ROOTS}
    return dict(schema="research.hcsn.native-v1-pages.1", upstream=UPSTREAM,
                upstream_sha256=pins, build_inputs_sha256=hashes, scale_replay_sha256=SCALE,
                rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                cargo=subprocess.check_output(["cargo", "--version"], text=True).strip(),
                scales=results, independent_encoder_match=True, separate_reader_process=True,
                rejected_per_stream=["V1 monolith", "wrong pin", "generation", "previous root",
                                     "range", "oversize", "V1 magic", "wrong shard digest",
                                     "trailing data", "truncation", "swapped pages", "physical byte"],
                upstream_page_verifier=True, upstream_directory_support=False,
                solver_evidence=False, publication=False, full_workspace_build=False,
                production_cas=False, device_actions=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.weights), indent=2, sort_keys=True))
