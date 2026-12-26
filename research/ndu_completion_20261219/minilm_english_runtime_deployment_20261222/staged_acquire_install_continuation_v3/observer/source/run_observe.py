"""One original Owner; current catalog observation only, no forward or installation."""
from pathlib import Path
import json
import os
import sys
import time
import byte_inputs as io
import observe_runtime as support

ROOT, SOURCE, OUTPUT = support.ROOT, support.SOURCE, support.OUTPUT
NEED = io.require


def main(auth, auth_pin, freeze, freeze_pin, bootstrap):
    started = bootstrap["started_monotonic"]
    NEED(auth["limits"] == support.LIMITS, "one_fixed_observation_budget")
    work, final = started + 240, started + 280
    io.READ_CAP, io.READ_CALL_CAP, io.WRITE_CAP = 3 << 30, 131072, 128 << 20
    state = {"schema": "hepta.minilm.current-runtime-observation-result.v3",
        "passed": False, "observation_complete": False, "numeric_epoch_admitted": False,
        "first_error": None, "cleanup_errors": [], "commands": [],
        "source_before": None, "source_after": None, "auth_pin": auth_pin,
        "source_freeze": freeze_pin, "bootstrap": bootstrap, "Owner_runtime_before": None,
        "Owner_runtime_after": None, "deployment_before": None, "deployment_after": None,
        "installed_before": None, "installed_after": None, "model_before": None,
        "model_after": None, "parent_epoch": None, "numeric": None,
        "forward_calls": 0, "network_requests": 0, "install_calls": 0,
        "future_scientific_13_completed": False, "global_writer_absence_proven": False}
    disk = support.Disk()
    made = False
    values = locations = model_source = model_pin = parent_epoch = None
    receipt_path = None
    try:
        NEED(sys.platform == "linux" and os.uname().machine == "x86_64"
             and sys.maxsize == (1 << 63) - 1 and sys.executable == "/usr/bin/python3.14"
             and io.file_identity(Path(sys.executable), work, 32 << 20) == support.PYTHON_PIN,
             "fixed_actual_system_interpreter")
        support.fresh(OUTPUT)
        made = True
        for name in ("commands", "tmp"):
            support.fresh(OUTPUT / name)
        NEED(sys.pycache_prefix == str(OUTPUT / "pycache")
             and not os.path.lexists(OUTPUT / "pycache"), "fresh_parent_no_bytecode_namespace")
        state["source_before"] = support.source_snapshot(freeze, freeze_pin, work)
        state["Owner_runtime_before"] = support.owner_snapshot(work)
        import owned_command as owner
        values, state["deployment_before"], locations = support.proof_inputs(auth, work)
        model_source, row = support.read_json(
            SOURCE / "qualification/memory-cell-v2/MODEL_SOURCE.json", work)
        model_pin = row["pin"]
        state["read_projection"] = support.read_projection(freeze, freeze_pin,
            state["deployment_before"], values["installed_tree"], model_source)
        NEED(state["read_projection"]["aggregate_explicit_read_upper"] <= 8 << 30,
             "complete_aggregate_explicit_read_cap")
        state["installed_before"] = support.installed_snapshot(values["installed_tree"], locations, work)
        state["model_before"] = support.model_snapshot(locations["model"], model_source, model_pin, work)
        local = {str(SOURCE / name): row["pin"] for name, row in state["source_before"].items()}
        local.update({name: row["pin"] for name, row in state["Owner_runtime_before"]["files"].items()})
        parent_epoch = support.ObservationEpoch(SOURCE, OUTPUT, locations["venv"],
            values["installed_tree"]["files"], local, support.PYTHON_PIN, work, final)
        state["parent_epoch"] = parent_epoch.obs
        parent_epoch.snapshot("before")
        disk.sample(ROOT, work, strict=True)
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
               "TMPDIR": str(OUTPUT / "tmp"), "OMP_NUM_THREADS": "1",
               "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}
        argv = [str(locations["python"]), "-I", "-S", "-B", "-X",
                "pycache_prefix=" + str(OUTPUT / "numeric/pycache"),
                str(SOURCE / "observe_start.py"), "--stage", "numeric",
                "--auth-sha256", auth_pin["sha256"]]
        command = {"name": "observe_real_minilm_runtime", "attempted": True,
                   "argv": argv, "receipt": None, "receipt_pin": None}
        state["commands"].append(command)
        receipt_path = OUTPUT / "commands/observe_real_minilm_runtime.receipt.json"
        owner.run(argv, SOURCE, env, OUTPUT / "commands", command["name"],
                  min(work, time.monotonic() + 180), 65536, stderr_limit=4 << 20,
                  disk_root=ROOT, disk_limit=256 << 20, disk_measure=disk)
        receipt, row = support.read_json(receipt_path, final, cap=2 << 20)
        command["receipt"], command["receipt_pin"] = receipt, row["pin"]
        NEED(receipt["passed"] is True and receipt["returncode"] == 0
             and receipt["wait_returned"] is True and receipt["waitpid_ECHILD"] is True
             and receipt["process_group_absent"] is True and all(receipt["eof"].values())
             and receipt["first_error"] is None and receipt["cleanup_error"] is None
             and receipt["linux_subreaper"]["restored"] is True, "original_Owner_fully_closed")
        child, child_row = support.read_json(OUTPUT / "numeric/RESULT.json", final, cap=4 << 20)
        manifest, manifest_row = support.read_json(
            OUTPUT / "numeric/OUTPUT_MANIFEST.json", final, cap=65536)
        NEED(manifest["schema"] == "hepta.minilm.runtime-observation-child-manifest.v1"
             and set(manifest["files"]) == {"RESULT.json", "LOADED_EPOCH.json",
                                           "NUMERIC_BINDING.candidate.json"}
             and manifest["files"]["RESULT.json"] == child_row["pin"],
             "whole_child_manifest")
        for name, pin in manifest["files"].items():
            NEED(io.file_identity(OUTPUT / "numeric" / name, final, 16 << 20) == pin,
                 "complete_child_output:" + name)
        NEED(child["schema"] == "hepta.minilm.zero-forward-runtime-observation.v1"
             and child["observation_complete"] is True and child["numeric_epoch_admitted"] is False
             and child["first_error"] is None and not child["cleanup_errors"]
             and not child["python_cleanup"] and child["constructor_attempts"] == 1
             and child["constructor_returns"] == 1 and child["forward_attempts"] == 0
             and child["forward_returns"] == 0 and child["tokenizer_encode_calls"] == 0,
             "one_real_load_zero_forward_complete_observation")
        state["numeric"] = {"result_pin": child_row["pin"], "manifest_pin": manifest_row["pin"],
                            "outputs": manifest["files"], "observation_complete": True}
        state["observation_complete"] = True
    except BaseException as exc:
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if receipt_path is not None and state["commands"][0]["receipt"] is None:
            try:
                receipt, row = support.read_json(receipt_path, final, cap=2 << 20)
                state["commands"][0]["receipt"] = receipt
                state["commands"][0]["receipt_pin"] = row["pin"]
            except BaseException as exc:
                state["cleanup_errors"].append({"role": "original_Owner_receipt",
                    "type": type(exc).__name__, "message": str(exc)})
        if made:
            tasks = [
                ("source_after", lambda: support.source_snapshot(freeze, freeze_pin, final),
                 state["source_before"]),
                ("Owner_runtime_after", lambda: support.owner_snapshot(final),
                 state["Owner_runtime_before"]),
                ("deployment_after", lambda: support.proof_inputs(auth, final)[1],
                 state["deployment_before"])]
            if locations is not None and values is not None:
                tasks.append(("installed_after", lambda: support.installed_snapshot(
                    values["installed_tree"], locations, final), state["installed_before"]))
            if locations is not None and model_source is not None:
                tasks.append(("model_after", lambda: support.model_snapshot(
                    locations["model"], model_source, model_pin, final), state["model_before"]))
            for field, function, expected in tasks:
                if expected is None:
                    continue
                try:
                    state[field] = function()
                    NEED(state[field] == expected, "full_parent_after_identity:" + field)
                except BaseException as exc:
                    state["cleanup_errors"].append({"role": field,
                        "type": type(exc).__name__, "message": str(exc)})
            try:
                _, current_auth = support.read_json(ROOT / "transport_v1/AUTH.observe.json",
                                                   final, auth_pin, 65536)
                NEED(current_auth["metadata"] == bootstrap["files"][
                    str(ROOT / "transport_v1/AUTH.observe.json")]["metadata"],
                    "Root_AUTH_metadata_unchanged")
                state["auth_after"] = current_auth
                if parent_epoch is not None and parent_epoch.obs["snapshots"].get(
                        "before", {}).get("complete"):
                    parent_epoch.snapshot("after")
                NEED(not any((OUTPUT / "tmp").iterdir())
                     and not os.path.lexists(OUTPUT / "pycache"), "own_tmp_and_bytecode_closed_empty")
                disk.sample(ROOT, final, strict=True)
            except BaseException as exc:
                state["cleanup_errors"].append({"role": "final_parent_runtime",
                    "type": type(exc).__name__, "message": str(exc)})
    state["python_cleanup"] = list(io.CLEANUP)
    state["passed"] = bool(state["observation_complete"] and state["first_error"] is None
        and not state["cleanup_errors"] and not io.CLEANUP and len(state["commands"]) == 1
        and state["commands"][0]["receipt"] is not None
        and state["commands"][0]["receipt"]["passed"] is True)
    state["disk"] = disk.report()
    state["elapsed_ns_before_outputs"] = int((time.monotonic() - started) * 1e9)
    state["terminal_success_requires_exit0_and_complete_manifest"] = True
    late = None
    if made:
        try:
            if state["parent_epoch"] is not None:
                row = support.put(OUTPUT / "PARENT_LOADED_EPOCH.json", state["parent_epoch"], final, 16 << 20)
                state["parent_epoch"] = {"pin": row["pin"],
                    "complete": bool(parent_epoch.obs["snapshots"].get("after", {}).get("complete"))}
            state["IO_before_result"] = dict(io.IO)
            support.put(OUTPUT / "RESULT.json", state, final, 4 << 20)
            receipt = state["commands"][0].get("receipt") if state["commands"] else None
            child_closed = not state["commands"] or (
                receipt is not None and receipt.get("process_group_absent") is True)
            manifest = support.output_inventory(final, include_numeric=child_closed)
            support.put(OUTPUT / "OUTPUT_MANIFEST.json", manifest, final, 65536)
            NEED(not io.CLEANUP, "final_parent_output_close_gate")
        except BaseException as exc:
            late = {"type": type(exc).__name__, "message": str(exc)}
    passed = bool(made and state["passed"] and late is None and not io.CLEANUP)
    summary = {"passed": passed, "observation_complete": bool(passed),
        "numeric_epoch_admitted": False, "first_error": state["first_error"],
        "cleanup_errors": state["cleanup_errors"], "python_cleanup": list(io.CLEANUP),
        "late_output_error": late, "Owner_attempts": len(state["commands"]),
        "forward_calls": 0, "network_requests": 0, "install_calls": 0,
        "IO_final": dict(io.IO)}
    raw = support.canonical(summary)
    NEED(len(raw) <= 65536, "bounded_parent_terminal_summary")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if passed else 1
