"""Build the exact MP1 entry and its types dependency outside the Rust workspace."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tomllib

LOCK = "7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a"
SOURCE_SET = "4bfa9ccffde503839e1e7d9c02833c18e4216d4b99034d0cb053325013cef7d4"
DEPS = ("sha2-0.10.9 cfg-if-1.0.4 cpufeatures-0.2.17 digest-0.10.7 "
        "block-buffer-0.10.4 crypto-common-0.1.7 generic-array-0.14.7 "
        "version_check-0.9.5 typenum-1.20.0 libc-0.2.186").split()
BIN = "ndu-modality-portfolio"
MP1 = [f"bin/{BIN}.rs", "modality_portfolio.rs", "modality_portfolio_protocol.rs"]
WORKSPACE = """[workspace]
members = ["hepta-types", "mp1"]
resolver = "3"
[workspace.package]
version = "0.0.0"
license = "Apache-2.0"
edition = "2024"
[workspace.dependencies]
sha2 = "=0.10.9"
[workspace.lints]
"""
PACKAGE = """[package]
name = "isolated-mp1"
edition.workspace = true
version.workspace = true
publish = false
[dependencies]
codex-hepta-types = { path = "../hepta-types" }
"""


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def vendor(lock, target, cache):
    entries = {p["name"]+"-"+p["version"]: p for p in tomllib.loads(lock.read_text())["package"]}
    hashes = {}
    for key in DEPS:
        name = entries[key]["name"]
        archive = cache / (key + ".crate")
        if not archive.exists():
            url = f"https://static.crates.io/crates/{name}/{key}.crate"
            subprocess.run(["curl", "-fsSL", "--retry", "2", url, "-o", archive], check=True)
        hashes[key] = digest(archive)
        if hashes[key] != entries[key]["checksum"]:
            raise ValueError(f"wrong crate {key}")
        with tarfile.open(archive) as tar:
            tar.extractall(target, filter="data")
        folder = target / key
        files = {p.relative_to(folder).as_posix(): digest(p)
                 for p in sorted(folder.rglob("*")) if p.is_file()}
        (folder / ".cargo-checksum.json").write_text(json.dumps({"package": hashes[key], "files": files}))
    return hashes


def main(source, dest, cache):
    lock = source / "Cargo.lock"
    if digest(lock) != LOCK:
        raise ValueError("expected codex-rs/Cargo.lock at 7f467abb")
    if dest.is_relative_to(source.parent) or cache.is_relative_to(source.parent):
        raise ValueError("supply a temporary build and cache outside the source checkout")
    dest.mkdir(parents=True, exist_ok=False)
    cache.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CARGO_HOME=str(dest / "cargo-home"),
               CARGO_TARGET_DIR=str(dest / "target"), CARGO_INCREMENTAL="0")
    versions = {tool: subprocess.check_output([tool, "--version"], env=env, cwd=dest, text=True).strip()
                for tool in ("cargo", "rustc")}
    if any(" 1.96.0 " not in v for v in versions.values()):
        raise ValueError("requires Rust and Cargo 1.96.0")
    types = source / "hepta-types"
    inputs = [types / "Cargo.toml", *sorted((types / "src").rglob("*.rs")),
              *(source / "hepta-ndu/src" / p for p in MP1)]
    hashes = {}
    for path in inputs:
        relative = path.relative_to(source)
        to = dest / ("mp1" if relative.parts[0] == "hepta-ndu" else "hepta-types") / Path(*relative.parts[1:])
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, to)
        hashes[str(relative)] = digest(to)
        if hashes[str(relative)] != digest(path):
            raise ValueError("source copy differs")
    if sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() != SOURCE_SET:
        raise ValueError("wrong MP1 or hepta-types sources")
    (dest / "Cargo.toml").write_text(WORKSPACE)
    (dest / "mp1/Cargo.toml").write_text(PACKAGE)
    (dest / ".cargo").mkdir()
    (dest / ".cargo/config.toml").write_text(
        '[source.crates-io]\nreplace-with = "local"\n[source.local]\ndirectory = "vendor"\n')
    packages = vendor(lock, dest / "vendor", cache)
    subprocess.run(["cargo", "build", "--offline", "--bin", BIN], cwd=dest, env=env, check=True)
    print(json.dumps(dict(versions=versions, input_lock=LOCK, sources=hashes, crates=packages,
                          isolated_lock=digest(dest / "Cargo.lock"),
                          executable=digest(dest / "target/debug" / BIN)), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("codex_rs", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("crate_cache", type=Path)
    a = parser.parse_args()
    main(a.codex_rs.resolve(), a.work.resolve(), a.crate_cache.resolve())
