"""Check 0.1B parent and edited physical bytes against pinned Hepta contracts."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from pft_paged import Store, check, digest, identity, layout_for

HERE = Path(__file__).resolve().parent
UPSTREAM = "cd79f5edd17f6e50c24c00702c6d1b12644d28ad"
PINS = {
    "hepta-types/src/digest.rs": "76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
    "hepta-types/src/identity.rs": "b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d",
    "hepta-types/src/bounded.rs": "5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9",
    "hepta-learning-artifacts/src/cell_parameter_bundle.rs": "93295c21e57917b0ca7e39ec2e352b5f1085d19d643dc10049813dca0491cacd",
    "hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs": "00307d1ea8f3a4b524e80cdb602f4c171c6d54591056b1e3f7d78b02a699e6c3",
    "hepta-learning-artifacts/src/pft_parameter_shards.rs": "49f0d5cf9919d5830a18774f840697eb1399f7200d4b655663f3fa9bd9ecf2d0",
    "hepta-learning-artifacts/src/pft_boundary_candidate.rs": "fe4fc56c8ae49c030440fe2cd36b42ac1eda1bda9bedb1eb8e1d52bdf1530945"
}
PARENT = "95e371108a1fbb1cb45fe461ec81906d35f03cd3d65eafe19d61939a8f489288"
CHILD = "99173e71b3d59492a554ea31f9fbb097e4da98638270c8960b893c06f930121e"
SCALE = "8c424bc54ae377ebf4172a567e136999f18300837d1568d3d890dcbcd53f156f"
CARGO = """[package]
name = "hia-cell-bundle-probe"
edition = "2024"
version = "0.1.0"

[dependencies]
sha2 = "=0.10.9"
"""
BRIDGE = """#![allow(dead_code)]
extern crate self as codex_hepta_types;
mod digest;
pub use digest::Digest32;
mod bounded;
pub use bounded::{BoundedText, BoundedValueError};
mod identity;
pub use identity::{Generation, StableId, AuthorityPosture};
mod cell_parameter_bundle;
mod cell_parameter_bundle_owner;
use cell_parameter_bundle::*;
use cell_parameter_bundle_owner::CellParameterBundleOwnerV1;
mod pft_parameter_shards;
use pft_parameter_shards::*;
"""


def build(root, work):
    src = work / "src"
    src.mkdir()
    for path, expected in PINS.items():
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
    (src / "main.rs").write_bytes(BRIDGE.encode() + binding + (HERE / "native_cell_bundle.rs").read_bytes())
    (work / "Cargo.lock").write_bytes((HERE / "native_cell_bundle.lock").read_bytes())
    (work / "Cargo.toml").write_text(CARGO)
    hashes = {str(p.relative_to(work)): digest(p.read_bytes())
              for p in [*src.iterdir(), work / "Cargo.toml", work / "Cargo.lock"]}
    subprocess.run(["cargo", "build", "--locked", "--release"], cwd=work, check=True)
    return work / "target/release/hia-cell-bundle-probe", hashes


def run(root, folder):
    check(digest((HERE / "scale_replay.py").read_bytes()) == SCALE, "unexpected graph source")
    rec = json.loads((HERE / "pft_paged_results.json").read_text())["scales"]["0.1B"]
    store = Store(folder / "0.1B", layout_for(1024, 24))
    spans = [store.spans[key].start for key in
             ("blocks.0.drive.weight", "heads.PERC.weight", "heads.ACT.weight", "heads.ACT.bias")]
    check([store.size, store.count, store.cap, *spans] ==
          [403296368, 7, 67108864, 135168, 403181568, 403263568, 403279952], "unexpected offsets")
    original = store.validate(rec["parent"], PARENT)
    edited = original.copy()
    for index, leaf in rec["replacement_shard_digests"].items():
        edited[int(index)] = leaf
    parent_stream = rec["parent"]["root"]["stream"]
    child_stream = rec["child_header"]["stream"]
    doc = store.manifest(edited, child_stream, 1, PARENT, identity(rec["patch"]))
    check(store.validate(doc, CHILD) == edited and doc["root"] == rec["child_header"], "wrong child")
    patch = np.load(folder / "0.1B/projected.ACT0.npy", allow_pickle=False)
    check(patch.shape == (1025,) and patch.dtype.str == "<f4" and np.isfinite(patch).all(), "bad patch")
    check([digest(patch[:1024].tobytes()), digest(patch[1024:].tobytes())] ==
          [e["after"] for e in rec["patch"]["entries"]], "wrong patch")
    graph = identity(["scale-replay.0.1B", SCALE, store.layout_id])
    header = [parent_stream, child_stream, graph, store.layout_id]
    for i in range(store.count):
        region = [store.layout_id, i, i * store.cap, min((i+1) * store.cap, store.size)]
        header.extend([identity(region), original[i], edited[i]])
    with tempfile.TemporaryDirectory(prefix="hcsn-bundle-") as work:
        binary, hashes = build(root, Path(work))
        with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            with proc.stdin as pipe:
                pipe.write(bytes.fromhex("".join(header)))
                for i in range(store.count):
                    pipe.write(store.load_checked(i, original))
                pipe.write(patch.tobytes())
            values = dict(line.decode().strip().split("=") for line in proc.stdout)
            check(proc.wait() == 0, "native contract failure")
    check(values["restored_bytes"] == parent_stream, "rollback bytes")
    return dict(schema="research.hcsn.native-cell-bundle.v1", upstream=UPSTREAM,
                upstream_sha256=PINS, build_inputs_sha256=hashes,
                rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                cargo=subprocess.check_output(["cargo", "--version"], text=True).strip(),
                scale_replay_sha256=SCALE, graph_digest=graph, layout_digest=store.layout_id,
                parent_root=PARENT, child_root=CHILD, parent_stream=parent_stream, child_stream=child_stream,
                native_digests=values, tensors=len(store.spans), parameters=store.size//4,
                physical_bytes=store.size, patch_bytes=patch.nbytes, shards_per_stream=store.count,
                verified_streams=2, components_bytes=dict(adapter=spans[0], shared_base=spans[1]-spans[0],
                                                         heads=store.size-spans[1]),
                generations=["parent", "edited", "rollback"], receipt_replay_verified=3,
                append_retry_idempotent=True, rollback_retry_idempotent=True, authority="DENY_ALL",
                rejected_per_stream=["payload", "reader coverage", "layout", "generation"],
                rejected_cell=["digest", "wrong manifest", "false clone", "stale head", "receipt sequence"],
                production_cas=False, solver_evidence=False, full_workspace_build=False,
                runtime_forward=False, publication=False, device_actions=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.weights), indent=2, sort_keys=True))
