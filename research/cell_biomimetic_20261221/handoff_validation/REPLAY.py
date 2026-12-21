#!/usr/bin/env python3
"""Verify and prepare exact A5 source snapshots; execute tests only with --run."""

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "seven_cell_audit_20261220_continuation/combined_rust_qualification/tested"
PUBLICATION = HERE.parent / "temporal_publication"
PINS = {
    "bundle": (BASE / "combined_sources.zip", "f7147bea21a5576a7b0ac8e165ab683d08c3486033e8834df00460b3953e0097"),
    "a5a": (HERE / "A5A_TEST_EVIDENCE.tar.xz", "0ae17166115137fb7bc5b9f026f03922bdee14efe73cffc641fc0d7d9e9f2981"),
    "a5b": (PUBLICATION / "A5B_PUBLICATION_EVIDENCE.tar.xz", "3cb3d880eb9d1e9f66219e40f4f4501989515add6a1c473da13ce84ebec63e1c"),
    "initial": (HERE / "PREFORMAT_OVERLAY.json.gz", "bc19f78f1121f319644dd8cdfcce0cbb79009b61990808c57741efa838385370"),
    "r3": (HERE / "ROUND3_INPUT_DELTA.json.gz", "8938665fc745a3c939371e56b6576bdaad47f3fd249802554531c4cea1924e1d"),
    "r4": (HERE / "ROUND4_INPUT_DELTA.json.gz", "031e42e8672a5913c9a58b5a0dc15dea62c4a3b7c5dfb7f49b4efe6a51214497"),
    "b1": (PUBLICATION / "INPUT_OVERLAY_V1.json.gz", "fdfd2d7aa33110198a0353fa84ac471fc5d63140dfb691baf7d42bde30567fca"),
    "b2": (PUBLICATION / "INPUT_DELTA_V2.json.gz", "74a061bebcae1e5684c6ddb602e045dfe479681aacd9e52b228bf83ab9a54c5a"),
}
MAX_BYTES = 128 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(data):
    return {"bytes": len(data), "sha256": sha(data)}


def relative(name):
    require(isinstance(name, str) and "\\" not in name and "\0" not in name and ":" not in name, "Invalid member name")
    path = PurePosixPath(name)
    require(path.parts and not path.is_absolute() and ".." not in path.parts and str(path) == name, "Noncanonical member path: " + name)
    return path


def check_tree(files):
    for name in files:
        path = relative(name)
        require(not any(str(parent) in files for parent in path.parents), "File/directory conflict: " + name)


def file_pins(files):
    return {name: pin(data) for name, data in sorted(files.items())}


def fixed_input(key, inputs):
    path, expected = PINS[key]
    data = path.read_bytes()
    require(len(data) <= MAX_BYTES and sha(data) == expected, "Input SHA differs: " + str(path))
    inputs[path.name] = data
    return data


def evidence(data):
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
        members = archive.getmembers()
        require(len(members) <= 10000 and sum(item.size for item in members) <= MAX_BYTES, "Archive size limit")
        for item in members:
            relative(item.name)
            require(item.isfile() and item.name not in files, "Nonregular or repeated evidence member")
            files[item.name] = archive.extractfile(item).read()
    check_tree(files)
    manifest = json.loads(files["ARCHIVE_MANIFEST.json"])
    require(file_pins({name: data for name, data in files.items() if name != "ARCHIVE_MANIFEST.json"}) == manifest, "Evidence member manifest differs")
    return files


