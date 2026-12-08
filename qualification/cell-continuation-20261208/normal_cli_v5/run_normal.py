"""Five ordinary native commands, one learned task; explicit frozen pins required."""
import argparse
import os
from pathlib import Path
import time
import traceback

import costs
from native_io import NativeExecution, digest, directory_sync, encode, parse, read_pinned, read_regular, require, save
from validate_originals import cold_return, learned, training

BASELINE_CONFIG_SHA = "1d13b8e0d0ae4fbd8a9bbac6edf98b15fd1994b4c4d86a0769f6a1819dcc7bd3"
SOURCE_ROSTER = ["native_io.py", "validate_originals.py", "costs.py", "run_normal.py"]


def prepare(config, pin):
    require(config["schema"] == "hepta.actual-normal-learned-readout-experiment.v1", "new learned ordinary protocol")
    require(set(config) == {"schema", "namespace", "output", "process", "program", "training", "learned_program",
                            "source_session_id", "decision_model_use_lease_id"}, "exact frozen config fields")
    root = Path(config["output"])
    require(root.is_absolute() and root.parent.is_dir() and not os.path.lexists(root), "absent new execution root")
    baseline = pin["baseline_config"]
    require(baseline["sha256"] == BASELINE_CONFIG_SHA, "original preselected software task/budget protocol")
    old = parse(read_pinned(baseline["path"], baseline["sha256"], 65536))
    require(config["namespace"].startswith("research:") and config["namespace"] != old["namespace"]
            and config["output"] != old["output"], "new namespace, no old owner continuation")
    require(config["process"] == old["process"], "same original frozen Qwen basis, private source and device")
    process = config["process"]
    read_pinned(process["assets"], process["assets_sha256"], 1024 * 1024)
    read_pinned(process["basis"], process["basis_sha256"], 1024 * 1024)
    for relative, sha in process["source_pins"].items():
        require(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "bounded original producer path")
        read_pinned(Path(process["project_root"]) / relative, sha, 1024 * 1024)
    for name, old_name, directory in [("program", "program", "software-task"), ("learned_program", "next_program", "software-learned-task")]:
        task, original = config[name], old[old_name]
        require(set(task) == set(original) and task["directory"] == str(root / directory), "exact actual task roster")
        require(task["run_id"] != original["run_id"], "new explicit task operation")
        require(all(task[key] == value for key, value in original.items() if key not in {"directory", "run_id"}), "unchanged preselected workload, episode, objective and limits")
        read_pinned(task["workload"], task["workload_sha256"], 1024 * 1024)
    require(config["program"]["run_id"] != config["learned_program"]["run_id"], "different task runs")
    require(config["program"]["memory"] == {"mode": "initialize", "lifetime_ms": 600000}
            and config["learned_program"]["memory"] == {"mode": "existing"}, "original Memory budget and later actual reopen")
    task, original = config["training"], old["training"]
    identities = {"attempt_id", "snapshot_id", "model_lease_id"}
    require(set(task) == set(original) and task["directory"] == str(root / "gradient"), "exact training request shape")
    require(all(task[key] != original[key] for key in identities), "new training/Dataset/ModelUpdate identities")
    require(all(task[key] == value for key, value in original.items() if key not in identities | {"directory"}), "unchanged original numerical budgets")
    require(task["steps"] == 4 and task["maximum_numerical_elapsed_micros"] == 5000000
            and task["model_lease_lifetime_ms"] == 60000 and task["maximum_source_elapsed_micros"] == 30000000, "original bounded fit/source/model limits")
    require(isinstance(config["source_session_id"], str) and config["source_session_id"]
            and isinstance(config["decision_model_use_lease_id"], str) and config["decision_model_use_lease_id"]
            and config["decision_model_use_lease_id"] != task["model_lease_id"], "new distinct source/decision ModelUse IDs")
    sources = pin["driver_source_pins"]
    require(sorted(sources) == sorted(SOURCE_ROSTER), "complete fixed driver source roster")
    for name, sha in sources.items():
        read_pinned(Path(__file__).parent / name, sha, 1024 * 1024)
    prior = pin["prior_attempt_records"]
    require(isinstance(prior, list) and 1 <= len(prior) <= 32, "preserved original prior attempts/cost references")
    previous = []
    for item in prior:
        raw = read_pinned(item["path"], item["sha256"], 16 * 1024 * 1024)
        previous.append({"path": item["path"], "sha256": item["sha256"], "bytes": len(raw), "original": parse(raw)})
    return root, previous


