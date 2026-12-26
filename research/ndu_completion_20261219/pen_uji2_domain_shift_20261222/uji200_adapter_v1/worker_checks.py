"""Fixed UJI200 command cap; the original Owner and command verification are unchanged."""
from hashlib import sha256
from pathlib import Path
import json
import re
import time
import byte_inputs as bio
from byte_inputs import require, check_time, raw_file, file_identity, IO
from owned_command import run

RESERVATIONS = []
OBSERVED = []
BORROW_OBSERVED = []
RUNTIME_OBSERVED = {"passed": False, "actual_names": [], "passed_expected_names": []}
PROFILE_OBSERVED = {"passed": False, "actual_names": [], "passed_expected_names": []}
MEMORY_OBSERVED = {"passed": False, "status": "not_run", "actual_names": [],
                   "passed_expected_names": [], "test_result_observed": False, "first_error": None}
MEMORY_NAMES = (
    "model_worker::tests::ordinary_run_total_memory_boundary_includes_other_loaded_models",
    "model_worker::tests::ordinary_failed_run_total_memory_overrun_fences_the_worker",
    "model_worker::tests::ordinary_cancelled_run_keeps_no_dispatch_and_selected_residency",
)
PROFILE_NAMES = (
    "evaluator::tests::explicit_profile_invalid_weights_reject_in_every_candidate_branch",
    "evaluator::tests::explicit_profile_valid_weights_preserve_single_candidate_recommendations",
    "evaluator::tests::explicit_profile_scalarization_allows_a_nondominated_tradeoff",
    "evaluator::tests::explicit_profile_root_objective_uses_an_absolute_resource_ceiling",
    "owner::tests::explicit_profile_owner_rejects_invalid_weights_before_store_creation",
    "owner::tests::explicit_profile_owner_accepts_valid_single_axis_weights",
)
BORROW = (
    ("C01", "borrow_ok.rs", 0, None),
    ("C02", "borrow_mutation_rejected.rs", 1, "E0502"),
    ("C03", "borrow_escape_rejected.rs", 1, "E0515"),
    ("C04", "event_write_rejected.rs", 1, "E0594"),
)
RUNTIME_NAMES = (
    "observed_path_tests::observed_path_borrows_successful_events_and_keeps_all_gaps",
    "observed_path_tests::observed_path_does_not_log_pre_begin_rejections",
    "observed_path_tests::observed_path_retains_validator_failure_and_modeled_charge",
    "observed_path_tests::observed_path_keeps_unknown_terminal_and_does_not_retry",
)


