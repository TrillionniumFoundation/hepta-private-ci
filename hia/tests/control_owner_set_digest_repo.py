"""Current native admission, complete original Rust, and the actual planner caller."""
import hashlib
import json
import os
from pathlib import Path
import time
import traceback

from control_owner_set_digest_originals import (
    CUSTODY_ENV, FIXTURE_REL, MANIFEST_SHA, REVISION, TREE, _frozen, run_originals,
)
from control_owner_set_digest_protocol import capture_rows, split_records
from control_owner_set_digest_reply_mutations import write_admission
from prompt_portfolio_selection_compile_originals import identity, verify
from prompt_portfolio_selection_repo import checked_row, clean_environment, command, track
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = ROOT / FIXTURE_REL
MODULE = "control_owner_set_digest"
CALLER_MODULES = (
    "control_prepare_plan", "control_ndu_binding", "control_finalize",
    "control_collect_snapshot", "control_grant_requests", MODULE,
)
OWNER_PATTERNS = (
    "planner*.rs", "snapshot_native*.rs", "ndu_binding*.rs", "finalize*.rs",
    "grant_requests_native*.rs", "owner_set_digest_native*.rs",
)
SUPPORT = (
    "control_owner_set_digest_originals.py", "control_owner_set_digest_cases.py",
    "control_owner_set_digest_protocol.py", "control_owner_set_digest_raw.py",
    "control_owner_set_digest_repo.py", "control_owner_set_digest_reply_mutations.py",
    "test_control_owner_set_digest_abi.py",
    "prompt_portfolio_selection_repo.py", "prompt_portfolio_selection_compile_originals.py",
    "test_prompt_portfolio_selection_abi.py", "test_network_host_abi.py",
    "borrowed_over_capacity_probe.py",
    "prompt_local_shadow_encoding_dependencies.py",
    "prompt_local_shadow_encoding_dependency_custody.py",
    "intuition_request_admission_dependencies.py", "intuition_request_admission_oracle.py",
)
ACTUAL_FILES = {
    "driver_actual.rs.txt": "main.rs",
    "driver_actual_bridge.rs.txt": "owner_set_actual_driver_bridge.rs",
    "driver_admission_probe.rs.txt": "owner_set_digest_admission_probe.rs",
}

def admit_default_projection(report):
    manifest_path = FIXTURE / "manifest.json"
    assert track(report, manifest_path)["sha256"] == MANIFEST_SHA
    manifest = json.loads(manifest_path.read_bytes())
    planner_path = "codex-rs/hepta-control-plane/src/planner.rs"
    original = checked_row(ROOT, manifest["files"][planner_path], report).read_bytes()
    current_path = ROOT / planner_path
    track(report, current_path)
    wrapper_path = FIXTURE / "native-wrapper.rs.txt"
    track(report, wrapper_path)
    wrapper = wrapper_path.read_bytes()
    current = current_path.read_bytes()
    assert wrapper and current.count(wrapper) == 1
    assert current.replace(wrapper, b"", 1) == original, "complete default planner projection differs"
    for source in manifest["types_source_paths"]:
        raw = checked_row(ROOT, manifest["files"][source], report).read_bytes()
        track(report, ROOT / source)
        assert (ROOT / source).read_bytes() == raw, "current default type differs from original"
    report["complete_current_default_planner_projection_equal"] = True
    report["complete_current_default_types_equal"] = True

def frozen_sources(work, report):
    """Static original admission; never compile or run an oracle here."""
    result = _frozen(ROOT, ROOT, work, report, checked_row, track)
    admit_default_projection(report)
    return result

