"""Build unchanged historical Types with real SHA2, then the retained original codec CLI."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tomllib

from learning_ledger_dependencies import freeze
import frozen_oracle_workspace as frozen_dependencies
from learning_ledger_types_source import compile_original_types
from learning_ledger_support import copy_frozen, execute, read_json, record, recheck, require, save

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURES = HERE / "fixtures/learning_ledger"
REVISION = "63a335b4773019e3f5c6ab191503427ed6dcc0d1"


def original_inputs():
    manifest, proof = read_json(FIXTURES / "original-source-manifest.json")
    require(manifest["schema"] == "codex.hia.learning-ledger.original-source-manifest.v1"
            and manifest["revision"] == REVISION and manifest["original_types_features"] == []
            and len(manifest["types_sources"]) == 23, "original Types source manifest differs")
    frozen, frozen_inputs = frozen_dependencies.frozen_sources("ledger")
    proofs = [proof, record(HERE / "learning_ledger_types_source.py"), *(record(Path(path), expected) for path, expected in frozen_inputs.items())]
    for name, expected in manifest["types_sources"].items():
        require(name.startswith("codex-rs/hepta-types/") and ".." not in Path(name).parts,
                "original Types path differs")
        raw = frozen[name]
        require(hashlib.sha256(raw).hexdigest() == expected["sha256"] and len(raw) == expected["bytes"]
                and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                    == expected["git_blob"], "frozen Types bytes differ from the original fixed source")
    require(sum(name.endswith(".rs") for name in manifest["types_sources"]) == 22,
            "all 22 original production Types modules are required")
    for name, expected in manifest["fixtures"].items():
        require(Path(name).name == name, "retained fixture path differs")
        actual = record(FIXTURES / name, expected["sha256"])
        require(actual["bytes"] == expected["bytes"], "retained fixture size differs")
        proofs.append(actual)
    toolchain = manifest["toolchain_source"]
    actual = record(ROOT / toolchain["path"], toolchain["sha256"])
    require(actual["bytes"] == toolchain["bytes"]
            and tomllib.loads((ROOT / toolchain["path"]).read_text())["toolchain"]["channel"] == "1.96.0",
            "original Rust toolchain channel differs")
    proofs.append(actual)
    require(tomllib.loads(frozen["codex-rs/Cargo.toml"].decode())["workspace"]["dependencies"]["sha2"] == "0.10",
            "original workspace SHA2 dependency declaration differs")
    return manifest, proofs


def build_original(work, rustc, report):
    report.setdefault("commands", [])
    work = Path(work)
    work.mkdir()
    manifest, proofs = original_inputs()
    original_root, dependency_state = frozen_dependencies.prepare(
        "ledger", {}, work / "original-workspace")
    proofs.extend(record(Path(path), expected) for path, expected in dependency_state["files"].items()
                  if path != str(original_root / "codex-rs/Cargo.lock"))
    report["original_input_proofs"] = proofs
    report["original_source_scope"] = {
        "revision": REVISION, "source_root": str(original_root),
        "types_production_modules": 22, "types_features": [],
        "retained_codec_fixture_count": len(manifest["fixtures"]),
        "whole_original_crate_qualification": False,
        "scope": "Exact historical Types modules and retained codec fragments; no whole historical Ledger crate claim."}
    env = dict(os.environ)
    removed = []
    fixed = {"CODEX_HIA_NATIVE_LIB_DIR", "HEPTA_SOURCE", "HIA_SOURCE", "LD_PRELOAD", "LD_AUDIT",
             "LD_LIBRARY_PATH", "LIBRARY_PATH", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS",
             "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC_WRAPPER",
             "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTFLAGS",
             "CARGO_BUILD_TARGET", "CARGO_BUILD_TARGET_DIR", "CARGO_BUILD_INCREMENTAL", "CARGO_INCREMENTAL"}
    for name in list(env):
        if name in fixed or name.startswith(("GIT_", "CARGO_PROFILE_")) or (
                name.startswith("CARGO_TARGET_") and name.endswith(("_RUSTFLAGS", "_LINKER", "_RUNNER"))):
            removed.append(name)
            del env[name]
    env.update(PYTHONDONTWRITEBYTECODE="1", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0", CARGO_BUILD_JOBS="1")
    report["original_environment"] = {
        "removed_override_keys": sorted(removed), "sandbox_flags_modified": False,
        "profile": "repository default dev; emitted profile must retain debug info level 1 and both checks"}
    rustup = shutil.which("rustup", path=env.get("PATH"))
    require(rustup, "original Rust toolchain resolver is required")
    proofs.append(record(Path(rustup).resolve()))
    command = execute("resolve-cargo", [rustup, "which", "--toolchain", "1.96.0", "cargo"],
                      work, report, env, cwd=ROOT / "codex-rs", timeout=30)
    cargo = Path(Path(command["stdout"]["path"]).read_text().strip()).resolve(strict=True)
    if rustc is None:
        command = execute("resolve-rustc", [rustup, "which", "--toolchain", "1.96.0", "rustc"],
                          work, report, env, cwd=ROOT / "codex-rs", timeout=30)
        rustc = Path(command["stdout"]["path"]).read_text().strip()
    rustc = Path(rustc).resolve(strict=True)
    require(cargo.parent == rustc.parent, "original Cargo and rustc toolchain differ")
    env["RUSTC"] = str(rustc)
    for label, command in (("rustc-version", [str(rustc), "-Vv"]),
                           ("cargo-version", [str(cargo), "--version"])):
        execute(label, command, work, report, env, cwd=ROOT / "codex-rs", timeout=30)
    version = (work / "rustc-version.stdout").read_text()
    require("release: 1.96.0\n" in version and "host: x86_64-unknown-linux-gnu\n" in version
            and (work / "cargo-version.stdout").read_text().startswith("cargo 1.96.0 "),
            "actual original toolchain version or target differs")
    result = execute("rustc-sysroot", [str(rustc), "--print", "sysroot"],
                     work, report, env, cwd=ROOT / "codex-rs", timeout=30)
    sysroot = Path(Path(result["stdout"]["path"]).read_text().strip()).resolve(strict=True)
    require(sysroot == rustc.parent.parent, "original sysroot identity")
    driver = list((sysroot / "lib").glob("librustc_driver*.so"))
    llvm = list((sysroot / "lib").glob("libLLVM*.so*"))
    standard = list((sysroot / "lib/rustlib/x86_64-unknown-linux-gnu/lib").glob("*.rlib"))
    cc, ld = shutil.which("cc", path=env.get("PATH")), shutil.which("ld", path=env.get("PATH"))
    require(driver and llvm and standard and cc and ld, "original compiler/linker closure is incomplete")
    proofs.extend(record(path) for path in sorted({
        rustc, cargo, Path(cc).resolve(), Path(ld).resolve(), Path(sys.executable).resolve(),
        *(path.resolve() for path in driver + llvm + standard)}))
    target = work / "dependency-target"
    require(not target.exists() and not target.is_relative_to(ROOT), "fresh original dependency target")
    target.mkdir()
    env["CARGO_TARGET_DIR"] = str(target)
    # Metadata must select the same Types package and optional dependency graph
    # as the original build whose emitted units are frozen below.
    metadata = execute("original-metadata",
                       [str(cargo), "metadata", "--format-version=1",
                        "--manifest-path", str(original_root / "codex-rs/hepta-types/Cargo.toml"),
                        "--no-default-features", "--features", "sha2/asm"],
                       work, report, env, cwd=original_root / "codex-rs", timeout=180)
    frozen_dependencies.seal_lock(dependency_state)
    proofs.append(record(original_root / "codex-rs/Cargo.lock"))
    built = execute("original-types-build", [str(cargo), "build", "--locked", "--lib",
                    "-p", "codex-hepta-types", "--no-default-features", "--features", "sha2/asm",
                    "--jobs=1", "--message-format=json", "--target-dir", str(target)],
                    work, report, env, cwd=original_root / "codex-rs", timeout=1200)
    closure = freeze(built["stdout"]["path"], metadata["stdout"]["path"], original_root, target,
                     work / "frozen-dependencies")
    for row in closure["files"]:
        proofs.extend((row["source_identity"], row["frozen_identity"]))
    proofs.append(record(work / "frozen-dependencies/report.json"))
    roots = compile_original_types(work, rustc, cc, closure, manifest, proofs, env, report)
    original = work / "retained-source"
    original.mkdir()
    for name in manifest["fixtures"]:
        if name.endswith(".rs.txt"):
            row = copy_frozen(FIXTURES / name, original / name.removesuffix(".txt"), manifest["fixtures"][name]["sha256"])
            proofs.extend((row["source_identity"], row["frozen_identity"]))
    binary = work / "original-codec-cli"
    command = [str(rustc), "--edition=2024", "--crate-name=learning_ledger_original",
               "-C", "opt-level=0", "-C", "debuginfo=1", "-C", "debug-assertions=yes",
               "-C", "overflow-checks=yes", "-C", "linker=" + cc,
               str(original / "original_codec_cli.rs"), "-L",
               "dependency=" + str(work / "frozen-dependencies/deps"), "-o", str(binary)]
    for name, path in sorted(roots.items()):
        command.extend(["--extern", name + "=" + path])
    execute("original-direct-rustc", command, work, report, env, cwd=ROOT / "codex-rs", timeout=180)
    copied = copy_frozen(binary, work / "original-codec-cli.frozen")
    proofs.extend((copied["source_identity"], copied["frozen_identity"]))
    report["original_compilation"] = {
        "source_revision": REVISION, "types_features": [], "rustc": str(rustc),
        "original_types": report["original_types_compilation"],
        "rustc_version": version, "cargo": str(cargo),
        "cargo_lock": record(original_root / "codex-rs/Cargo.lock"),
        "dependency_freeze": record(work / "frozen-dependencies/report.json"),
        "binary": copied["frozen_identity"], "actual_original_rust_compiled": True,
        "candidate_decoder_used_as_expected_oracle": False, "whole_original_crate_qualification": False}
    frozen_dependencies.recheck(dependency_state)
    report["original_dependency_workspace"] = {
        key: value for key, value in dependency_state.items() if key != "original_lock"}
    recheck(proofs)
    report["original_input_proofs"] = proofs
    return copied["frozen_identity"], proofs, env
