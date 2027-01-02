"""Compile the exact original retrieval validator with a frozen default Types graph."""
import hashlib
import os
from pathlib import Path
import shutil
import sys

from learning_ledger_dependencies import freeze
from learning_ledger_support import copy_frozen, execute, read_json, record, recheck, require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURES = HERE / "fixtures/learning_ledger_retrieval"
REVISION = "dc20943e3b51f606e55dd694fa1bd1a44f2ac354"
TYPES_REVISION = REVISION
FROZEN_MANIFEST_SHA256 = "4bb4248c9c20e2ac0d7a0726dfcf003c9d6c9989c9950aa82e217f90251408c1"


def original_inputs():
    manifest, proof = read_json(FIXTURES / "provenance.json", FROZEN_MANIFEST_SHA256)
    require(manifest["revision"] == REVISION and manifest["selected_bytes_identical"]
            and manifest["whole_ledger_execution_claim"] is False, "fixed original retrieval provenance")
    proofs = [proof]
    contents = {}
    for name, entry in {**manifest["fixtures"], **manifest["reused_original_fixtures"]}.items():
        path = ROOT / entry["path"] if "path" in entry else FIXTURES / name
        actual, raw = record(path, entry["sha256"], raw=True)
        require(actual["bytes"] == entry["bytes"] and
                hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == entry["git_blob"],
                "retained retrieval fixture identity")
        proofs.append(actual)
        contents[name] = raw
    block = manifest["historical_selected"]
    selected = contents["original_ledger.rs.txt"][block["start"]:block["end"]]
    require(len(selected) == 2254 and hashlib.sha256(selected).hexdigest() ==
            "15ab58243b9ad5f86554f817e5f2d97079281ee50331ad6ccd340a8ec13e0665"
            and selected in contents["original_expression.rs.txt"], "unchanged original private function")
    candidate, raw = record(ROOT / "codex-rs/hepta-learning-ledger/src/ledger.rs", raw=True)
    require(selected in raw, "default Rust validator must retain the exact original block")
    typed, typed_raw = record(ROOT / "codex-rs/hepta-learning-ledger/src/retrieval_validation_oracle.rs", raw=True)
    require(selected in typed_raw, "typed native comparison must use the exact original block")
    proofs.extend([candidate, typed])
    return manifest, proofs


def build_original(work, rustc, report):
    report.setdefault("commands", [])
    work = Path(work)
    work.mkdir()
    manifest, proofs = original_inputs()
    report["original_input_proofs"] = proofs
    report["original_source_scope"] = {
        "revision": REVISION, "types_source_revision": TYPES_REVISION, "source_root": str(ROOT),
        "types_features": [],
        "retained_retrieval_fixture_count": len(manifest["fixtures"]),
        "whole_original_crate_qualification": False,
        "scope": "Original retrieval validator and original typed model/error fixtures; current default Types and real SHA2 dependencies are independently frozen. No full ledger, normalization, mutation or I/O claim."}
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
    metadata = execute("original-metadata", [str(cargo), "metadata", "--locked", "--format-version=1"],
                       work, report, env, cwd=ROOT / "codex-rs", timeout=180)
    built = execute("original-types-build", [str(cargo), "build", "--locked", "--lib",
                    "-p", "codex-hepta-types", "--no-default-features", "--features", "sha2/asm",
                    "--jobs=1", "--message-format=json", "--target-dir", str(target)],
                    work, report, env, cwd=ROOT / "codex-rs", timeout=1200)
    closure = freeze(built["stdout"]["path"], metadata["stdout"]["path"], ROOT, target,
                     work / "frozen-dependencies")
    for row in closure["files"]:
        proofs.extend((row["source_identity"], row["frozen_identity"]))
    proofs.append(record(work / "frozen-dependencies/report.json"))
    original = work / "retained-source"
    original.mkdir()
    for name, entry in {**manifest["fixtures"], **manifest["reused_original_fixtures"]}.items():
        if name.endswith(".rs.txt"):
            source = ROOT / entry["path"] if "path" in entry else FIXTURES / name
            row = copy_frozen(source, original / name.removesuffix(".txt"), entry["sha256"])
            proofs.extend((row["source_identity"], row["frozen_identity"]))
    binary = work / "original-retrieval-cli"
    command = [str(rustc), "--edition=2024", "--crate-type=bin", "--crate-name", "learning_ledger_retrieval_original",
               str(original / "original_retrieval_cli.rs"), "-C", "opt-level=0", "-C", "debuginfo=0",
               "-C", "linker=" + str(Path(cc).resolve()), "-L",
               "dependency=" + str(work / "frozen-dependencies/deps")]
    for name, path in sorted(closure["roots"].items()):
        command.extend(["--extern", name + "=" + path])
    command.extend(["-o", str(binary)])
    execute("original-direct-rustc", command, work, report, env, cwd=ROOT / "codex-rs", timeout=180)
    copied = copy_frozen(binary, work / "original-retrieval-cli.frozen")
    proofs.extend((copied["source_identity"], copied["frozen_identity"]))
    report["original_compilation"] = {
        "source_revision": REVISION, "types_source_revision": TYPES_REVISION, "types_features": [], "rustc": str(rustc),
        "rustc_version": version, "cargo": str(cargo),
        "cargo_lock": record(ROOT / "codex-rs/Cargo.lock"),
        "dependency_freeze": record(work / "frozen-dependencies/report.json"),
        "binary": copied["frozen_identity"], "actual_original_rust_compiled": True,
        "candidate_decision_used_as_expected_oracle": False, "whole_original_crate_qualification": False}
    report["original_compilation"]["dependency_producer_Cargo_commands"] = 2
    report["original_compilation"]["direct_rustc_Cargo_commands"] = 0
    report["original_compilation"]["direct_rustc_command"] = report["commands"][-1]
    recheck(proofs)
    report["original_input_proofs"] = proofs
    return copied["frozen_identity"], proofs, env