def prepare(args, work, report):
    native = args.library_dir.resolve(strict=True)
    native_inputs(native / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    build = json.loads((native / "build.json").read_bytes())
    assert set(CALLER_MODULES) <= set(build["modules"])
    contract_path = ROOT / ("hia/" + MODULE + ".buffer_contract.json")
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.control-owner-set-digest-buffer-contract.v1"
    assert contract["module"] == MODULE and contract["borrowed_buffer_capacity"] == 1_048_576
    assert (contract["reference"]["revision"], contract["reference"]["tree"]) == (REVISION, TREE)
    assert contract["reference"]["manifest_sha256"] == MANIFEST_SHA
    kernel = track(report, ROOT / ("hia/" + MODULE + ".hepta"))
    assert (kernel["bytes"], kernel["sha256"]) == (contract["source_bytes"], contract["source_sha256"])
    seen = set()
    for row in contract["qualification_inputs"]:
        assert set(row) == {"path", "bytes", "sha256", "git_blob"}
        assert row["path"] not in seen
        seen.add(row["path"])
        checked_row(ROOT, row, report)
    assert {"hia/tests/" + name for name in SUPPORT} <= seen
    assert {"codex-rs/utils/hia-native/src/" + name + ".rs" for name in CALLER_MODULES} <= seen
    for name in SUPPORT:
        track(report, HERE / name)
    for name in (*ACTUAL_FILES, "planner-append.rs.txt", "typed-append.rs.txt", "native-wrapper.rs.txt"):
        track(report, FIXTURE / name)
        assert str((FIXTURE / name).relative_to(ROOT)) in seen
    assert os.environ.get(CUSTODY_ENV), "explicit original dependency custody required"
    original_work = work / "originals"
    input_path, expected = run_originals(original_work, args.rustc, report,
                                         repo=ROOT, fixture_repo=ROOT)
    assert report["original_owner_set_passed"] is True and report["original_profiles_equal"] is True
    assert report["new_cargo_commands"] == 0 and report["sha2_stub_used"] is False
    assert report["sha2_dependency_mode"] == "verified-custody"
    admit_default_projection(report)
    deps = original_work / "original-dependency-closure"
    expected_deps = {Path(row["path"]).name for row in report["sha2_dependency_artifacts"]}
    assert len(expected_deps) == 11
    assert {path.name for path in deps.iterdir() if path.is_file()} == expected_deps
    for row in report["sha2_dependency_artifacts"]:
        assert Path(row["path"]).parent == deps
        verify(row)
    rustc = args.rustc.resolve(strict=True)
    before_row = report["original_toolchain"]["before"]
    verify(before_row)
    before = json.loads(Path(before_row["path"]).read_bytes())
    assert Path(before["compiler"]["path"]).resolve(strict=True) == rustc
    libraries = [
        dict(track(report, native / filename), symbol=symbol)
        for filename, symbol in (
            (MODULE + ".so", "f0"), ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE))
    ]
    report["qualification_inputs"] = contract["qualification_inputs"]
    return dict(native=native, libraries=libraries, contract=contract,
                rustc=rustc, env=clean_environment(rustc), deps=deps,
                input=input_path, expected=expected)

def callers(spec, work, report, cases, digests):
    current = work / "actual-current-source"
    current.mkdir()
    owner = ROOT / "codex-rs/hepta-control-plane/src"
    selected = set()
    for pattern in OWNER_PATTERNS:
        selected.update(owner.glob(pattern))
    assert owner / "planner.rs" in selected and owner / "owner_set_digest_native.rs" in selected
    copied = []
    for path in sorted(selected):
        raw = path.read_bytes()
        original = track(report, path)
        append = b""
        if path.name == "planner.rs":
            append = (FIXTURE / "planner-append.rs.txt").read_bytes()
        elif path.name == "owner_set_digest_native.rs":
            append = (FIXTURE / "typed-append.rs.txt").read_bytes()
        target = current / path.name
        target.write_bytes(raw + append)
        assert target.read_bytes()[:len(raw)] == raw
        copied.append(dict(original=original, copy=track(report, target),
                           production_prefix_byte_identical=True,
                           appended_test_bytes=len(append),
                           appended_test_sha256=hashlib.sha256(append).hexdigest()))
    for source, name in ACTUAL_FILES.items():
        raw = (FIXTURE / source).read_bytes()
        target = current / name
        target.write_bytes(raw)
        assert target.read_bytes() == raw
        copied.append(track(report, target))
    bridge_source = ROOT / "codex-rs/utils/hia-native/src/lib.rs"
    track(report, bridge_source)
    track(report, bridge_source.parent / "borrowed.rs")
    for module in CALLER_MODULES:
        track(report, bridge_source.parent / (module + ".rs"))
        track(report, spec["native"] / ("libcodex_hia_" + module + ".a"))
    features = [part for module in CALLER_MODULES for part in
                ("--cfg", 'feature="' + module.replace("_", "-") + '"')]
    archives = [part for module in CALLER_MODULES for part in
                ("-l", "static=codex_hia_" + module)]
    results = {}
    first_capture = None
    first_admission = None
    for name, row in report["original_profiles"].items():
        verify(row["binary"]); verify(row["types"])
        bridge = work / ("libcodex_utils_hia_native-" + name + ".rlib")
        binary = work / ("actual-caller-" + name)
        common = [spec["rustc"], "--edition=2024", "-C", "opt-level=" + row["opt_level"],
                  "-C", "overflow-checks=" + row["overflow_checks"],
                  "-L", "dependency=" + str(spec["deps"])]
        command(common + ["--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
                          "--cfg", 'feature="hia-native"'] + features + [
                          bridge_source, "-L", "native=" + str(spec["native"])] + archives + ["-o", bridge],
                work, "actual-bridge-" + name, report, spec["env"], 300)
        track(report, bridge)
        command(common + ["--crate-name", "control_owner_set_actual_caller",
                          "--cfg", 'feature="hia-native"', current / "main.rs",
                          "--extern", "codex_hepta_types=" + row["types"]["path"],
                          "--extern", "codex_utils_hia_native=" + str(bridge),
                          "-L", "native=" + str(spec["native"]), "-o", binary],
                work, "actual-caller-compile-" + name, report, spec["env"], 300)
        track(report, binary)
        result = command([binary, "owners"], work, "actual-owners-" + name,
                         report, spec["env"], 60, stdin=spec["input"])
        assert result.read_bytes() == spec["expected"].read_bytes(), "complete current planner digest stream differs"
        capture = command([binary, "capture"], work, "actual-capture-" + name,
                          report, spec["env"], 60, stdin=spec["input"])
        frames, selected_samples = capture_rows(capture.read_bytes(), cases, digests)
        capture_sha = hashlib.sha256(capture.read_bytes()).hexdigest()
        assert first_capture is None or first_capture == capture_sha
        first_capture = capture_sha
        mutation_path = work / ("typed-admission-" + name + ".bin")
        expected_admission, metadata = write_admission(mutation_path, frames, selected_samples)
        track(report, mutation_path)
        metadata_path = work / ("typed-admission-" + name + ".json")
        metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
        track(report, metadata_path)
        required = spec["contract"]["typed_admission"]
        assert metadata["positive"] == required["positive_per_profile"]
        assert metadata["negative"] == required["negative_per_profile"]
        assert metadata["selected_actual_frames"] == required["selected_actual_frames"]
        admission = command([binary, "admit"], work, "actual-admission-" + name,
                            report, spec["env"], 60, stdin=mutation_path)
        admitted = split_records(admission.read_bytes())
        assert all(len(value) == 1 for value in admitted)
        assert b"".join(admitted) == expected_admission, "actual private reply admission differs"
        assert first_admission is None or first_admission == metadata["input_sha256"]
        first_admission = metadata["input_sha256"]
        results[name] = dict(
            passed=True, binary=identity(binary), bridge=identity(bridge),
            complete_stream_bytes=result.stat().st_size,
            complete_stream_sha256=hashlib.sha256(result.read_bytes()).hexdigest(),
            capture=identity(capture), captured_native_calls=len(frames),
            positive_admission=metadata["positive"], negative_admission=metadata["negative"],
            coordinated_admission_cases=metadata["cases"], admission_output=identity(admission),
            admission_input=identity(mutation_path), admission_metadata=identity(metadata_path))
    report["actual_current_source"] = copied
    report["actual_safe_caller_profiles"] = results
    report["actual_caller_native_modules"] = list(CALLER_MODULES)
    report["typed_admission"] = {
        key: results["checked"][key] for key in
        ("positive_admission", "negative_admission", "coordinated_admission_cases")
    }
    report["actual_captures_equal"] = True
    report["actual_admission_inputs_equal"] = True
    report["caller_scope"] = (
        "Complete current planner::digest_owner_set through its real typed module and static "
        "native bridge. Every original list and real object order is preserved. The same input "
        "then captures all actual native Begin/Owner/Finish replies from fresh private workspaces "
        "and tests the actual private decoder; local expected metadata stays unchanged. "
        "A coherent forgery of both reply digest and private native hash state is not claimed "
        "authenticated. No host canonical encoding, hash, result repair or fallback is used "
        "in production. Six actual native modules close the full current planner linkage; "
        "linkage does not establish execution of the five other operations or an owner suite.")

