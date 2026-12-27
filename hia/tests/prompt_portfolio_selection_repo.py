"""Repository entry for the exact Prompt selection oracle and safe caller.

The component --spec route remains in test_prompt_portfolio_selection_abi.py.
This entry admits a complete current-locked native build before deriving its
local exact-input spec. It does not build HIA or replace the product owner gates.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
import tomllib
import traceback

from prompt_portfolio_selection_compile_originals import identity, verify
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = HERE / "fixtures/prompt_portfolio_selection"
MANIFEST = FIXTURE / "manifest.json"
REVISION = "feea324da4e46b22af16614e10872a248b11800a"
TREE = "bef9c475d7cd8b5412109e5d3779c7e67c0e12fc"
MODULE = "prompt_portfolio_selection"
BLOCKS = ("types", "selection", "request_validation", "receipt",
          "pair", "disposition", "id_encoding")
ASSEMBLY_PREFIX = (
    "// Exact feea source blocks; see original-blocks.json. No rewritten reference logic.\n"
    "use std::collections::BTreeSet;\n"
    "use codex_hepta_types::{AuthorityPosture, Digest32, FixedQ32, StableId};\n\n"
)
FAULTS = {
    "NativeError", "ReturnedLength", "UnknownPhase", "EarlyTerminal", "OutputEcho",
    "WorkspaceEcho", "FactorReadonly", "NextSequence", "UnknownDomainError",
    "NonProgressingEdges", "DuplicateDecision", "OutOfRangeDecision",
    "UnknownDisposition", "SelectedIndex", "SelectedCount", "GainOutOfRange",
    "TotalCostOverflow", "ReservedStatistics",
}


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    old = report["inputs"].get(str(path))
    assert old is None or old == row["sha256"], f"input changed: {path}"
    report["inputs"][str(path)] = row["sha256"]
    return row


def relative(root, text):
    value = Path(text)
    assert (not value.is_absolute() and value.parts and ".." not in value.parts
            and value.as_posix() == text), f"invalid relative input: {text}"
    path = (root / value).resolve(strict=True)
    assert path.is_relative_to(root.resolve(strict=True)), text
    return path


def checked_row(root, expected, report):
    path = relative(root, expected["path"])
    actual = track(report, path)
    assert all(actual[key] == expected[key] for key in ("bytes", "sha256")), expected["path"]
    if "git_blob" in expected:
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert blob == expected["git_blob"], expected["path"]
    return path


def clean_environment(rustc):
    env = dict(os.environ)
    for key in list(env):
        if (key.startswith(("HEPTA_", "CODEX_HIA_")) or key in
                ("HIA_SOURCE", "LD_PRELOAD", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                 "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS")):
            env.pop(key, None)
    # Retain the admitted private CARGO_HOME/RUSTUP_HOME/PATH and CODEX_SANDBOX.
    # The original +1.96.0 command must still reach its existing rustup proxy.
    env["RUSTC"] = str(rustc)
    env["CARGO_BUILD_JOBS"] = "1"
    env["CARGO_INCREMENTAL"] = "0"
    return env


def command(argv, work, name, report, env, timeout, stdin=None):
    argv = [str(value) for value in argv]
    stdout = work / (name + ".stdout")
    stderr = work / (name + ".stderr")
    assert not stdout.exists() and not stderr.exists(), name
    started = time.monotonic()
    result = None
    incoming = None
    row = {"argv": argv, "cwd": str(ROOT / "codex-rs"),
           "timeout_seconds": timeout, "retries": 0}
    try:
        if stdin is not None:
            incoming = Path(stdin).open("rb")
        result = subprocess.run(
            argv, cwd=ROOT / "codex-rs", env=env, stdin=incoming,
            capture_output=True, timeout=timeout)
        stdout.write_bytes(result.stdout)
        stderr.write_bytes(result.stderr)
        row["returncode"] = result.returncode
    except subprocess.TimeoutExpired as error:
        stdout.write_bytes(error.stdout or b"")
        stderr.write_bytes(error.stderr or b"")
        row.update(timed_out=True, error_type=type(error).__name__)
        raise
    finally:
        if incoming is not None:
            incoming.close()
        row["elapsed_seconds"] = time.monotonic() - started
        if stdout.is_file():
            row["stdout"] = track(report, stdout)
        if stderr.is_file():
            row["stderr"] = track(report, stderr)
        report.setdefault("repository_commands", []).append(row)
        (work / "repository-commands.json").write_text(
            json.dumps(report["repository_commands"], indent=2, sort_keys=True) + "\n")
    assert result is not None and result.returncode == 0, (name, row)
    return stdout


def compiler(rustc, work, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit actual rustc is required"
    rustc = rustc.resolve(strict=True)
    env = clean_environment(rustc)
    version = command([rustc, "--version", "--verbose"], work, "rustc-version",
                      report, env, 60).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    host = next(line.removeprefix("host: ") for line in version.splitlines()
                if line.startswith("host: "))
    assert host == "x86_64-unknown-linux-gnu", host
    sysroot = Path(command([rustc, "--print", "sysroot"], work, "rustc-sysroot",
                          report, env, 60).read_text().strip()).resolve(strict=True)
    paths = {rustc, (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(path) for path in paths)
    paths.update(p.resolve(strict=True) for p in
                 (sysroot / "lib/rustlib" / host / "lib").iterdir() if p.is_file())
    # Bind the actual Cargo selected by the preserved rustup command, as well
    # as its proxy. A compiler from another installed toolchain is rejected.
    selected_rustc = Path(command(
        ["rustup", "which", "--toolchain", "1.96.0", "rustc"],
        work, "rustup-rustc", report, env, 60).read_text().strip()).resolve(strict=True)
    selected_cargo = Path(command(
        ["rustup", "which", "--toolchain", "1.96.0", "cargo"],
        work, "rustup-cargo", report, env, 60).read_text().strip()).resolve(strict=True)
    assert selected_rustc == rustc, "rustup and explicit rustc do not agree"
    paths.add(selected_cargo)
    for tool in ("cargo", "rustup", "cc", "ld"):
        selected = shutil.which(tool)
        assert selected, f"required original tool is absent: {tool}"
        paths.add(Path(selected).resolve(strict=True))
    report["original_tool_inputs"] = [track(report, path) for path in sorted(paths)]
    report["original_rustc_version"] = version
    return rustc, env


def frozen_sources(work, report):
    track(report, MANIFEST)
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.prompt-portfolio-selection-original.v1"
    assert (manifest["revision"], manifest["tree"]) == (REVISION, TREE)
    files = {}
    for name, row in manifest["files"].items():
        files[name] = checked_row(ROOT, row, report).read_bytes()
    raw_commit = files["source_commit"]
    assert hashlib.sha1(b"commit " + str(len(raw_commit)).encode()
                        + b"\0" + raw_commit).hexdigest() == REVISION
    assert raw_commit.splitlines()[0] == ("tree " + TREE).encode()
    original = files["original_lib"]
    blocks = {}
    assert set(manifest["blocks"]) == set(BLOCKS)
    for name in BLOCKS:
        row = manifest["blocks"][name]
        block = checked_row(ROOT, row, report).read_bytes()
        assert block == original[row["byte_start"]:row["byte_end"]], name
        blocks[name] = block.decode()
    derived = ASSEMBLY_PREFIX + "\n".join(blocks[name] for name in BLOCKS)
    assert derived.encode() == files["original_selection"], "original assembly differs"
    original_root = work / "oracle"
    original_root.mkdir()
    materialized = []
    for name, destination in manifest["materialize"].items():
        value = Path(destination)
        assert not value.is_absolute() and ".." not in value.parts
        path = original_root / value
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(files[name])
        materialized.append(track(report, path))
    # caller_main.rs keeps the reviewed relative #[path] byte-for-byte.
    # Copy the current actual adapter there, not a stand-in implementation.
    adapter = ROOT / "codex-rs/hepta-prompt-optimizer/src/native_portfolio_selection.rs"
    track(report, adapter)
    staged_adapter = work / "source/codex-rs/hepta-prompt-optimizer/src/native_portfolio_selection.rs"
    staged_adapter.parent.mkdir(parents=True)
    staged_adapter.write_bytes(adapter.read_bytes())
    assert staged_adapter.read_bytes() == adapter.read_bytes()
    materialized.append(track(report, staged_adapter))
    report["original_source_authority"] = manifest
    report["original_materialized_inputs"] = materialized
    report["actual_adapter"] = track(report, adapter)
    return original_root, materialized, files["original_cargo_lock"]


def dependencies(work, rustc, env, original_lock, report):
    lock_path = ROOT / "codex-rs/Cargo.lock"
    track(report, lock_path)
    current = tomllib.loads(lock_path.read_text())
    frozen = tomllib.loads(original_lock.decode())
    locked = lambda lock: {
        (p["name"], p["version"], p.get("source"), p.get("checksum"))
        for p in lock["package"] if p.get("source")}
    assert locked(current) <= locked(frozen), "original external dependency lock drift"
    for name in ("codex-rs/Cargo.toml", "codex-rs/rust-toolchain.toml",
                 "codex-rs/hepta-types/Cargo.toml"):
        track(report, ROOT / name)
    target = work / "dependency-target"
    assert not target.exists(), "fresh original dependency target required"
    dependency_env = dict(env, CARGO_TARGET_DIR=str(target))
    path = command(
        ["cargo", "+1.96.0", "build", "--locked", "-p", "codex-hepta-types",
         "--no-default-features", "--lib", "--message-format=json"],
        work, "original-dependencies", report, dependency_env, 900)
    artifacts = []
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if (row.get("reason") == "compiler-artifact"
                and row.get("target", {}).get("name") == "sha2"):
            assert not row["profile"]["test"]
            candidates = [Path(p).resolve(strict=True) for p in row["filenames"]
                          if p.endswith(".rlib")]
            assert len(candidates) == 1
            assert candidates[0].is_relative_to(target.resolve(strict=True))
            artifacts.append((row, candidates[0]))
    assert len(artifacts) == 1, "missing or ambiguous actual sha2 Cargo artifact"
    artifact, sha2 = artifacts[0]
    directory = (target / "debug/deps").resolve(strict=True)
    assert sha2.parent == directory
    rows = []
    for path in sorted(directory.iterdir()):
        assert path.is_file() and not path.is_symlink(), path
        assert stat.S_ISREG(path.stat().st_mode), path
        rows.append(track(report, path))
    assert str(sha2) in {row["path"] for row in rows}
    report["original_dependency_artifact"] = artifact
    report["original_dependency_inputs"] = rows
    report["original_dependency_target"] = str(target)
    return directory, sha2, rows


def prepare(args, work, report):
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    build = json.loads((directory / "build.json").read_bytes())
    assert MODULE in build["modules"], "complete build lacks Prompt selection"
    contract_path = ROOT / "hia/prompt_portfolio_selection.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.prompt-portfolio-selection-buffer-contract.v1"
    assert contract["module"] == MODULE
    kernel = track(report, ROOT / "hia/prompt_portfolio_selection.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (
        contract["source_bytes"], contract["source_sha256"])
    assert contract["borrowed_buffer_capacity"] == 1_048_576
    assert contract["reference"]["revision"] == REVISION
    assert contract["reference"]["tree"] == TREE
    seen = set()
    assert isinstance(contract["qualification_inputs"], list) and contract["qualification_inputs"]
    for row in contract["qualification_inputs"]:
        assert row["path"] not in seen, "duplicate qualification input"
        seen.add(row["path"])
        checked_row(ROOT, row, report)
    report["qualification_inputs"] = contract["qualification_inputs"]
    for path in (
        Path(__file__), HERE / "test_prompt_portfolio_selection_abi.py",
        HERE / "prompt_portfolio_selection_compile_originals.py",
        HERE / "prompt_portfolio_selection_cases.py",
        HERE / "prompt_portfolio_selection_protocol.py", HERE / "test_network_host_abi.py",
        ROOT / "codex-rs/utils/hia-native/src/lib.rs",
        ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
        ROOT / "codex-rs/utils/hia-native/src/prompt_portfolio_selection.rs"):
        track(report, path)
    rustc, env = compiler(args.rustc, work, report)
    oracle_root, oracle_inputs, original_lock = frozen_sources(work, report)
    deps, sha2, dependency_inputs = dependencies(
        work, rustc, env, original_lock, report)
    libraries = []
    for filename, symbol in (
        ("prompt_portfolio_selection.so", "f0"),
        ("libcodex_hia_prompt_portfolio_selection.so", "codex_hia_prompt_portfolio_selection")):
        row = track(report, directory / filename)
        libraries.append(dict(row, symbol=symbol))
    spec = {
        "execution_authorized": True,
        "output": str(work),
        "oracle_root": str(oracle_root),
        "oracle_inputs": oracle_inputs,
        "dependency_directory": str(deps),
        "sha2_rlib": str(sha2),
        "dependency_inputs": dependency_inputs,
        "rustc": identity(rustc),
        "libraries": libraries,
        "all_inputs": [identity(path) for path in sorted(report["inputs"])],
    }
    spec_path = work / "repository-derived-spec.json"
    spec_path.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n")
    report["repository_derived_spec"] = track(report, spec_path)
    report["library_dir"] = str(directory)
    return spec, env


def callers(spec, env, work, report):
    directory = Path(report["library_dir"])
    root = Path(spec["oracle_root"])
    rustc = Path(spec["rustc"]["path"])
    bridge_source = ROOT / "codex-rs/utils/hia-native/src/lib.rs"
    archive = directory / "libcodex_hia_prompt_portfolio_selection.a"
    track(report, archive)
    build_report = json.loads((work / "original-build/report.json").read_bytes())
    assert build_report["passed"] is True
    results = {}
    expected = (work / "checked.stdout").read_bytes()
    assert expected == (work / "optimized.stdout").read_bytes()
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        original_binary = build_report["binaries"][name]
        verify(original_binary)
        track(report, original_binary["path"])
        types = work / "original-build" / ("libtypes-" + name + ".rlib")
        track(report, types)
        bridge = work / ("libcodex_utils_hia_native-" + name + ".rlib")
        binary = work / ("actual-caller-" + name)
        common = [rustc, "--edition=2024", "-C", "opt-level=" + opt,
                  "-C", "overflow-checks=" + checks,
                  "-L", "dependency=" + spec["dependency_directory"]]
        command(
            common + ["--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
                      "--cfg", 'feature="hia-native"',
                      "--cfg", 'feature="prompt-portfolio-selection"',
                      bridge_source, "-L", "native=" + str(directory),
                      "-l", "static=codex_hia_prompt_portfolio_selection", "-o", bridge],
            work, "actual-bridge-" + name, report, env, 300)
        track(report, bridge)
        command(common + ["--crate-name", "prompt_selection_actual_caller",
                          root / "caller_main.rs",
                          "--extern", "codex_hepta_types=" + str(types),
                          "--extern", "codex_utils_hia_native=" + str(bridge),
                          "-L", "native=" + str(directory), "-o", binary],
                work, "actual-caller-compile-" + name, report, env, 300)
        track(report, binary)
        output = command([binary], work, "actual-caller-run-" + name,
                         report, env, 60, stdin=work / "original-input.bin")
        assert output.read_bytes() == expected, "actual caller full result stream differs"
        stderr = (work / ("actual-caller-run-" + name + ".stderr")).read_text()
        found = re.findall(r"^caller_fault_passed=([A-Za-z]+);callbacks=\d+;receipt_returned=false$",
                           stderr, re.MULTILINE)
        assert len(found) == len(FAULTS) and set(found) == FAULTS, found
        assert stderr.splitlines().count("safe_bridge_capacity_guards_passed=3") == 1
        results[name] = {
            "passed": True, "binary": identity(binary), "bridge": identity(bridge),
            "full_result_sha256": hashlib.sha256(expected).hexdigest(),
            "full_result_bytes": len(expected), "faults": sorted(found),
            "safe_bridge_capacity_guards": 3,
            "actual_adapter": report["actual_adapter"],
        }
    report["actual_safe_caller_profiles"] = results
    report["caller_scope"] = (
        "The actual current adapter and safe FFI bridge with exact frozen original "
        "request validation and result types; full typed streams, 18 transport "
        "faults and 3 bridge capacity guards per profile. This does not claim "
        "the public graph validation or Agentd port owner suites were executed.")
    for row in spec["all_inputs"]:
        verify(row)


def run_repository(args, execute):
    assert args.library_dir is not None and args.rustc is not None and args.report is not None
    assert args.build_profile == "current-locked"
    destination = args.report.resolve()
    work = destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists(), "fresh report and work directory required"
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "codex.hia.prompt-portfolio-selection-abi.v1",
        "passed": False, "inputs": {}, "original_revision": REVISION,
        "machine_code_execution": False, "writer_qualification": False,
        "whole_product_qualified": False,
        "arbitrary_unbounded_private_set_domain": False,
        "per_buffer_capacity": 1_048_576, "skipped": 0, "retries": 0,
        "original_rust_execution_timeout_seconds": 60,
    }
    started = time.monotonic()
    failure = None
    try:
        spec, env = prepare(args, work, report)
        execute(spec, work, report)
        report["raw_abi_passed"] = report["passed"]
        report["passed"] = False
        callers(spec, env, work, report)
        report["passed"] = True
    except BaseException as error:
        failure = error
        report.update(passed=False, error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    finally:
        try:
            assert recheck_inputs(report) is True, "source or native input changed"
        except BaseException as error:
            report["input_recheck_failure"] = {
                "error_type": type(error).__name__, "error": str(error),
                "traceback": traceback.format_exc(),
            }
            report["passed"] = False
            if failure is None:
                failure = error
        evidence = work / "native-calls.jsonl"
        report["machine_code_execution"] = evidence.is_file() and evidence.stat().st_size > 0
        report["native_call_total"] = sum(report.get("native_calls", {}).values())
        report["elapsed_seconds"] = time.monotonic() - started
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x") as stream:
            stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in
                      ("passed", "typed_cases", "native_call_total")}, sort_keys=True))