def baseline(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        require(len(members) <= 10000 and sum(item.file_size for item in members) <= MAX_BYTES, "Bundle size limit")
        names = [item.filename for item in members]
        require(len(names) == len(set(names)), "Repeated bundle member")
        for item in members:
            relative(item.filename)
            require(stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG), "Nonregular bundle member")
        manifest = json.loads(archive.read("REPLAY_MANIFEST.json"))
        require(manifest["schema"] == "hepta.combined-rust-replay.v1", "Bundle schema")
        require(set(names) == set(manifest["files"]) | {"REPLAY_MANIFEST.json"}, "Bundle registry differs")
        files = {name: archive.read(name) for name in manifest["files"]}
    check_tree(files)
    for name, expected in manifest["files"].items():
        require(expected["mode"] in (0o644, 0o755), "Unsupported file mode")
        require(pin(files[name]) == {key: expected[key] for key in ("bytes", "sha256")}, "Bundle file differs: " + name)
    return files, manifest


def overlay(files, contents, expected):
    require(set(contents) == set(expected), "Overlay member registry differs")
    for name, text in contents.items():
        relative(name)
        data = text.encode("utf-8")
        wanted = expected[name]
        require(sha(data) == (wanted if isinstance(wanted, str) else wanted["sha256"]), "Overlay SHA differs: " + name)
        if isinstance(wanted, dict) and "bytes" in wanted:
            require(len(data) == wanted["bytes"], "Overlay length differs: " + name)
        files[name] = data
    check_tree(files)


def finalization(files, archived, prefix, hash_key):
    report = json.loads(archived[prefix + "/RESULT.json"])
    contents = json.loads(archived[prefix + "/FINAL_SOURCE_FILES.json"])
    finalized = dict(files)
    overlay(finalized, contents, report[hash_key])
    changed = sorted(name for name in finalized if finalized[name] != files.get(name))
    require(changed == sorted(report["changed_from_tested_snapshot"]), "Finalization delta differs")
    require(report["tests_rerun_after_fix_fmt"] is False, "Unexpected finalization test claim")
    return finalized, {"test_gate": report["test_gate"], "tests_rerun_after_fix_fmt": False,
                       "changed_from_tested_snapshot": changed,
                       "final_files": file_pins({name: finalized[name] for name in contents})}


def verify_gate(archived, gate):
    historical = json.loads(archived[gate + "/RESULT.json"])
    require(sha(archived[gate + "/SOURCE_MANIFEST.json"]) == historical["source_manifest_sha256"], "Historical source manifest pin")
    commands = historical["commands"]
    require(historical["exit_code"] == 0 and historical["source_files_unchanged"] and historical["all_gates_executed"], "Historical gate did not pass")
    require([item["phase"] for item in commands] == ["live", "cold"] and all(item["exit_code"] == 0 for item in commands), "Both historical phases must pass")
    prefix = gate + "/retained/"
    retained = file_pins({name[len(prefix):]: data for name, data in archived.items() if name.startswith(prefix)})
    require(commands[1]["retained_bytes_unchanged"] and commands[0]["retained_after"] == retained
            and commands[1]["retained_before"] == retained and commands[1]["retained_after"] == retained, "Retained cold bytes differ")
    return historical


