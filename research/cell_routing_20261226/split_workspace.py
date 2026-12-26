"""Add pinned, unmodified hepta-plasticity and a standalone driver to a disposable workspace."""
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

from neuron_workspace import CRATES, HERE, UPSTREAM, identity, require, stage

NAME = "hepta-plasticity"
APP = "split-qualification"
CARGO = """[package]
name = "split-qualification"
version.workspace = true
edition.workspace = true
license.workspace = true
publish = false

[lints]
workspace = true

[dependencies]
codex-hepta-neuron = { path = "../hepta-neuron" }
codex-hepta-plasticity = { path = "../hepta-plasticity" }
codex-hepta-types = { path = "../hepta-types" }
serde = { workspace = true, features = ["derive"] }
serde_json = { workspace = true }
"""


def check_lock(rs):
    before = tomllib.loads((rs.parent/"original/Cargo.lock").read_text())["package"]
    now = tomllib.loads((rs/"Cargo.lock").read_text())["package"]
    prior = {identity(p) for p in before}
    require(len({identity(p) for p in now}) == len(now), "ambiguous packages")
    require(all(identity(p) in prior or p["name"] == APP and not p.get("source") for p in now),
            "lock changed")
    require({p["name"] for p in now if not p.get("source")} ==
            {"codex-"+k for k in (*CRATES, NAME)} | {APP}, "unexpected crate")
    return {"packages":len(now), "lock":sha256((rs/"Cargo.lock").read_bytes()).hexdigest()}


def add_crate(rs, src):
    manifest = json.loads((HERE/"split_sources.json").read_bytes())
    require(manifest["upstream"] == UPSTREAM and len(manifest["files"]) == 24, "source")
    for p,n,h in manifest["files"]:
        path = Path(p)
        require(path.parts[:2] == ("codex-rs",NAME) and ".." not in path.parts, "path")
        f = src/path
        require(not f.is_symlink() and f.resolve().is_relative_to(src.resolve()), "file")
        buf = f.read_bytes()
        require(len(buf) == n and sha1(b"blob %d\0"%n+buf).hexdigest() == h, "object")
        target = rs.parent/path
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as stream:
            stream.write(buf)
    config = rs/"Cargo.toml"
    old = config.read_text()
    key = "members = "+json.dumps(CRATES)
    require(old.count(key) == 1, "base workspace")
    config.write_text(old.replace(key, "members = "+json.dumps((*CRATES,NAME,APP))))
    (rs/APP/"src").mkdir(parents=True)
    (rs/APP/"Cargo.toml").write_text(CARGO)
    (rs/APP/"src/main.rs").write_text("fn main() {}\n")


if __name__ == "__main__":
    os.umask(0o077)
    source, dest = (Path(p).resolve() for p in sys.argv[1:])
    work = stage(source, dest)
    add_crate(work, source)
    subprocess.run(["cargo","metadata","--offline","--format-version=1"],cwd=work,check=True,
                   stdout=subprocess.DEVNULL)
    print(json.dumps(check_lock(work),sort_keys=True))
