"""Current native admission, complete original Rust, and the actual planner caller."""
import hashlib
import json
import os
from pathlib import Path
import time
import traceback

from control_candidate_digest_originals import (
    CUSTODY_ENV, FIXTURE_REL, MANIFEST_SHA, REVISION, TREE, _frozen, run_originals,
)
from control_candidate_digest_protocol import capture_rows, split_records
from control_candidate_digest_reply_mutations import write_admission
from prompt_portfolio_selection_compile_originals import identity, verify
from prompt_portfolio_selection_repo import checked_row, clean_environment, command, track
from intuition_request_admission_oracle import original_toolchain_snapshot
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = ROOT / FIXTURE_REL
MODULE = "control_candidate_digest"
CALLER_MODULES = (
    "control_prepare_plan",
    "control_ndu_binding",
    "control_finalize",
    "control_collect_snapshot",
    "control_grant_requests",
    "control_owner_set_digest",
    "control_grant_request_digest",
    "control_prepared_plan_digest",
    "control_ndu_evaluation_digest",
    "control_snapshot_digest",
    "control_plan_receipt_digest",
    "control_candidate_digest",
)
OWNER_PATTERNS = (
    "planner*.rs",
    "snapshot_native*.rs",
    "ndu_binding*.rs",
    "finalize*.rs",
    "grant_requests_native*.rs",
    "owner_set_digest_native*.rs",
    "grant_request_digest_native*.rs",
    "prepared_plan_digest_native*.rs",
    "ndu_evaluation_digest_native*.rs",
    "snapshot_digest_native*.rs",
    "plan_receipt_digest_native*.rs",
    "candidate_digest_native*.rs",
)
SUPPORT = (
    "control_candidate_digest_originals.py",
    "control_candidate_digest_cases.py",
    "control_candidate_digest_protocol.py",
    "control_candidate_digest_raw.py",
    "control_candidate_digest_repo.py",
    "test_control_candidate_profile_admission.py",
    "control_candidate_digest_reply_mutations.py",
    "control_candidate_digest_native_probe.py",
    "test_control_candidate_digest_abi.py",
    "control_digest_stream_evidence.py",
    "control_digest_default_projection.py",
    "control_candidate_digest_boundaries.py",
    "prompt_portfolio_selection_repo.py",
    "prompt_portfolio_selection_compile_originals.py",
    "test_prompt_portfolio_selection_abi.py",
    "test_network_host_abi.py",
    "borrowed_over_capacity_probe.py",
    "prompt_local_shadow_encoding_dependencies.py",
    "prompt_local_shadow_encoding_dependency_custody.py",
    "intuition_request_admission_dependencies.py",
    "intuition_request_admission_oracle.py",
)
ACTUAL_FILES = {
    "driver_actual.rs.txt": "main.rs",
    "driver_actual_bridge.rs.txt": "driver_actual_bridge.rs",
    "driver_admission_probe.rs.txt": "driver_admission_probe.rs",
}

def admit_default_projection(report):
    from control_digest_default_projection import admit
    admit(ROOT, FIXTURE, MANIFEST_SHA, report)

def frozen_sources(work, report):
    """Static original admission; never compile or run an oracle here."""
    result = _frozen(ROOT, ROOT, work, report, checked_row, track)
    admit_default_projection(report)
    return result

def admit_memory_profile(build, contract, lock):
    """Bind the candidate ABI to its profile and the complete canonical profile map."""
    profile = "candidate-owned-slice-extents-v1"
    assert contract["memory_profile"]["name"] == profile
    assert contract["memory_profile"]["maximum_buffer_extent"] == (1 << 63) - 1
    assert contract["native_calling_convention"] == "borrowed-buffers-u32-v1"
    expected_profiles = lock.get("memory_profiles")
    assert isinstance(expected_profiles, dict)
    assert build["toolchain"].get("memory_profiles") == expected_profiles
    assert set(expected_profiles) <= set(build["modules"])
    assert expected_profiles.get(MODULE) == profile
    assert build["toolchain"]["borrowed_buffer_capacity"] == 1_048_576
    assert build["modules"][MODULE]["memory_profile"] == profile
    assert build["modules"][MODULE]["entry_profile"] == "borrowed-buffers-u32-v1"
    assert build["build_mode"] != "seed-only"

