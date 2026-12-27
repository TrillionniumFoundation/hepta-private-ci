"""Compile pinned C2 append decisions using all original Types modules and real SHA2."""

import hashlib
import os
from pathlib import Path
import shutil
import sys

from learning_ledger_dependencies import freeze
import frozen_oracle_workspace as frozen_dependencies
from learning_ledger_oracle import original_inputs as original_types_inputs
from learning_ledger_types_source import compile_original_types
from learning_ledger_support import copy_frozen, execute, read_json, record, recheck, require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURES = HERE / "fixtures/learning_ledger_append"
REVISION = "c2bb3efbb7227cdd04eba439b3962cf39726cb4b"
TYPES_REVISION = "63a335b4773019e3f5c6ab191503427ed6dcc0d1"
FROZEN_FIXTURES = {'original_append_cli.rs.txt': {'bytes': 5179, 'git_blob': '92515103f2e0921b0fdc2970571e1e1a7232b7ac', 'sha256': 'ac173b734f8e1d6d9444d643459f5cc96c7aa1726cbf03fd46066c0e9e1e2c19'}, 'original_error.rs.txt': {'bytes': 13247, 'git_blob': '42162b7b81c0d8c8bbb321863a59bfa4e2465919', 'sha256': '0feece7d6a7d967fcc8e291767adf1b83184c5cbec90abb805f12dc73ccd1d2c'}, 'original_expression.rs.txt': {'bytes': 5911, 'git_blob': '6f8af234600c232ee3491200f0c1f7100b3c54e0', 'sha256': 'cb9caca4026d33e44f99c89e967bf7f2e24fe42f319ac357f79aeda94da68b45'}, 'original_ledger.rs.txt': {'bytes': 63708, 'git_blob': 'd043d06c49312f75a023f8d0766ea088fbdc60db', 'sha256': '391374c52e45a583347225ac2aa690d4a6f99f90e158f7c71a0f2e0b0c13410f'}, 'original_model.rs.txt': {'bytes': 12595, 'git_blob': 'ebdec3db9e6c28a7abacffc332d37c0fd6e2e22d', 'sha256': 'fb5aa0c5716d1f75ec424dee4951a1f9b610225af6d0de2538ed4664cf7f2ad8'}}
FROZEN_BLOCKS = [{'bytes': 666, 'name': 'prepare_decision', 'retained_in_generated_file': True, 'sha256': '68f837d51cd0f9199326bb9744bafce16423df05d5c60ea86185d4d39ef6ae50', 'source_end_byte': 6377, 'source_start_byte': 5711}, {'bytes': 777, 'name': 'apply', 'retained_in_generated_file': True, 'sha256': '93491464013bce184aae3cb8954f506072721ef2fe0183b3a8ad971b25cfa726', 'source_end_byte': 8050, 'source_start_byte': 7273}, {'bytes': 254, 'name': 'receipt', 'retained_in_generated_file': True, 'sha256': '061bce09bbbbfd9b2cf2443583c7dc2841eb093b954e72c931f94d146b3abee3', 'source_end_byte': 51087, 'source_start_byte': 50833}]


