"""Frozen original Control apply, complete Results, and actual typed HIA callers."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import tomllib
import traceback

from prompt_portfolio_selection_compile_originals import identity, verify
from prompt_portfolio_selection_repo import checked_row, command, compiler, track
from prompt_local_shadow_encoding_dependencies import ORIGINAL_PACKAGES, REGISTRY, prepare_sha2
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = HERE / "fixtures/control_state_apply"
REVISION = "0da1f70e8f3e00b2dcd152c6ebb2c492c9e2f869"
TREE = "cf59c02c3ac289985625e60c7964acf247a2562a"
MODULE = "control_state_apply"
MANIFEST_SHA256 = "e8863e3457e354794f1358a27c6c936a0bfe61a8b473befd02b92c0ed6af9cd7"
ORIGINAL_LOCK_SHA256 = "fdd8a153087ebb0ee3d8f6d8d4a9e7d4a27148c5a94cf4ba314e56823a6443e9"
CUSTODY_ENV = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"
OWNER = "codex-rs/hepta-control-plane/src/lib.rs"
WRAPPERS = {"driver_main.rs.txt": "main.rs", "driver_types.rs.txt": "types/lib.rs",
            "driver_wire.rs.txt": "wire.rs"}
NATIVE_MODULE = b'#[cfg(feature = "hia-native")]\nmod state_apply_native;\n'
NATIVE_WRAPPER = (
    b'#[cfg(feature = "hia-native")]\npub fn apply(\n'
    b'    state: &ControlState,\n    intent: ControlIntent,\n'
    b') -> Result<(ControlState, ControlReceipt), Error> {\n'
    b'    state_apply_native::apply(state, intent)\n}\n\n'
)
DEFAULT_GUARD = b'#[cfg(not(feature = "hia-native"))]\n'
TAIL_START = b"use std::error::Error as StdError;\n"
TAIL_END = b'#[cfg(test)]\n#[path = "lib_tests.rs"]\nmod tests;'

def git(kind, spelling):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1",
           "GIT_NO_REPLACE_OBJECTS": "1"}
    result = subprocess.run(["git", "-C", str(ROOT), "cat-file", kind, spelling],
                            capture_output=True, timeout=60, env=env)
    assert result.returncode == 0, (kind, spelling, result.stderr.decode(errors="replace"))
    return result.stdout

def frozen_row(row, report):
    path = FIXTURE / row["fixture"]
    track(report, path)
    raw = path.read_bytes()
    assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    if "git_blob" in row:
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
    return raw

def current_control(original, report):
    path = ROOT / OWNER
    track(report, path)
    raw = path.read_bytes()
    assert raw.count(NATIVE_MODULE) == 1 and raw.count(NATIVE_WRAPPER) == 1
    assert raw.count(DEFAULT_GUARD) == 3
    restored = raw.replace(NATIVE_MODULE + b"\n", b"", 1)
    restored = restored.replace(NATIVE_WRAPPER, b"", 1).replace(DEFAULT_GUARD, b"")
    assert restored == original, "complete original lib differs after exact native-only projection"
    start = raw.index(TAIL_START)
    end = raw.index(TAIL_END, start)
    original_start = original.index(TAIL_START)
    original_end = original.index(TAIL_END, original_start)
    assert original[original_start:original_end].count(b"pub fn apply(") == 1
    return raw[start:end]

def write_materialized(directory, sources, report):
    rows = []
    for name, raw in sources.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        assert path.read_bytes() == raw
        rows.append(track(report, path))
    return rows

def admit_digest_helpers(original, report):
    path = ROOT / "hia/control_state_apply.hepta"
    track(report, path)
    def functions(raw):
        matches = list(re.finditer(rb"^fn ([A-Za-z0-9_]+)\(", raw, re.M))
        found = {}
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
            found[match.group(1).decode()] = raw[match.start():end].rstrip(b"\n") + b"\n"
        return found
    before = functions(original)
    after = functions(path.read_bytes())
    expected = {
    "compress_rounds_0_31": "ccf06f0a631b0261ee0ccbebf0c96596b59a2d11e5a05d227d2334e5e0737046",
    "compress_rounds_32_63": "145003eb81d214803168c4025068bd7bea6b2988efbd247c9c3ef5a27ad08f99",
    "expand": "9986d2386055e07768c233587d28378b682f3fcd52cc4880469579192916ce69",
    "initialize": "038519d991847d0cd7cdf80d84d6758ba8ef4ed9c9e0e035ea8377999174e5e6"
}
    rows = {}
    for name, digest in expected.items():
        assert before[name] == after[name], ("standard SHA helper changed", name)
        assert hashlib.sha256(before[name]).hexdigest() == digest, name
        rows[name] = dict(bytes=len(before[name]), sha256=digest, byte_equal=True,
            scope="Exact function definition with one terminal LF; inter-function empty separators excluded.")
    report["native_standard_sha_helpers"] = rows

def frozen_sources(work, report):
    path = FIXTURE / "manifest.json"
    track(report, path)
    raw_manifest = path.read_bytes()
    assert hashlib.sha256(raw_manifest).hexdigest() == MANIFEST_SHA256
    manifest = json.loads(raw_manifest)
    assert manifest["schema"] == "hia.control-state-apply-original-freeze.v1"
    assert (manifest["source_commit"], manifest["source_tree"]) == (REVISION, TREE)
    assert manifest["historical_qualification_transferred"] is False
    assert manifest["qualification_executed"] is False
    assert len(manifest["files"]) == 23 and len(manifest["slices"]) == 5
    commit = frozen_row(manifest["commit_record"], report)
    assert commit == git("commit", REVISION)
    assert hashlib.sha1(b"commit " + str(len(commit)).encode() + b"\0" + commit).hexdigest() == REVISION
    assert commit.splitlines()[0] == ("tree " + TREE).encode()
    files = {}
    for row in manifest["files"]:
        assert row["mode"] == "100644"
        raw = frozen_row(row, report)
        assert git("-t", REVISION + ":" + row["source_path"]) == b"blob\n"
        assert raw == git("blob", REVISION + ":" + row["source_path"])
        assert row["source_path"] not in files
        files[row["source_path"]] = raw
    blocks = {}
    for row in manifest["slices"]:
        raw = frozen_row(row, report)
        assert raw == files[row["source_path"]][row["byte_start"]:row["byte_end"]]
        assert row["name"] not in blocks
        blocks[row["name"]] = raw
    for name in ("bounded", "identity", "digest"):
        path = "codex-rs/hepta-types/src/" + name + ".rs"
        track(report, ROOT / path)
        assert (ROOT / path).read_bytes() == files[path], "primitive source changed"
    track(report, ROOT / "codex-rs/hepta-control-plane/src/lib_tests.rs")
    assert (ROOT / "codex-rs/hepta-control-plane/src/lib_tests.rs").read_bytes() == files[
        "codex-rs/hepta-control-plane/src/lib_tests.rs"]
    current = current_control(files[OWNER], report)
    admit_digest_helpers(files["hia/wire_digest.hepta"], report)
    original = files[OWNER]
    start = original.index(TAIL_START)
    end = original.index(TAIL_END, start)
    complete = original[start:end]
    assert complete == blocks["control_complete_tail.rs.txt"]
    for name in ("original_apply", "original_transition", "original_digest_state"):
        assert complete.count(blocks[name + ".rs.txt"]) == 1, name
    directory = work / "original-source"
    directory.mkdir()
    materialized = {"types/" + name + ".rs": files["codex-rs/hepta-types/src/" + name + ".rs"]
                    for name in ("bounded", "identity", "digest")}
    materialized["control.rs"] = complete
    for name, target in WRAPPERS.items():
        wrapper = FIXTURE / name
        track(report, wrapper)
        materialized[target] = wrapper.read_bytes()
    rows = write_materialized(directory, materialized, report)
    track(report, FIXTURE / "driver_admission.rs.txt")
    report["original_source_authority"] = manifest
    report["original_materialization"] = {
        "files": rows, "exact_original_complete_types_apply_transition_digest": True,
        "exact_original_error_enum_and_real_primitive_sources": True,
        "complete_default_library_projection_byte_equal": True,
        "original_crate_tests_byte_equal": True,
        "digest_computations": "Unmodified original Digest32 with the complete locked sha2 implementation.",
        "scope": "Complete original apply Results and state/receipt fields. Full owners remain separate gates.",
        "authority_boundary": "Only actual sealed DENY_ALL is constructible.",
    }
    return directory, files["codex-rs/Cargo.lock"], current

def python_closure(starts):
    pending = list(starts)
    seen = set()
    while pending:
        path = pending.pop().resolve(strict=True)
        if path in seen:
            continue
        seen.add(path)
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                local = HERE / (name.replace(".", "/") + ".py")
                if local.is_file() and local not in seen:
                    pending.append(local)
    return seen

def prepare(args, work, report):
    native = args.library_dir.resolve(strict=True)
    native_inputs(native / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    build = json.loads((native / "build.json").read_bytes())
    assert MODULE in build["modules"]
    contract_path = ROOT / "hia/control_state_apply.buffer_contract.json"
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.control-state-apply-buffer-contract.v1"
    assert contract["module"] == MODULE and contract["borrowed_buffer_capacity"] == 1048576
    assert (contract["reference"]["revision"], contract["reference"]["tree"]) == (REVISION, TREE)
    assert hashlib.sha256((FIXTURE / "manifest.json").read_bytes()).hexdigest() == contract[
        "reference"]["manifest_sha256"]
    kernel = track(report, ROOT / "hia/control_state_apply.hepta")
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    assert (contract["request"]["bytes"], contract["reply"]["bytes"],
            contract["workspace_bytes"]) == (288, 576, 608)
    seen = set()
    for row in contract["qualification_inputs"]:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        assert row["path"] not in seen
        seen.add(row["path"])
        raw = checked_row(ROOT, row, report).read_bytes()
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
    required = {
        "hia/tests/control_state_apply_repo.py", "hia/tests/test_control_state_apply_abi.py",
        "hia/tests/control_state_apply_cases.py", "hia/tests/control_state_apply_protocol.py",
        "hia/tests/control_state_apply_reply_mutations.py", "hia/tests/borrowed_over_capacity_probe.py",
        "codex-rs/hepta-control-plane/src/state_apply_native.rs",
        "codex-rs/hepta-control-plane/src/state_apply_native_tests.rs", OWNER,
        "codex-rs/hepta-control-plane/Cargo.toml", "codex-rs/hepta-control-plane/BUILD.bazel",
        "codex-rs/hepta-control-plane/src/lib_tests.rs", "codex-rs/Cargo.lock",
        "codex-rs/utils/hia-native/src/control_state_apply.rs",
        "codex-rs/utils/hia-native/src/lib.rs", "codex-rs/utils/hia-native/src/borrowed.rs",
        "codex-rs/utils/hia-native/build.rs", "codex-rs/utils/hia-native/Cargo.toml",
        *{"hia/tests/fixtures/control_state_apply/" + name for name in
          (*WRAPPERS, "driver_admission.rs.txt", "manifest.json", "source.commit.raw")},
    }
    assert required <= seen, sorted(required - seen)
    for path in python_closure([Path(__file__), HERE / "test_control_state_apply_abi.py"]):
        assert str(path.relative_to(ROOT)) in seen, path
        track(report, path)
    rustc, env = compiler(args.rustc, work, report)
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(Path(rustc), host, report, record_inputs=True)
    before_path = work / "original-toolchain-before.json"
    before_path.write_text(json.dumps(before, indent=2) + "\n")
    report["original_toolchain"] = {"before": track(report, before_path), "unchanged": False}
    oracle, lock, current = frozen_sources(work, report)
    dep_fixture = work / "dependency-authority"
    dep_fixture.mkdir()
    lock_path = dep_fixture / "original_Cargo.lock"
    lock_path.write_bytes(lock)
    lock_row = track(report, lock_path)
    assert lock_row["sha256"] == ORIGINAL_LOCK_SHA256
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    packages = []
    for name, version in ORIGINAL_PACKAGES.items():
        row = locked[(name, version)]
        assert row["source"] == REGISTRY
        packages.append({"name": name, "version": version, "checksum": row["checksum"]})
    if args.require_sha2_custody:
        assert os.environ.get(CUSTODY_ENV), "explicit locked sha2 custody required; no Cargo fallback"
    report["dependency_mode"] = {
        "explicit_original_custody": bool(os.environ.get(CUSTODY_ENV)),
        "require_custody": args.require_sha2_custody, "original_lock_sha256": ORIGINAL_LOCK_SHA256,
        "original_packages_checked_against_this_lock": packages,
        "no_native_qualification_transferred": True,
    }
    sha2, deps = prepare_sha2(work, Path(rustc), host, dep_fixture,
        {"original_cargo_lock": lock_row, "sha2_packages": packages}, report,
        original_lock_sha256=ORIGINAL_LOCK_SHA256)
    libraries = []
    for filename, symbol in (("control_state_apply.so", "f0"),
                            ("libcodex_hia_control_state_apply.so", "codex_hia_control_state_apply")):
        libraries.append(dict(track(report, native / filename), symbol=symbol))
    report["qualification_inputs"] = contract["qualification_inputs"]
    return dict(rustc=rustc, env=env, oracle=oracle, deps=deps, sha2=sha2,
                libraries=libraries, native=native, toolchain_before=before,
                host=host, contract=contract, current_control=current)

def compile_originals(spec, work, report):
    output = work / "original-build"
    output.mkdir()
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        types = output / ("libtypes-" + name + ".rlib")
        binary = output / ("oracle-" + name)
        common = [spec["rustc"], "--edition=2024", "-C", "opt-level=" + opt,
                  "-C", "overflow-checks=" + checks, "-L", "dependency=" + str(spec["deps"])]
        command(common + ["--crate-name", "codex_hepta_types", "--crate-type", "rlib",
                          spec["oracle"] / "types/lib.rs", "--extern", "sha2=" + str(spec["sha2"]),
                          "-o", types], work, "original-types-" + name, report, spec["env"], 300)
        command(common + ["--crate-name", "control_state_apply_original",
                          spec["oracle"] / "main.rs", "--extern", "codex_hepta_types=" + str(types),
                          "-o", binary], work, "original-driver-" + name, report, spec["env"], 300)
        binaries[name] = dict(binary=track(report, binary), types=track(report, types),
                              opt_level=opt, overflow_checks=checks)
    report["original_profiles"] = binaries
    return binaries

def callers(spec, work, report, expected):
    current = work / "actual-current-source"
    current.mkdir()
    materialized = {"control.rs": spec["current_control"]}
    for name in ("main.rs", "wire.rs"):
        materialized[name] = (spec["oracle"] / name).read_bytes()
    native_source = ROOT / "codex-rs/hepta-control-plane/src/state_apply_native.rs"
    source_row = track(report, native_source)
    production = native_source.read_bytes()
    appendix = (FIXTURE / "driver_admission.rs.txt").read_bytes()
    materialized["state_apply_native.rs"] = production + b"\n" + appendix
    assert materialized["state_apply_native.rs"][:len(production)] == production
    copied = write_materialized(current, materialized, report)
    bridge_source = ROOT / "codex-rs/utils/hia-native/src/lib.rs"
    for path in (bridge_source, spec["native"] / "libcodex_hia_control_state_apply.a",
                 ROOT / "codex-rs/utils/hia-native/src/borrowed.rs",
                 ROOT / "codex-rs/utils/hia-native/src/control_state_apply.rs"):
        track(report, path)
    metadata = json.loads((work / "typed-admission-cases.json").read_bytes())
    admitted = bytes(int(row["expected_admitted"]) for row in metadata)
    results = {}
    for name, row in report["original_profiles"].items():
        verify(row["binary"])
        verify(row["types"])
        bridge = work / ("libcodex_utils_hia_native-" + name + ".rlib")
        binary = work / ("actual-caller-" + name)
        common = [spec["rustc"], "--edition=2024", "-C", "opt-level=" + row["opt_level"],
                  "-C", "overflow-checks=" + row["overflow_checks"],
                  "-L", "dependency=" + str(spec["deps"])]
        command(common + ["--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
            "--cfg", 'feature="hia-native"', "--cfg", 'feature="control-state-apply"',
            bridge_source, "-L", "native=" + str(spec["native"]),
            "-l", "static=codex_hia_control_state_apply", "-o", bridge],
            work, "actual-bridge-" + name, report, spec["env"], 300)
        track(report, bridge)
        command(common + ["--crate-name", "control_state_apply_actual_caller",
            "--cfg", 'feature="hia-native"', current / "main.rs",
            "--extern", "codex_hepta_types=" + row["types"]["path"],
            "--extern", "codex_utils_hia_native=" + str(bridge),
            "-L", "native=" + str(spec["native"]), "-o", binary],
            work, "actual-caller-compile-" + name, report, spec["env"], 300)
        track(report, binary)
        result = command([binary, "whole"], work, "actual-caller-run-" + name, report,
                         spec["env"], 60, stdin=work / "whole-object-input.bin")
        assert result.read_bytes() == expected, "complete state, receipt or original Result differs"
        admission = command([binary, "admission"], work, "actual-admission-run-" + name, report,
                            spec["env"], 60, stdin=work / "typed-admission-input.bin")
        assert admission.read_bytes() == admitted, "actual decoder accepted corruption or rejected an original reply"
        results[name] = dict(passed=True, binary=identity(binary), bridge=identity(bridge),
            complete_stream_bytes=len(expected), complete_stream_sha256=hashlib.sha256(expected).hexdigest(),
            coordinated_admission_cases=len(metadata), admission_output=identity(admission),
            admitted_positive=sum(admitted), rejected_negative=len(admitted) - sum(admitted))
    report["actual_current_source"] = copied
    report["actual_native_admission_source"] = dict(original=source_row,
        appended_test_bytes=1 + len(appendix), production_prefix_byte_identical=True,
        appended_test_sha256=hashlib.sha256(b"\n" + appendix).hexdigest())
    report["actual_safe_caller_profiles"] = results
    report["caller_scope"] = (
        "Exact current public apply wrapper and complete original state/intent/receipt/error types, "
        "real primitive sources, actual safe bridge and native adapter. Both Rust profiles compare "
        "every whole Result field. The unchanged private native decoder receives only a test-only "
        "appended probe; its standard host hash checks consistency but never replaces the native digest. "
        "Full owner and downstream product execution remain separate gates.")

def run(args, execute):
    destination = args.report.resolve()
    work = destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report = dict(schema="codex.hia.control-state-apply-abi.v1", passed=False, inputs={},
        original_revision=REVISION, original_tree=TREE, whole_product_qualified=False,
        whole_owner_migrated=False, writer_qualification=False, runtime_agentd_call_claimed=False,
        machine_code_execution=False, per_buffer_capacity=1048576, skipped=0, retries=0,
        original_rust_execution_timeout_seconds=60)
    started = time.monotonic()
    failure = None
    try:
        spec = prepare(args, work, report)
        binaries = compile_originals(spec, work, report)
        expected = execute(spec, binaries, work, report)
        report["raw_abi_passed"] = True
        callers(spec, work, report, expected)
        report["passed"] = True
    except BaseException as error:
        failure = error
        report.update(passed=False, error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    finally:
        if "original_toolchain" in report:
            try:
                before_row = report["original_toolchain"]["before"]
                verify(before_row)
                before = json.loads(Path(before_row["path"]).read_bytes())
                after = original_toolchain_snapshot(args.rustc.resolve(strict=True),
                    "x86_64-unknown-linux-gnu", report, record_inputs=False)
                path = work / "original-toolchain-after.json"
                path.write_text(json.dumps(after, indent=2) + "\n")
                report["original_toolchain"].update(after=track(report, path), unchanged=before == after)
                assert before == after, "original compiler or standard library changed"
            except BaseException as error:
                report["passed"] = False
                failure = failure or error
                report["toolchain_recheck_failure"] = dict(error=str(error), traceback=traceback.format_exc())
        try:
            assert recheck_inputs(report) is True, "source or native input changed"
        except BaseException as error:
            report["input_recheck_failure"] = dict(error_type=type(error).__name__,
                error=str(error), traceback=traceback.format_exc())
            report["passed"] = False
            failure = failure or error
        calls = work / "native-calls.jsonl"
        report["machine_code_execution"] = calls.is_file() and calls.stat().st_size > 0
        report["elapsed_seconds"] = time.monotonic() - started
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x") as stream:
            stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in
                     ("passed", "whole_object_cases", "native_call_total", "verified_native_calls")}, sort_keys=True))
