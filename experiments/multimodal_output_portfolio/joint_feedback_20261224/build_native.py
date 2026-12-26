"""Build the MP1 + empirical Bellman experiment without changing the product workspace."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

CRATES = ("types", "cognitive-types", "memory-retrieval", "intuition", "learning-ledger",
          "bellman-operator")
OWNER = "hepta-ndu/src/modality_portfolio.rs"


def build(source, output, online=False, live=False):
    output.mkdir(parents=True, exist_ok=False)
    members = ["hepta-" + name for name in CRATES] + ["utils/path-utils", "utils/absolute-path"]
    manifest = (source / "Cargo.toml").read_text(encoding="utf8")
    deps = ("ed25519-dalek", "sha2", "serde", "serde_json", "rustix", "pretty_assertions",
            "codex-utils-absolute-path", "codex-utils-path", "dirs", "dunce", "schemars",
            "ts-rs", "tempfile", "winapi-util")
    bindings = [next(line for line in manifest.splitlines() if line.startswith(k + " = "))
                for k in deps]
    hashes = {}
    for member in members:
        for path in sorted((source / member).rglob("*")):
            if path.is_file() and (path.suffix == ".rs" or path.name == "Cargo.toml"):
                rel = path.relative_to(source)
                (output / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, output / rel)
                hashes[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    (output / "src").mkdir()
    for name, path in [("modality_portfolio.rs", source / OWNER),
                       ("main.rs", Path(__file__).with_name("owner.rs" if live else "bridge.rs"))]:
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        shutil.copyfile(path, output / "src" / name)
    (output / "bindings.json").write_text(json.dumps(hashes, indent=2))
    shutil.copyfile(source / "Cargo.lock", output / "Cargo.lock")
    toml = """[workspace]
resolver = "3"
members = MEMBERS
[workspace.package]
version = "0.0.0"
edition = "2024"
license = "Apache-2.0"
[workspace.lints.rust]
unsafe_code = "warn"
[workspace.dependencies]
BINDINGS
[package]
name = "ndu-feedback"
version.workspace = true
edition.workspace = true
[dependencies]
codex-hepta-bellman-operator = { path = "hepta-bellman-operator" }
codex-hepta-types = { path = "hepta-types" }
[lints]
workspace = true
"""
    (output / "Cargo.toml").write_text(toml.replace("MEMBERS", json.dumps(members))
                                      .replace("BINDINGS", "\n".join(bindings)))
    subprocess.run(["cargo", "build", "--release", "-j", "2"] + ([] if online else ["--offline"]),
                   cwd=output, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Path to codex-rs")
    parser.add_argument("output", type=Path, help="A fresh build directory")
    parser.add_argument("--online", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    build(args.source, args.output, args.online, args.live)