def run(args, execute):
    destination = args.report.resolve()
    work = destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report = dict(schema="codex.hia.control-owner-set-digest-abi.v1", passed=False, inputs={},
                  original_revision=REVISION, original_tree=TREE,
                  whole_owner_migrated=False, whole_product_qualified=False,
                  writer_qualification=False, runtime_agentd_call_claimed=False,
                  machine_code_execution=False, skipped=0, retries=0,
                  per_buffer_capacity=1_048_576,
                  original_rust_compile_timeout_seconds=300,
                  original_rust_execution_timeout_seconds=60)
    started = time.monotonic()
    failure = None
    try:
        spec = prepare(args, work, report)
        cases, digests = execute(spec, work, report)
        callers(spec, work, report, cases, digests)
        report["passed"] = True
    except BaseException as error:
        failure = error
        report.update(passed=False, error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    finally:
        if "original_toolchain" in report:
            try:
                row = report["original_toolchain"]["before"]
                verify(row)
                before = json.loads(Path(row["path"]).read_bytes())
                after = original_toolchain_snapshot(args.rustc.resolve(strict=True),
                    "x86_64-unknown-linux-gnu", report, record_inputs=False)
                path = work / "complete-toolchain-after.json"
                path.write_text(json.dumps(after, indent=2) + "\n")
                report["complete_toolchain_after"] = track(report, path)
                assert before == after, "toolchain changed during actual native/caller gate"
            except BaseException as error:
                report["passed"] = False; failure = failure or error
                report["toolchain_recheck_failure"] = dict(error=str(error), traceback=traceback.format_exc())
        try:
            assert recheck_inputs(report) is True, "source/native/dependency input changed"
        except BaseException as error:
            report["passed"] = False; failure = failure or error
            report["input_recheck_failure"] = dict(error=str(error), traceback=traceback.format_exc())
        calls = work / "native-calls.jsonl"
        report["machine_code_execution"] = calls.is_file() and calls.stat().st_size > 0
        report["elapsed_seconds"] = time.monotonic() - started
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x") as stream:
            stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in
                      ("passed", "whole_object_cases", "native_call_total", "verified_native_calls")},
                     sort_keys=True))