def commands(native, root, config):
    policy = {"maximum_anchor_age_ms": 900000, "maximum_wall_clock_skew_ms": 5000}
    context = {"data_directory": str(root / "owners-data"), "custody_directory": str(root / "owners-custody"), "clock_policy": policy}
    created = native.run(root, "CREATE", {**context, "schema": "hepta.research-learning-command.v1", "operation": "create", "namespace": config["namespace"],
        "purpose_sha256": digest(b"fresh software readout, actual bounded learned Decision/FinalUse and independent Outcome; DEV only"),
        "objective_sha256": config["program"]["objective_sha256"], "authority_lifetime_ms": 900000})
    context["expected_pin"] = created["external_pin"]
    first = native.run(root, "PROGRAM", {**context, "schema": "hepta.research-frozen-program-command.v1", "operation": "program", "process": config["process"], "task": config["program"]})
    original = first["program"]["complete_result"]
    require(type(original["actual_actor_goal_error"]) is bool and original["research"]["status"] == "original_received", "actual training task Outcome")
    authored = root / "software-task/AUTHORED-READOUT-ROOT.bin"
    task = {**config["training"], "authored_root": str(authored), "authored_root_sha256": digest(read_regular(authored, 1024 * 1024)),
            "original_receptions": [{"path": str(root / "software-task/native-reception/ORIGINAL.bundle"), "sha256": original["research"]["bundle_sha256"]}],
            "objective_sha256": config["program"]["objective_sha256"]}
    trained = native.run(root, "TRAIN", {**context, "schema": "hepta.research-fresh-readout-command.v1", "operation": "train_publish_fresh_readout", "task": task})
    fit = training(trained, task)
    cold = native.run(root, "COLD", {"schema": "hepta.research-fresh-readout-command.v1", "operation": "recover_fresh_readout", "directory": str(root / "gradient"), "original_return_sha256": fit["original_return_sha256"]})
    measurements = cold_return(cold, fit)
    uses = read_regular(root / "gradient/REPLAY-USES.json", 4 * 1024 * 1024)
    publication = fit["publication"]
    decision = {
        "candidate": {"payload_sha256": publication["payload_sha256"], "readout_sha256": publication["readout_sha256"],
                      "full_manifest_sha256": publication["descendant"]["original_publication"]["manifest_sha256"],
                      "native_dataset_sha256": fit["native_dataset_sha256"], "maximum_source_bytes": task["maximum_source_bytes"],
                      "maximum_source_elapsed_micros": task["maximum_source_elapsed_micros"]},
        "source_session": {"session_id": config["source_session_id"], "maximum_lifetime_seconds": 120},
        "predecessor": None, "model_use_lease_id": config["decision_model_use_lease_id"], "model_use_lifetime_ms": 60000}
    returned = native.run(root, "LEARNED-PROGRAM", {**context, "schema": "hepta.learned-research-program-command.v1", "operation": "learned_research_program",
        "process": config["process"], "task": config["learned_program"], "decision": decision})
    validated = learned(returned, root, config, fit, uses, created["actual_observer_principal"])
    first_cost = parse(read_regular(root / "software-task/FEATURE-COST.json", 1024 * 1024))
    require(first_cost["actual_forwards"] == 2, "first actual two encoder forwards")
    return {"status": "NATIVE_LEARNED_DECISION_MECHANISM_PASS", "normal_commands": 5,
            "actual_frozen_qwen_forwards": 4, "actual_selected_program_returns": 2,
            "actual_readout_gradient_steps": task["steps"], "actual_training_rows": 1,
            "actual_behavior_words": 1, "actual_research_dots": 2, "measurements": measurements,
            "cold_original": cold["original"], "publication": publication, "actual_learned_task": validated,
            "encoder_weights_updated": False, "gen3_training_performed": False, "first_feature_cost": first_cost,
            "system_benefit_established": False, "task_utility_improvement": None, "independent_science_n": 0,
            "qualified_risk": None, "adoption": "NO_ADOPTION", "RSI_established": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--config-sha256", required=True)
    parser.add_argument("--execution-pin", required=True)
    parser.add_argument("--execution-pin-sha256", required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    root, native, owned = None, None, False
    try:
        config_raw = read_pinned(args.config, args.config_sha256, 65536)
        pin_raw = read_pinned(args.execution_pin, args.execution_pin_sha256, 1024 * 1024)
        config, pin = parse(config_raw), parse(pin_raw)
        root, prior = prepare(config, pin)
        native = NativeExecution(pin, args.config_sha256)
        root.mkdir(mode=0o700)
        owned = True
        for name, raw in [("CONFIG.json", config_raw), ("EXECUTION-PIN.json", pin_raw), ("PRIOR-ATTEMPT-ORIGINALS.json", encode(prior))]:
            save(root / name, raw)
        save(root / "NATIVE-BINARY.json", encode({**native.original, "all_preflight_ns": time.perf_counter_ns() - started}))
        directory_sync(root)
        returned = commands(native, root, config)
        returned.update({"schema": "hepta.actual-normal-direct-cli-learned-research.v1", "compiled_source_commit": pin["compiled_source_commit"],
                         "commands": native.commands, "complete_cost_capture": costs.capture(root, native.commands),
                         "prior_attempt_records": [{key: item[key] for key in ["path", "sha256", "bytes"]} for item in prior],
                         "whole_driver_wall_ns_before_result": time.perf_counter_ns() - started,
                         "driver_cpu_ns_before_result": time.process_time_ns() - cpu,
                         "automatic_retry": False, "prior_failed_and_unknown_calls_preserved": True})
        save(root / "RESULT.json", encode(returned))
        directory_sync(root)
        print(encode({"phase": "COMPLETE", "status": returned["status"], "whole_driver_wall_ns_after_result": time.perf_counter_ns() - started,
                      "adoption": "NO_ADOPTION", "behavior_distribution_changed": returned["actual_learned_task"]["behavior_distribution_changed"],
                      "same_word_action_changed": returned["actual_learned_task"]["same_word_counterfactual_action_changed"]}).decode(), end="", flush=True)
    except BaseException as error:
        failure = {"schema": "hepta.actual-normal-learned-direct-cli-failure.v1", "owned_output": owned,
                   "commands": native.commands if native is not None else [], "error_type": type(error).__name__, "error": str(error),
                   "traceback": traceback.format_exc(), "whole_driver_wall_ns": time.perf_counter_ns() - started,
                   "driver_cpu_ns": time.process_time_ns() - cpu, "automatic_retry": False, "missing_partial_work_is_unknown_not_zero": True,
                   "complete_cost_capture": costs.capture(root, native.commands) if owned and native is not None else None,
                   "independent_science_n": 0, "adoption": "NO_ADOPTION"}
        print(encode(failure).decode(), end="", flush=True)
        if owned:
            save(root / "FAILURE.json", encode(failure))
            directory_sync(root)
        raise
    finally:
        if native is not None:
            native.close()


if __name__ == "__main__":
    main()