def original_inputs():
    types, proofs = original_types_inputs()
    require(types["revision"] == TYPES_REVISION, "historical Types source revision differs")
    manifest, proof = read_json(FIXTURES / "provenance.json")
    proofs.append(proof)
    require(manifest["schema"] == "codex.hia.learning-ledger-append.original-expression-provenance.v1"
            and manifest["revision"] == REVISION
            and manifest["repository"] == "TrillionniumFoundation/hepta-private-ci"
            and manifest["path"] == "codex-rs/hepta-learning-ledger/src/ledger.rs"
            and manifest["fixtures"] == FROZEN_FIXTURES
            and manifest["selected_blocks"] == FROZEN_BLOCKS
            and manifest["whole_original_crate_qualification"] is False
            and manifest["full_ledger_validation_or_io_executed_by_projection"] is False,
            "retained C2 append provenance differs")
    contents = {}
    for name, expected in FROZEN_FIXTURES.items():
        require(Path(name).name == name and name.endswith(".rs.txt"), "retained append fixture path differs")
        actual, raw = record(FIXTURES / name, expected["sha256"], raw=True)
        require(actual["bytes"] == expected["bytes"]
                and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                    == expected["git_blob"], "retained append fixture bytes differ")
        contents[name] = raw
        proofs.append(actual)
    original = contents["original_ledger.rs.txt"]
    projected = contents["original_expression.rs.txt"]
    for block in FROZEN_BLOCKS:
        raw = original[block["source_start_byte"]:block["source_end_byte"]]
        require(len(raw) == block["bytes"] and hashlib.sha256(raw).hexdigest() == block["sha256"],
                "original decision source slice differs")
        if block["name"] == "apply":
            require(raw.count(b"pub(crate) fn apply(") == 1, "original apply declaration differs")
            raw = raw.replace(b"pub(crate) fn apply(", b"fn apply_original(", 1)
        require(raw in projected, "retained original expression body differs")
    require(manifest["source_sha256"] == FROZEN_FIXTURES["original_ledger.rs.txt"]["sha256"]
            and manifest["source_git_blob"] == FROZEN_FIXTURES["original_ledger.rs.txt"]["git_blob"]
            and manifest["source_bytes"] == FROZEN_FIXTURES["original_ledger.rs.txt"]["bytes"]
            and manifest["oracle_source_sha256"] == FROZEN_FIXTURES["original_expression.rs.txt"]["sha256"],
            "original complete ledger/source projection binding differs")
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
        "revision": REVISION, "types_source_revision": TYPES_REVISION, "source_root": str(original_root),
        "types_production_modules": 22, "types_features": [],
        "retained_append_fixture_count": len(manifest["fixtures"]),
        "whole_original_crate_qualification": False,
        "scope": "All 22 original Types modules plus the pinned C2 prepare/apply decision slices; no complete validation, indexes, persistence or whole Ledger crate claim."}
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
    types_manifest, type_proofs = original_types_inputs()
    proofs.extend(type_proofs)
    roots = compile_original_types(work, rustc, cc, closure, types_manifest, proofs, env, report)
    original = work / "retained-source"
    original.mkdir()
    for name in manifest["fixtures"]:
        if name.endswith(".rs.txt"):
            row = copy_frozen(FIXTURES / name, original / name.removesuffix(".txt"), manifest["fixtures"][name]["sha256"])
            proofs.extend((row["source_identity"], row["frozen_identity"]))
    binary = work / "original-append-cli"
    command = [str(rustc), "--edition=2024", "--crate-type=bin", "--crate-name", "learning_ledger_append_original",
               str(original / "original_append_cli.rs"), "-C", "opt-level=0", "-C", "debuginfo=0",
               "-C", "linker=" + str(Path(cc).resolve()), "-L",
               "dependency=" + str(work / "frozen-dependencies/deps")]
    for name, path in sorted(roots.items()):
        command.extend(["--extern", name + "=" + path])
    command.extend(["-o", str(binary)])
    execute("original-direct-rustc", command, work, report, env, cwd=ROOT / "codex-rs", timeout=180)
    copied = copy_frozen(binary, work / "original-append-cli.frozen")
    proofs.extend((copied["source_identity"], copied["frozen_identity"]))
    report["original_compilation"] = {
        "source_revision": REVISION, "types_source_revision": TYPES_REVISION, "types_features": [], "rustc": str(rustc),
        "original_types": report["original_types_compilation"],
        "rustc_version": version, "cargo": str(cargo),
        "cargo_lock": record(original_root / "codex-rs/Cargo.lock"),
        "dependency_freeze": record(work / "frozen-dependencies/report.json"),
        "binary": copied["frozen_identity"], "actual_original_rust_compiled": True,
        "candidate_decision_used_as_expected_oracle": False, "whole_original_crate_qualification": False}
    report["original_compilation"]["dependency_producer_Cargo_commands"] = 2
    report["original_compilation"]["direct_rustc_Cargo_commands"] = 0
    report["original_compilation"]["direct_rustc_command"] = report["commands"][-1]
    frozen_dependencies.recheck(dependency_state)
    report["original_dependency_workspace"] = {
        key: value for key, value in dependency_state.items() if key != "original_lock"}
    recheck(proofs)
    report["original_input_proofs"] = proofs
    return copied["frozen_identity"], proofs, env