def reconstruct(profile):
    inputs = {}
    files, base_manifest = baseline(fixed_input("bundle", inputs))
    original = evidence(fixed_input("a5a", inputs))
    initial = json.loads(gzip.decompress(fixed_input("initial", inputs)))
    require(initial["base_bundle_sha256"] == PINS["bundle"][1], "Overlay baseline")
    overlay(files, initial["contents"], initial["overlay_files"])
    r3 = json.loads(gzip.decompress(fixed_input("r3", inputs)))
    require(r3["parent_overlay_sha256"] == PINS["initial"][1], "Round 3 parent")
    overlay(files, {r3["path"]: r3["content"]}, {r3["path"]: r3["sha256"]})
    r4 = json.loads(gzip.decompress(fixed_input("r4", inputs)))["files"]
    overlay(files, {name: value["content"] for name, value in r4.items()}, r4)
    source_manifest = original["round4/SOURCE_MANIFEST.json"]
    expected = json.loads(source_manifest)
    require(file_pins(files) == expected, "A5a round4 source manifest differs")
    finalized, final_report = finalization(files, original, "format_retry", "final_source_files")
    archives = {"a5a": original}
    historical = verify_gate(original, "round4")
    ancestry = ["combined_sources", "PREFORMAT_OVERLAY", "ROUND3_INPUT_DELTA", "ROUND4_INPUT_DELTA"]
    if profile != "a5a":
        published = evidence(fixed_input("a5b", inputs))
        gate = "publication_round1" if profile == "a5b-v1" else "publication_round2"
        source_manifest = published[gate + "/SOURCE_MANIFEST.json"]
        expected = json.loads(source_manifest)
        b1 = json.loads(gzip.decompress(fixed_input("b1", inputs)))
        b2 = json.loads(gzip.decompress(fixed_input("b2", inputs))) if profile == "a5b-v2" else None
        matches = []
        # Retain only a complete byte-identical match to the actual tested manifest.
        for label, source in [("a5a-round4", files), ("a5a-finalized", finalized)]:
            candidate = dict(source)
            for item in [b1] + ([b2] if b2 is not None else []):
                overlay(candidate, {"codex-rs/temporal/" + name: value for name, value in item["files"].items()},
                        {"codex-rs/temporal/" + name: value for name, value in item["sha256"].items()})
            if file_pins(candidate) == expected:
                matches.append((label, candidate))
        require(matches, "A5b source does not match either recorded A5a source state")
        files = matches[0][1]
        ancestry += ["matching A5a states: " + ",".join(label for label, _ in matches), "INPUT_OVERLAY_V1"]
        if b2 is not None:
            ancestry.append("INPUT_DELTA_V2")
            _, final_report = finalization(files, published, "finalization", "final_sources")
        else:
            final_report = {"applies_to": "a5b-v2 only; V1 has a different source manifest"}
        archives["a5b"] = published
        historical = verify_gate(published, gate)
    report = {"schema": "hepta.a5-prepared-replay.v1", "profile": profile, "snapshot": "as-tested",
              "replay_program_sha256": sha(Path(__file__).read_bytes()),
              "source_files": len(files), "exact_source_manifest_match": True,
              "historical_source_manifest_sha256": historical["source_manifest_sha256"],
              "ancestry": ancestry, "input_files": file_pins(inputs), "finalization": final_report,
              "historical_commands": [{key: item[key] for key in ("phase", "argv", "exit_code", "junit_totals")}
                                      for item in historical["commands"]],
              "tests_executed_by_prepare": 0, "training_or_native_calls_by_prepare": 0,
              "independent_quality_qualification": False, "adoption": False, "RSI": False}
    return files, base_manifest, archives, inputs, report, source_manifest