def command(argv, cwd, env, logs, name, deadline, seconds, cap, meter, expected_exit=0, stdin=b"", stderr_cap=None):
    require(type(stdin) is bytes and len(stdin) <= 262144, "bounded_optional_native_stdin")
    require(stderr_cap is None or type(stderr_cap) is int and 0 <= stderr_cap <= cap,
            "optional_stderr_within_original_cap")
    require(len(RESERVATIONS) < 200, "two_hundred_fixed_UJI_commands")
    require(IO["read_bytes"] + cap <= bio.READ_CAP, "owner_read_reservation")
    bio.READ_CAP -= cap
    reservation = {"command": name, "unmetered_owner_stdout_read_upper_bytes": cap,
                   "actual_owner_stdout_bytes_if_returned": None}
    RESERVATIONS.append(reservation)
    item = {"name": name, "argv": argv, "expected_exit": expected_exit,
            "owner_exception": None, "receipt": None, "receipt_pin": None,
            "stdout_pin": None, "stderr_pin": None, "validation_error": None, "complete": False}
    OBSERVED.append(item)
    caught, returned = None, None
    try:
        returned = run(argv, cwd, env, logs, name, min(deadline, time.monotonic() + seconds),
            cap, stderr_limit=cap if stderr_cap is None else stderr_cap, stdin=stdin,
            disk_root=meter.assets, disk_limit=meter.aggregate_limit,
            disk_measure=meter)
    except BaseException as exc:
        caught = exc
        item["owner_exception"] = {"type": type(exc).__name__, "message": str(exc)}
    try:
        receipt_raw = raw_file(logs / (name + ".receipt.json"), deadline, 1024 ** 2)
        receipt = json.loads(receipt_raw)
        item["receipt"] = receipt
        item["receipt_pin"] = {"bytes": len(receipt_raw), "sha256": sha256(receipt_raw).hexdigest()}
        streams = {}
        for key in ("stdout", "stderr"):
            stream_cap = cap if key == "stdout" or stderr_cap is None else stderr_cap
            raw = raw_file(logs / (name + "." + key + ".bin"), deadline, stream_cap)
            pin = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
            require(pin["bytes"] == receipt["observed_bytes"][key] ==
                    receipt["retained_log_bytes"][key] and
                    pin["sha256"] == receipt["observed_sha256"][key], "complete_original_stream")
            item[key + "_pin"], streams[key] = pin, raw
        require(receipt["argv"] == argv and receipt["returncode"] == expected_exit and
                type(receipt["returncode"]) is int, "actual_expected_exit")
        require(all(receipt[k] is True for k in
                ("started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
                receipt["eof"] == {"stdout": True, "stderr": True} and
                receipt["cleanup_error"] is None and
                receipt["stdout_is_materialized_blob_stream"] is False, "closed_original_owner")
        if expected_exit == 0:
            require(caught is None and returned is not None and receipt["passed"] is True and
                    receipt["first_error"] is None, "successful_owned_command")
            reservation["actual_owner_stdout_bytes_if_returned"] = len(returned["stdout"])
            returned_receipt_raw = (json.dumps(returned["receipt"], sort_keys=True,
                separators=(",", ":"), allow_nan=False) + "\n").encode()
            require(len(returned_receipt_raw) <= 1024 ** 2, "returned_receipt_byte_bound")
            require(returned["stdout"] == streams["stdout"] and returned_receipt_raw == receipt_raw,
                    "returned_and_persisted_command_same")
        else:
            require(type(caught) is RuntimeError and str(caught) == "owned_command_failed:" + name and
                    receipt["passed"] is False and receipt["first_error"] ==
                    {"type": "RuntimeError", "message": "child_exit_nonzero"},
                    "only_expected_rustc_nonzero")
        item["complete"] = True
        check_time(deadline)
        return streams, item
    except BaseException as exc:
        item["validation_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if caught is not None and item["receipt"] is None:
            raise caught
        raise


def artifact_pin(path, target, deadline):
    path = Path(path)
    require(path.resolve(strict=True) == path and path.is_relative_to(target),
            "new_owned_artifact_path")
    return file_identity(path, deadline)


def select_artifacts(stdout, tree, target, deadline):
    finished, executable, lib_tests, libraries = [], [], [], {}
    crates = {
        "codex_hepta_infer_worker_host": "hepta-infer-worker-host",
        "codex_hepta_ndu": "hepta-ndu",
    }
    for line in stdout.splitlines():
        check_time(deadline)
        row = json.loads(line)
        if row.get("reason") == "build-finished":
            finished.append(row)
        if row.get("reason") != "compiler-artifact":
            continue
        entry = row["target"]
        name = entry["name"]
        if name == "generation_execution":
            require(row["manifest_path"] == str(tree / "codex-rs/hepta-infer-worker-host/Cargo.toml") and
                    entry["kind"] == ["test"] and row["profile"]["test"] is True and
                    entry["src_path"] == str(tree / "codex-rs/hepta-infer-worker-host/tests/generation_execution.rs") and
                    row.get("executable") is not None, "real_worker_host_test_identity")
            executable.append(row)
        if name == "codex_hepta_infer_worker_host" and entry["kind"] == ["lib"] and row["profile"]["test"] is True:
            crate = tree / "codex-rs/hepta-infer-worker-host"
            require(row["manifest_path"] == str(crate / "Cargo.toml") and
                    entry["src_path"] == str(crate / "src/lib.rs") and
                    type(row.get("executable")) is str and bool(row["executable"]),
                    "real_worker_host_lib_test_identity")
            lib_tests.append(row)
        if name in crates and entry["kind"] == ["lib"] and row["profile"]["test"] is False:
            crate = tree / "codex-rs" / crates[name]
            require(row["manifest_path"] == str(crate / "Cargo.toml") and
                    entry["src_path"] == str(crate / "src/lib.rs"), "real_extern_crate_identity")
            paths = [p for p in row["filenames"] if p.endswith(".rlib")]
            require(len(paths) == 1 and name not in libraries, "unique_real_rlib")
            libraries[name] = {"path": paths[0], "pin": artifact_pin(paths[0], target, deadline),
                               "compiler_artifact": row}
    require(len(finished) == len(executable) == len(lib_tests) == 1 and finished[0]["success"] is True and
            set(libraries) == set(crates), "successful_build_with_four_exact_artifacts")
    exe = executable[0]["executable"]
    result = {"test": {"path": exe, "pin": artifact_pin(exe, target, deadline),
                       "compiler_artifact": executable[0]}, "libraries": libraries,
              "lib_test": {"path": lib_tests[0]["executable"],
                  "pin": artifact_pin(lib_tests[0]["executable"], target, deadline),
                  "compiler_artifact": lib_tests[0]}}
    require(result["test"]["path"] != result["lib_test"]["path"], "distinct_lib_and_integration_artifacts")
    parents = {str(Path(row["path"]).parent) for row in libraries.values()}
    require(len(parents) == 1, "same_dependency_directory")
    result["dependency_directory"] = parents.pop()
    return result


def diagnostics(raw, source, expected_code):
    rows = [json.loads(line) for line in raw.splitlines()]
    require(all(r.get("$message_type") == "diagnostic" for r in rows), "rustc_json_diagnostics_only")
    errors = [r for r in rows if r.get("level") == "error"]
    coded = [r for r in errors if r.get("code") is not None]
    if expected_code is None:
        require(not errors, "positive_borrow_no_error")
        return {"coded_errors": [], "intended_source_spans": []}
    require(len(coded) == 1 and coded[0]["code"]["code"] == expected_code,
            "one_intended_borrow_error_no_other_coded_error")
    require(all(r is coded[0] or (r.get("code") is None and
                r.get("message", "").startswith("aborting due to ")) for r in errors),
            "no_unrelated_uncoded_error")
    spans = [s for s in coded[0]["spans"] if s.get("is_primary") is True and
             s["file_name"] == str(source) and s["line_start"] <= 6 <= s["line_end"]]
    require(spans, "intended_frozen_operation_primary_span")
    return {"coded_errors": [expected_code], "intended_source_spans": spans}


def borrow_checks(toolchain, source, tree, target, output, env, artifacts, deadline, meter):
    for ident, name, expected, code in BORROW:
        case = {"id": ident, "passed": False, "source": str(source / name),
                "diagnostics": None, "rmeta": None, "owner_receipt": None}
        BORROW_OBSERVED.append(case)
        case_root = output / ident
        case_root.mkdir(mode=0o700)
        metadata = case_root / "case.rmeta"
        argv = [str(toolchain / "bin/rustc"), "--edition=2024", "--crate-type=lib",
                "--emit=metadata", "--error-format=json", "--target", "x86_64-unknown-linux-gnu",
                "--crate-name", "worker_borrow_" + ident.lower(), str(source / name),
                "-o", str(metadata), "-L", "dependency=" + artifacts["dependency_directory"]]
        for crate in sorted(artifacts["libraries"]):
            argv.extend(["--extern", crate + "=" + artifacts["libraries"][crate]["path"]])
        streams, receipt = command(argv, tree / "codex-rs", env, output / "commands",
            ident, deadline, 30, 1024 ** 2, meter, expected)
        require(streams["stdout"] == b"", "rustc_diagnostic_stdout_empty")
        checked = diagnostics(streams["stderr"], source / name, code)
        pin = artifact_pin(metadata, output, deadline) if expected == 0 else None
        if expected != 0:
            require(not metadata.exists() and not metadata.is_symlink(), "no_negative_rmeta")
        case.update(passed=True, diagnostics=checked, rmeta=pin, owner_receipt=receipt)
    return list(BORROW_OBSERVED)


def runtime_tests(artifacts, tree, output, env, deadline, meter):
    argv = [artifacts["test"]["path"], "observed_path_tests::",
            "--test-threads=1", "--color", "never", "--format", "pretty"]
    streams, receipt = command(argv, tree / "codex-rs/hepta-infer-worker-host", env,
        output / "commands", "four_worker_host_paths", deadline, 60, 1024 ** 2, meter)
    text = streams["stdout"].decode("utf-8", "strict")
    actual = re.findall(r"^test (\S+) \.\.\. ok$", text, flags=re.MULTILINE)
    RUNTIME_OBSERVED.update(actual_names=actual, owner_receipt=receipt,
        passed_expected_names=[n for n in RUNTIME_NAMES if actual.count(n) == 1])
    require(len(actual) == 4 and sorted(actual) == sorted(RUNTIME_NAMES), "four_exact_runtime_names")
    require(len(re.findall(r"^running 4 tests$", text, flags=re.MULTILINE)) == 1 and
            len(re.findall(r"^test result: ok\. 4 passed; 0 failed; 0 ignored; 0 measured; "
                           r"[0-9]+ filtered out; finished in [0-9.]+s$", text,
                           flags=re.MULTILINE)) == 1, "four_actual_not_zero_tests")
    RUNTIME_OBSERVED["passed"] = True
    return dict(RUNTIME_OBSERVED)


def profile_tests(toolchain, tree, output, env, compile_deadline, meter):
    argv = [str(toolchain / "bin/cargo"), "test", "--locked", "--offline",
            "-p", "codex-hepta-ndu", "--lib", "--profile", "ci-test",
            "--target", "x86_64-unknown-linux-gnu", "-j", "1", "explicit_profile_",
            "--", "--test-threads=1", "--color", "never", "--format", "pretty"]
    streams, receipt = command(argv, tree / "codex-rs", env, output / "commands",
        "six_explicit_profile_tests", compile_deadline, 1500, 16 * 1024 ** 2, meter)
    text = streams["stdout"].decode("utf-8", "strict")
    actual = re.findall(r"^test (\S+) \.\.\. ok$", text, flags=re.MULTILINE)
    PROFILE_OBSERVED.update(actual_names=actual, owner_receipt=receipt,
        passed_expected_names=[n for n in PROFILE_NAMES if actual.count(n) == 1])
    require(len(actual) == 6 and sorted(actual) == sorted(PROFILE_NAMES), "six_exact_profile_names")
    require(len(re.findall(r"^running 6 tests$", text, flags=re.MULTILINE)) == 1 and
            len(re.findall(r"^test result: ok\. 6 passed; 0 failed; 0 ignored; 0 measured; "
                           r"[0-9]+ filtered out; finished in [0-9.]+s$", text,
                           flags=re.MULTILINE)) == 1, "six_actual_not_zero_tests")
    PROFILE_OBSERVED["passed"] = True
    return dict(PROFILE_OBSERVED)


def memory_tests(artifacts, tree, output, env, deadline, meter):
    MEMORY_OBSERVED["status"] = "started"
    try:
        argv = [artifacts["lib_test"]["path"], "model_worker::tests::ordinary_",
                "--test-threads=1", "--color", "never", "--format", "pretty"]
        streams, receipt = command(argv, tree / "codex-rs/hepta-infer-worker-host", env,
            output / "commands", "three_worker_memory_tests", deadline, 60, 1024 ** 2, meter)
        text = streams["stdout"].decode("utf-8", "strict")
        actual = re.findall(r"^test (\S+) \.\.\. ok$", text, flags=re.MULTILINE)
        MEMORY_OBSERVED.update(actual_names=actual, owner_receipt=receipt,
            test_result_observed=True,
            passed_expected_names=[n for n in MEMORY_NAMES if actual.count(n) == 1])
        require(len(actual) == 3 and sorted(actual) == sorted(MEMORY_NAMES), "three_exact_memory_names")
        require(len(re.findall(r"^running 3 tests$", text, flags=re.MULTILINE)) == 1 and
                len(re.findall(r"^test result: ok\. 3 passed; 0 failed; 0 ignored; 0 measured; "
                               r"[0-9]+ filtered out; finished in [0-9.]+s$", text,
                               flags=re.MULTILINE)) == 1, "three_actual_not_zero_lib_tests")
        MEMORY_OBSERVED.update(passed=True, status="completed")
        return dict(MEMORY_OBSERVED)
    except BaseException as exc:
        MEMORY_OBSERVED.update(status="incomplete",
            first_error={"type": type(exc).__name__, "message": str(exc)})
        raise
