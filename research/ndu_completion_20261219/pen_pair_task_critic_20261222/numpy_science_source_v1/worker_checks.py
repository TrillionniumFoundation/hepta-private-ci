"""Ten existing-owner commands: unchanged original17 plus audio23 in the same real lib."""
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


def command(argv, cwd, env, logs, name, deadline, seconds, cap, meter, expected_exit=0):
    require(len(RESERVATIONS) < 10, "ten_target_commands")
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
            cap, stderr_limit=cap, disk_root=meter.assets, disk_limit=meter.aggregate_limit,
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
            raw = raw_file(logs / (name + "." + key + ".bin"), deadline, cap)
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
