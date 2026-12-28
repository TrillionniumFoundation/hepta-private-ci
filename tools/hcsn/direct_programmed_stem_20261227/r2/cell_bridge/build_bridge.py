"""Build against complete, unchanged canonical crates in a separate workspace.

Only the build workspace manifest is reduced to the three real crates. Their
source files and package manifests are kept byte-for-byte from the pinned Git
commit. No replacement traits, copied public type declarations or test doubles
are used to make the integration compile.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tomllib


CRATES = ("hepta-types", "hepta-infer-core", "hepta-neuron")
COMMIT = "a09f6a410113eea200c5d4651d1c61d8dc7e0fea"


def run(args, cwd, timeout=180, **kwargs):
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, check=True,
                              timeout=timeout, **kwargs)
    except subprocess.CalledProcessError as error:
        stderr = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else error.stderr
        print(json.dumps({"command_prefix": args[:8], "returncode": error.returncode,
                          "stderr": stderr[-4000:] if stderr else ""}), flush=True)
        raise


def toml_value(value):
    if isinstance(value, dict):
        return "{ " + ", ".join(k + " = " + toml_value(v) for k, v in value.items()) + " }"
    return json.dumps(value, ensure_ascii=False)


def materialize(repo, build):
    tree = run(["git", "ls-tree", "-r", COMMIT, "--"] +
               ["codex-rs/" + c for c in CRATES], repo, text=True).stdout
    entries = []
    for line in tree.splitlines():
        prefix, path = line.split("\t", 1)
        mode, kind, oid = prefix.split()
        if kind != "blob" or mode != "100644":
            raise ValueError("unexpected canonical source object " + path)
        entries.append((path, oid))
    if not entries:
        raise ValueError("empty canonical source tree")
    oids = sorted({oid for _, oid in entries})
    env = os.environ.copy()
    env["GIT_NO_LAZY_FETCH"] = "1"
    checked = run(["git", "cat-file", "--batch-check"], repo, text=True,
                  input="\n".join(oids) + "\n", env=env).stdout
    missing = [line.split()[0] for line in checked.splitlines() if line.endswith(" missing")]
    print(json.dumps({"canonical_files": len(entries), "missing_blobs": len(missing)}), flush=True)
    if missing:
        # One explicit batch avoids hundreds of serial sparse-clone fetches.
        run(["git", "-c", "protocol.version=2", "-c", "fetch.negotiationAlgorithm=noop",
             "fetch", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "origin"] + missing,
            repo, timeout=240)
    blob_stream = run(["git", "cat-file", "--batch"], repo,
                      input=("\n".join(oids) + "\n").encode(), env=env).stdout
    objects = {}
    offset = 0
    for expected in oids:
        end = blob_stream.index(b"\n", offset)
        oid, kind, size = blob_stream[offset:end].decode().split()
        size = int(size)
        assert oid == expected and kind == "blob"
        value = blob_stream[end + 1:end + 1 + size]
        assert len(value) == size and blob_stream[end + 1 + size:end + 2 + size] == b"\n"
        actual = hashlib.sha1(b"blob " + str(size).encode() + b"\0" + value).hexdigest()
        assert actual == oid
        objects[oid] = value
        offset = end + size + 2
    assert offset == len(blob_stream)
    manifest = []
    for path, oid in entries:
        target = build / path
        value = objects[oid]
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == value, str(target)
        else:
            target.write_bytes(value)
        manifest.append({"path": path, "git_blob": oid, "bytes": len(value),
                         "sha256": hashlib.sha256(value).hexdigest()})
    workspace = tomllib.loads(run(["git", "show", COMMIT + ":codex-rs/Cargo.toml"],
                                  repo, text=True).stdout)["workspace"]
    cargo = '[workspace]\nresolver = "3"\nmembers = ' + toml_value(
        ["codex-rs/" + c for c in CRATES]) + "\n\n[workspace.package]\n"
    cargo += "\n".join(k + " = " + toml_value(v) for k, v in workspace["package"].items())
    cargo += "\n\n[workspace.dependencies]\n"
    cargo += "\n".join(k + " = " + toml_value(workspace["dependencies"][k])
                       for k in ("serde", "serde_json", "sha2", "pretty_assertions"))
    for table, values in workspace.get("lints", {}).items():
        cargo += "\n\n[workspace.lints." + table + "]\n"
        cargo += "\n".join(k + " = " + toml_value(v) for k, v in values.items())
    (build / "Cargo.toml").write_text(cargo + "\n")
    (build / "canonical_sources.json").write_text(json.dumps(
        {"source_commit": COMMIT, "files": manifest}, indent=2) + "\n")
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--build-dir", type=Path, required=True)
    ap.add_argument("--cargo", default="/home/alex/.cargo/bin/cargo")
    ap.add_argument("--rustc", default="/home/alex/.cargo/bin/rustc")
    args = ap.parse_args()
    args.build_dir.mkdir(parents=True, exist_ok=True)
    sources = materialize(args.repo, args.build_dir)
    result = run([args.cargo, "build", "--offline", "--lib", "-p", "codex-hepta-neuron",
                  "--message-format=json"], args.build_dir, text=True, timeout=240)
    (args.build_dir / "cargo_build.stdout.jsonl").write_text(result.stdout)
    (args.build_dir / "cargo_build.stderr.txt").write_text(result.stderr)
    dependencies = {}
    for line in result.stdout.splitlines():
        data = json.loads(line)
        if data.get("reason") == "compiler-artifact":
            for path in data["filenames"]:
                if path.endswith(".rlib"):
                    dependencies[data["target"]["name"]] = path
    source_dir = Path(__file__).resolve().parent
    executable = args.build_dir / "hcsn_canonical_bridge"
    command = [args.rustc, "--edition=2024", "-O", str(source_dir / "main.rs"),
               "-L", "dependency=" + str(args.build_dir / "target/debug/deps"),
               "-o", str(executable)]
    for crate in ("codex_hepta_neuron", "codex_hepta_types", "serde_json"):
        command += ["--extern", crate + "=" + dependencies[crate]]
    compiled = run(command, args.build_dir, text=True)
    (args.build_dir / "bridge_build.stderr.txt").write_text(compiled.stderr)
    receipt = {"schema": "hcsn.canonical-bridge-build.v1", "source_commit": COMMIT,
               "canonical_files": len(sources), "canonical_source_bytes": sum(x["bytes"] for x in sources),
               "canonical_sources_modified": False, "executable": str(executable),
               "executable_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
               "executable_bytes": executable.stat().st_size,
               "rustc": run([args.rustc, "--version"], args.build_dir, text=True).stdout.strip(),
               "dependencies": dependencies,
               "authored_sources": [{"name": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                                    for p in (source_dir / "main.rs", source_dir / "process_driver.rs")]}
    (args.build_dir / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
