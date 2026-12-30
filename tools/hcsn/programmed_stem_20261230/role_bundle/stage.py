"""Build a minimal pinned Hepta verifier. Never changes the parent workspace."""
from pathlib import Path
import hashlib,subprocess,sys,shutil,tempfile,os,json
ROOT=Path(__file__).resolve().parent
HERE=ROOT
REVISION='6b1c5f943748344b708a6752b5294dde3cdde307'
def check(v,why='source mismatch'):
    if not v:raise ValueError(why)
def digest(b):return hashlib.sha256(b).hexdigest()
PINS = {
    "hepta-types/src/digest.rs": "76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
    "hepta-types/src/identity.rs": "b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d",
    "hepta-types/src/bounded.rs": "5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9",
    "hepta-learning-artifacts/src/cell_parameter_bundle.rs": "93295c21e57917b0ca7e39ec2e352b5f1085d19d643dc10049813dca0491cacd",
    "hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs": "00307d1ea8f3a4b524e80cdb602f4c171c6d54591056b1e3f7d78b02a699e6c3",
    "hepta-learning-artifacts/src/pft_parameter_shards.rs": "49f0d5cf9919d5830a18774f840697eb1399f7200d4b655663f3fa9bd9ecf2d0",
    "hepta-learning-artifacts/src/pft_boundary_candidate.rs": "fe4fc56c8ae49c030440fe2cd36b42ac1eda1bda9bedb1eb8e1d52bdf1530945"
}
CARGO = """[package]
name = "hcsn-roles-store"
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
    (src / "main.rs").write_bytes(BRIDGE.encode() + binding + (HERE / "owner.rs").read_bytes())
    (work / "Cargo.lock").write_bytes((HERE / "Cargo.lock").read_bytes())
    (work / "Cargo.toml").write_text(CARGO)
    hashes = {str(p.relative_to(work)): digest(p.read_bytes())
              for p in [*src.iterdir(), work / "Cargo.toml", work / "Cargo.lock"]}
    return hashes

def compile_owner(root,work):
    pins=build(root,work)
    cargo=shutil.which('cargo') or str(Path.home()/'.cargo/bin/cargo')
    args=[cargo,'build','--offline','--locked','--release']
    subprocess.run(args,cwd=work,check=True)
    return work/'target/release/hcsn-roles-store',pins