def prepare(args, work, report):
    native = args.library_dir.resolve(strict=True)
    native_inputs(native / "network_host.so", ROOT / "hia/network_host.hepta",
                  args.build_profile, report)
    build = json.loads((native / "build.json").read_bytes())
    assert set(CALLER_MODULES) <= set(build["modules"])
    contract_path = ROOT / ("hia/" + MODULE + ".buffer_contract.json")
    track(report, contract_path)
    contract = json.loads(contract_path.read_bytes())
    assert contract["schema"] == "codex.hia.control-candidate-digest-buffer-contract.v1"
    assert contract["module"] == MODULE
    lock_path = ROOT / "hia/toolchain.json"
    track(report, lock_path)
    lock = json.loads(lock_path.read_bytes())
    admit_memory_profile(build, contract, lock)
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
    assert {
        "hia/build.py", "hia/toolchain.json",
        "codex-rs/utils/hia-native/src/control_candidate_digest_tests.rs",
        "codex-rs/hepta-control-plane/src/candidate_digest_native_tests.rs",
    } <= seen
    for name in SUPPORT:
        track(report, HERE / name)
    for name in (*ACTUAL_FILES, "planner-append.rs.txt", "typed-append.rs.txt", "native-wrapper.rs.txt"):
        track(report, FIXTURE / name)
        assert str((FIXTURE / name).relative_to(ROOT)) in seen
    assert os.environ.get(CUSTODY_ENV), "explicit original dependency custody required"
    original_work = work / "originals"
    input_path, expected = run_originals(original_work, args.rustc, report,
                                         repo=ROOT, fixture_repo=ROOT)
    assert report["original_candidate_passed"] is True and report["original_profiles_equal"] is True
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
    assert owner / "planner.rs" in selected and owner / "candidate_digest_native.rs" in selected
    copied = []
    for path in sorted(selected):
        raw = path.read_bytes()
        original = track(report, path)
        append = b""
        if path.name == "planner.rs":
            append = (FIXTURE / "planner-append.rs.txt").read_bytes()
        elif path.name == "candidate_digest_native.rs":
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
    defaults = {}
    first_capture = None
    first_admission = None
    for name, row in report["original_profiles"].items():
        verify(row["binary"]); verify(row["types"])
        bridge = work / ("libcodex_utils_hia_native-" + name + ".rlib")
        binary = work / ("actual-caller-" + name)
        common = [spec["rustc"], "--edition=2024", "-C", "opt-level=" + row["opt_level"],
                  "-C", "overflow-checks=" + row["overflow_checks"],
                  "-L", "dependency=" + str(spec["deps"])]
        default_binary = work / ("actual-default-caller-" + name)
        command(common + ["--crate-name", "control_candidate_digest_actual_default",
                          current / "main.rs", "--extern",
                          "codex_hepta_types=" + row["types"]["path"], "-o", default_binary],
                work, "actual-default-compile-" + name, report, spec["env"], 300)
        track(report, default_binary)
        default_output = command([default_binary, "candidate"], work,
                                 "actual-default-candidate-" + name, report, spec["env"], 60,
                                 stdin=spec["input"])
        assert default_output.read_bytes() == spec["expected"].read_bytes(), "complete current default digest stream differs"
        defaults[name] = dict(
            passed=True, binary=identity(default_binary),
            complete_stream_bytes=default_output.stat().st_size,
            complete_stream_sha256=hashlib.sha256(default_output.read_bytes()).hexdigest(),
            hia_native=False, original_cases=len(cases),
            optimization=row["opt_level"], overflow_checks=row["overflow_checks"])
        command(common + ["--crate-name", "codex_utils_hia_native", "--crate-type", "rlib",
                          "--cfg", 'feature="hia-native"'] + features + [
                          bridge_source, "-L", "native=" + str(spec["native"])] + archives + ["-o", bridge],
                work, "actual-bridge-" + name, report, spec["env"], 300)
        track(report, bridge)
        command(common + ["--crate-name", "control_candidate_digest_actual_caller",
                          "--cfg", 'feature="hia-native"', current / "main.rs",
                          "--extern", "codex_hepta_types=" + row["types"]["path"],
                          "--extern", "codex_utils_hia_native=" + str(bridge),
                          "-L", "native=" + str(spec["native"]), "-o", binary],
                work, "actual-caller-compile-" + name, report, spec["env"], 300)
        track(report, binary)
        result = command([binary, "candidate"], work, "actual-candidate-" + name,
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
    report["actual_current_default_profiles"] = defaults
    report["actual_current_profiles"] = {
        **{"native-" + key: value for key, value in results.items()},
        **{"default-" + key: value for key, value in defaults.items()},
    }
    report["actual_current_default_and_native_equal"] = True
    report["actual_caller_native_modules"] = list(CALLER_MODULES)
    report["typed_admission"] = {
        key: results["checked"][key] for key in
        ("positive_admission", "negative_admission", "coordinated_admission_cases")
    }
    report["actual_captures_equal"] = True
    report["actual_admission_inputs_equal"] = True
    report["caller_scope"] = (
        "The complete actual current planner::digest_candidates is compiled and executed "
        "under default/native checked/optimized profiles. Every complete 3261-object stream "
        "equals both independent frozen Rust profiles. Native capture uses the real private "
        "request constructor, dedicated fixed-symbol safe Rust bridge, actual whole workspace "
        "and production admit function. Two required workspaces and thirteen source cases "
        "exceed 1MiB in each native profile. All reply mutations keep the caller-derived "
        "expected count, canonical size and workspace extent unchanged. Twelve actual native "
        "modules close the whole planner linkage; this does not establish execution of the "
        "other operations or an owner suite. The native production path performs no host "
        "canonical encoding, sorting, hash or fallback. Private-workspace consistency does "
        "not authenticate jointly forged digest copies, arbitrary external memory or unused "
        "temporary sort tables.")


def run(args, execute):
    destination = args.report.resolve()
    work = destination.with_suffix(".originals")
    assert not destination.exists() and not work.exists()
    assert not destination.is_relative_to(ROOT) and not work.is_relative_to(ROOT)
    work.mkdir(parents=True)
    report = dict(schema="codex.hia.control-candidate-digest-abi.v1", passed=False, inputs={},
                  original_revision=REVISION, original_tree=TREE,
                  whole_owner_migrated=False, whole_product_qualified=False,
                  writer_qualification=False, runtime_agentd_call_claimed=False,
                  machine_code_execution=False, skipped=0, retries=0,
                  memory_profile="candidate-owned-slice-extents-v1",
                  maximum_actual_slice_extent=(1 << 63) - 1,
                  original_generic_buffer_capacity=1_048_576,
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
        observations = []
        for directory in ("native-original-streams", "native-boundaries"):
            path = work / directory / "report.json"
            if path.is_file():
                try:
                    value = json.loads(path.read_bytes())
                    observations.append(dict(report=identity(path),
                        native_attempts=value["native_attempts"], passed=value["passed"]))
                except BaseException as error:
                    report["passed"] = False; failure = failure or error
                    report["native_observation_failure"] = dict(error=str(error), traceback=traceback.format_exc())
        report["native_execution_observations"] = observations
        report["machine_code_execution"] = any(row["native_attempts"] > 0 for row in observations)
        report["elapsed_seconds"] = time.monotonic() - started
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x") as stream:
            stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if failure is not None:
        raise failure
    print(json.dumps({key: report[key] for key in
                      ("passed", "whole_object_cases", "native_call_total", "verified_native_calls")},
                     sort_keys=True))