def write_new(root, files, modes=None):
    for name, data in sorted(files.items()):
        path = root.joinpath(*relative(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as target:
            target.write(data)
        path.chmod((modes or {}).get(name, 0o644))


def run(args, destination):
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Run requires Linux x86_64")
    runtime = destination / "runtime"
    binaries = runtime / "bin"
    binaries.mkdir(parents=True)
    tools = {"cargo": args.toolchain_bin / "cargo", "rustc": args.toolchain_bin / "rustc",
             "rustdoc": args.toolchain_bin / "rustdoc", "just": args.just_bin, "cargo-nextest": args.nextest_bin}
    for name, path in tools.items():
        resolved = path.resolve(strict=True)
        require(resolved.is_file() and os.access(resolved, os.X_OK) and resolved.name != "rustup", "Supply installed tool binaries, not rustup shims")
        (binaries / name).symlink_to(resolved)
    cache = runtime / "cargo-home"
    cache.mkdir()
    # Copy only dependency cache data. Do not copy credentials or host Cargo config.
    for name in ("registry", "git"):
        source = args.cargo_cache.resolve(strict=True) / name
        if source.exists():
            require(not destination.is_relative_to(source) and not source.is_relative_to(destination), "Dependency cache and destination must be disjoint")
            require(not source.is_symlink() and all(not p.is_symlink() for p in source.rglob("*")), "Dependency cache must not contain symlinks")
            shutil.copytree(source, cache / name)
    (runtime / "tmp").mkdir()
    environment = dict(os.environ)
    for name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
        environment.pop(name, None)
    environment.update(PATH=str(binaries) + os.pathsep + environment.get("PATH", ""),
                       CARGO_HOME=str(cache), CARGO_NET_OFFLINE="true", RUSTC=str(binaries / "rustc"),
                       RUSTDOC=str(binaries / "rustdoc"), TMPDIR=str(runtime / "tmp"),
                       XDG_CACHE_HOME=str(runtime / "cache"), PYTHONDONTWRITEBYTECODE="1")
    workspace = destination / "workspace"
    command = [sys.executable, str(workspace / "RUN_HANDOFF.py"), "--workspace", str(workspace),
               "--round", "replay-" + args.profile, "--nextest-dir", str(binaries)]
    with (destination / "run.stdout.txt").open("xb") as stdout, (destination / "run.stderr.txt").open("xb") as stderr:
        result = subprocess.run(command, cwd=workspace, env=environment, stdout=stdout, stderr=stderr, check=False)
    write_new(destination, {"RUN_RESULT.json": (json.dumps({"argv": command, "exit_code": result.returncode,
              "offline": True, "new_dependency_cache": str(cache), "tool_binaries": {name: str(path.resolve()) for name, path in tools.items()}}, indent=2) + "\n").encode()})
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, required=True, help="New directory; its parent must already exist.")
    parser.add_argument("--profile", choices=("a5a", "a5b-v1", "a5b-v2"), default="a5a")
    parser.add_argument("--run", action="store_true", help="Run only the frozen scoped just test gates, after preparation.")
    parser.add_argument("--toolchain-bin", type=Path, help="Installed Rust 1.96.0 bin directory, required with --run.")
    parser.add_argument("--nextest-bin", type=Path, help="Installed cargo-nextest 0.9.154 executable.")
    parser.add_argument("--just-bin", type=Path, help="Installed just 1.58.0 executable.")
    parser.add_argument("--cargo-cache", type=Path, help="Existing Cargo cache; registry/git are copied into the new directory.")
    args = parser.parse_args()
    if args.run and not all((args.toolchain_bin, args.nextest_bin, args.just_bin, args.cargo_cache)):
        parser.error("--run requires --toolchain-bin, --nextest-bin, --just-bin and --cargo-cache; no tools or dependencies are installed automatically")
    destination = args.dest.absolute()
    require(destination.name not in ("", ".", "..") and not os.path.lexists(destination), "Destination must not exist")
    destination = destination.parent.resolve(strict=True) / destination.name
    files, manifest, archives, inputs, report, source_manifest = reconstruct(args.profile)
    destination.mkdir(mode=0o700, exist_ok=False)
    write_new(destination / "workspace", files, {name: item["mode"] for name, item in manifest["files"].items()})
    require(file_pins({name: (destination / "workspace" / name).read_bytes() for name in files})
            == json.loads(source_manifest), "Written source differs from the historical manifest")
    report["written_source_manifest_match"] = True
    write_new(destination / "inputs", inputs)
    for name, archived in archives.items():
        write_new(destination / "original_evidence" / name, archived)
    write_new(destination, {"PREPARE_RESULT.json": (json.dumps(report, indent=2) + "\n").encode(),
                           "SOURCE_MANIFEST.json": source_manifest})
    print(json.dumps({"destination": str(destination), "profile": args.profile, "source_files": len(files),
                      "source_manifest_match": True, "tests_executed_by_prepare": 0}), flush=True)
    return run(args, destination) if args.run else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, tarfile.TarError, zipfile.BadZipFile) as error:
        print("Replay stopped: " + str(error), file=sys.stderr)
        raise SystemExit(2) from error
