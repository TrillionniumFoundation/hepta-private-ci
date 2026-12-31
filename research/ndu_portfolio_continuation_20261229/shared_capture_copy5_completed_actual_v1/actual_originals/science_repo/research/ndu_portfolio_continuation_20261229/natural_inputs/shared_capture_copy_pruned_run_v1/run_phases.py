"""Three finite fresh children, with one task deadline and the unchanged child launcher."""
import hashlib
import os
from pathlib import Path
import time

from shared_capture_copy_catalog_qualification_v1.q_io import (
    canonical, decoded, identity, read, write, bound_time, preserve_failure)
from shared_capture_copy_catalog_qualification_v1.q_processes import launch
from .run_common import PRODUCTION_GENERATION, PHASES, make_fresh, read_fresh, retain_secondary


def run_phase(args, scope):
    from shared_capture_conditional_data_v1.capture_registry import ModelPool
    from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs
    from shared_capture_copy_catalog_qualification_v1.q_contract import DATA_SOURCE_SHA
    from shared_capture_copy_catalog_qualification_v1.q_inputs import Inputs, RestoreInputs, restored_arguments
    from shared_capture_copy_catalog_qualification_v1.q_raw_guard import RawGuard
    from shared_capture_copy_pruned_v1.pruned_session import PrunedCatalogSession
    from shared_capture_copy_pruned_qualification_v1.qualification_integration import (
        paid_prefix, restored_suffix, charged_failure)

    session = bank = guard = None
    primary = None
    result = None
    started = time.perf_counter()
    report = {"phase": args.mode, "pid": os.getpid(), "parent_pid": os.getppid(),
              "source_generation": PRODUCTION_GENERATION, "request_id": scope["request_id"]}
    try:
        bound_time(args.deadline)
        if args.mode == "suffix":
            config = read_fresh(args.resume_inputs, args.resume_config, args.resume_config_sha256,
                                args.anchor, scope)
            bank = RestoreInputs(args.resume_inputs, config["policy_manifest_sha256"])
            kwargs = restored_arguments(config["metadata"])
            expected_family = config["metadata"]["model_family_generation"]
        else:
            inputs = Inputs(args.inputs, args.inputs_sha256)
            bank = PolicyInputs(inputs.root / "policy",
                inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"], DATA_SOURCE_SHA)
            kwargs = inputs.session_arguments()
            expected_family = inputs.manifest["model_family_generation"]
        kwargs["source_generation"] = PRODUCTION_GENERATION
        pool = ModelPool(args.repo, bank)
        if pool.generation != expected_family:
            raise ValueError("same original model family and frozen input lineage")
        report["model_asset_loading_seconds"] = time.perf_counter() - started
        session = PrunedCatalogSession(pool, bank, scope["request_id"], args.owner_dir, **kwargs)
        report["session_prepare_seconds"] = session.session_prepare_wall_seconds
        if args.mode != "suffix":
            guard = RawGuard(bank, args.output / "raw_admission")
            guard.attach(session)
        bound_time(args.deadline)
        if args.mode == "prefix":
            result = paid_prefix(session, args.output / "checks", args.deadline)
            write(args.output / "PAID_VALUE.json", session.value())
        elif args.mode == "suffix":
            anchor = decoded(read(args.anchor))
            result = restored_suffix(session, anchor, args.output / "checks", args.deadline)
            if bank.raw_attempts != 0:
                raise ValueError("fresh restore has no raw read even outside a registry counter")
            write(args.output / "RESTORED_VALUE.json", session.value())
        else:
            result = charged_failure(session, args.output / "checks")
        bound_time(args.deadline)
        session.verify_models_unchanged()
        bank.verify_unchanged()
        report.update(owner_run=session.owner.inspect(session.run_id)["run"],
            registry_raw_attempts=dict(session.registry.raw_attempts),
            registry_raw_returns=dict(session.registry.raw_returns),
            raw_admission=[] if guard is None else list(guard.rows),
            bank_read_log=list(bank.read_log),
            actual_producer_observation=session.producer_observation,
            actual_observation=session.observation())
        result_pin = write(args.output / "PHASE_RESULT.json", result)
        report["result"] = result_pin
        write(args.output / "PHASE_STATE.json", report)
        return {"phase": args.mode, "result": result_pin,
                "state": identity(read(args.output / "PHASE_STATE.json"))}
    except BaseException as error:
        primary = error
        preserve_failure(args.output / "PHASE_FAILED.json", error,
            {"phase": lambda: report, "result": lambda: result,
             "actual": lambda: None if session is None else session.observation(),
             "raw": lambda: [] if guard is None else guard.rows})
        raise
    finally:
        if guard is not None:
            try:
                guard.close()
            except BaseException as secondary:
                retain_secondary(args.output, "RAW_GUARD_CLEANUP_FAILED", secondary)
                if primary is None:
                    raise


def _child(args, scope, mode, owner, deadline, extra):
    where = args.output / mode
    where.mkdir(mode=0o700)
    entry = Path(__file__).with_name("qualify_pruned.py")
    arguments = ["--mode", mode, "--repo", str(args.repo),
        "--source-freeze", str(args.source_freeze), "--freeze-sha256", args.freeze_sha256,
        "--output", str(where), "--owner-dir", str(owner),
        "--deadline", format(deadline, ".17g"), "--parent-pid", str(os.getpid()), *extra]
    receipt = launch(entry, arguments, mode, args.output, deadline, 540)
    if receipt["returncode"] != 0 or type(receipt["pid"]) is not int:
        raise ValueError("a finite child failed; no repeated child or replacement request")
    final = decoded(read(where / ("ENTRY_RECEIPT_" + mode + ".json")))
    if (final.get("passed") is not True or final.get("execution_complete") is not True
            or final.get("sources_unchanged") is not True
            or final.get("pid") != receipt["pid"] or final.get("parent_pid") != os.getpid()
            or final.get("deadline_monotonic") != deadline or final.get("scope") != scope):
        raise ValueError("actual exited child's PID, deadline, complete source and fixed scope")
    if final["phase"]["phase"] != mode:
        raise ValueError("only this exact phase")
    result_raw = read(where / "PHASE_RESULT.json", final["phase"]["result"])
    state_raw = read(where / "PHASE_STATE.json", final["phase"]["state"])
    state = decoded(state_raw)
    if (state["pid"] != receipt["pid"] or state["phase"] != mode
            or state["parent_pid"] != os.getpid() or state["request_id"] != scope["request_id"]
            or state["source_generation"] != PRODUCTION_GENERATION):
        raise ValueError("same actual child state producer")
    return receipt, decoded(result_raw), state


def run_all(args, scope, deadline):
    from shared_capture_copy_catalog_qualification_v1.q_inputs import Inputs
    normal, failed = args.output / "normal_owner", args.output / "failed_owner"
    normal.mkdir(mode=0o700)
    failed.mkdir(mode=0o700)
    actual_inputs = ["--inputs", str(args.inputs), "--inputs-sha256", args.inputs_sha256]
    receipts = []
    results = {}
    try:
        receipt, anchor, first = _child(args, scope, "prefix", normal, deadline, actual_inputs)
        receipts.append(receipt)
        results["prefix"] = first
        anchor_file = args.output / "prefix/checks/RESTORE_ANCHOR.json"
        if (canonical(decoded(read(anchor_file))) != canonical(anchor)
                or anchor["refusal_count"] != 19
                or first["actual_observation"]["controller"]["phase"] != "READY"
                or first["actual_observation"]["controller"]["conditional_slot"] != 2
                or first["actual_observation"]["failed"] is not False
                or first["actual_observation"]["pending"] is not False):
            raise ValueError("the completed slot-1 anchor from the actual first child")
        anchor_pin = identity(read(anchor_file))
        bound_time(deadline)
        inputs = Inputs(args.inputs, args.inputs_sha256)
        fresh = args.output / "fresh_inputs"
        config = make_fresh(inputs, fresh, anchor_file, scope)
        config_file = args.output / "RESUME_CONFIG.json"
        config_pin = write(config_file, config)
        restore = ["--resume-inputs", str(fresh), "--resume-config", str(config_file),
                   "--resume-config-sha256", config_pin["sha256"], "--anchor", str(anchor_file)]
        receipt, suffix, second = _child(args, scope, "suffix", normal, deadline, restore)
        receipts.append(receipt)
        results["suffix"] = second
        if identity(read(anchor_file)) != anchor_pin:
            raise ValueError("the original paid anchor changed during restore")
        receipt, charged, third = _child(args, scope, "charged_failure", failed, deadline, actual_inputs)
        receipts.append(receipt)
        results["charged_failure"] = third
        pids = [row["pid"] for row in receipts]
        value = decoded(read(args.output / "prefix/PAID_VALUE.json"))
        restored = decoded(read(args.output / "suffix/RESTORED_VALUE.json"))
        physical = suffix["total_physical"]
        bounds = {"dense_macs": 2193408, "neural_calls": 8, "events": 448}
        gates = {
            "three_fresh_actual_children": len(set(pids + [os.getpid()])) == 4,
            "original_children_exited_zero": all(row["returncode"] == 0 for row in receipts),
            "one_bound_paid_value": canonical(value) == canonical(restored)
                and hashlib.sha256(canonical(value)).hexdigest() == anchor["value_sha256"],
            "one_successful_native": value["native_successful_calls"] == 1
                and len(value["native_evidence"]) == 1 and suffix["actual_native_calls"] == 1,
            "no_restore_or_failure_native": suffix["restored_native_calls"] == 0
                and charged["actual_native_calls"] == 0,
            "copy_physical_bound": set(physical) == set(bounds)
                and all(type(physical[k]) is int and 0 <= physical[k] <= limit for k, limit in bounds.items())
                and suffix["total_reservations"]["output_bytes"] <= 52288,
            "finite_refusals": suffix["refusal_count"] == 22 and charged["refusal_count"] == 2,
            "eleven_retained_prefixes": len(suffix["prefixes"]) == 11,
            "passed_real_cost_and_restore_checks": suffix["passed"] is True,
            "charged_failure_retained": charged["passed"] is True
                and third["owner_run"]["used_operations"] == 3,
            "no_restored_raw": suffix["restored_raw_calls"] == 0,
            "normal_owner_operation_bound": second["owner_run"]["used_operations"] <= 32,
        }
        report = {"schema": "hepta.copy5-three-phase-actual.v1", "passed": all(gates.values()),
            "gates": gates, "pid": os.getpid(), "phase_pids": dict(zip(PHASES, pids)),
            "deadline_monotonic": deadline, "phase_receipts": receipts,
            "actual_normal_physical": physical, "actual_normal_reservations": suffix["total_reservations"],
            "actual_normal_owner_operations": second["owner_run"]["used_operations"],
            "actual_charged_owner_operations": third["owner_run"]["used_operations"],
            "actual_total_native_calls": suffix["actual_native_calls"] + charged["actual_native_calls"],
            "actual_total_neural_calls": physical["neural_calls"] + charged["actual_model_calls"],
            "actual_total_refusals": suffix["refusal_count"] + charged["refusal_count"],
            "actual_retained_prefixes": len(suffix["prefixes"]),
            "anchor": anchor_pin, "resume_config": config_pin,
            "model_asset_loading_seconds_by_phase": {k: v["model_asset_loading_seconds"]
                for k, v in results.items()}, "new_training_updates": 0,
            "old_four_request_suite_rerun": False, "automatic_retry": False,
            "natural_calibration_proved": False, "performance_advantage_claimed": False,
            "complete_tree_quiescence_and_inclusive_physical_retention_are_external": True}
        write(args.output / "THREE_PHASE_RESULT.json", report)
        if not report["passed"]:
            raise ValueError("fixed actual Copy5 composition gate")
        return report
    except BaseException as error:
        preserve_failure(args.output / "DRIVER_FAILED.json", error,
            {"completed_children": lambda: receipts, "phase_states": lambda: results,
             "unknown_failed_native_work_is_not_zero": lambda: True})
        raise
