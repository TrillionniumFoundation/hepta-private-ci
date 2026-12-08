"""Read-only partial cost capture; absent/failed measurements stay unknown."""
from native_io import digest, parse, read_regular

COMMANDS = ["CREATE", "PROGRAM", "TRAIN", "COLD", "LEARNED-PROGRAM"]


def at(value, *path):
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def original(root, relative, cap=16 * 1024 * 1024):
    path = root / relative
    try:
        raw = read_regular(path, cap)
        return {"path": str(path), "bytes": len(raw), "sha256": digest(raw), "value": parse(raw), "read_error": None}
    except Exception as error:
        return {"path": str(path), "value": None, "read_error": repr(error)}


def capture(root, commands):
    receipts = {name: original(root, name + "-RECEIPT.json") for name in COMMANDS}
    first = at(receipts["PROGRAM"], "value", "program", "complete_result")
    fit = at(receipts["TRAIN"], "value", "fit", "fit")
    trained = at(fit, "original_return")
    learned = at(receipts["LEARNED-PROGRAM"], "value", "program")
    stages = at(learned, "actual_stages")
    first_features = original(root, "software-task/FEATURE-COST.json")
    runtime = original(root, "gradient/TRAINING-RUNTIME.json")
    progress = at(trained, "numerical_progress")
    terminal = [item["status"] for item in commands if item.get("state") == "TERMINAL_OBSERVED"]
    return {
        "schema": "hepta.actual-normal-learned-cost-capture.v1",
        "original_receipt_sources": receipts,
        "original_first_feature_cost": first_features,
        "original_training_runtime_cost": runtime,
        "original_training_numerical_progress": progress,
        "original_cold_training_measurements": at(receipts["COLD"], "value", "original", "exact_metadata", "measurements"),
        "training_total_including_runtime_preparation_nanos": at(trained, "actual_total_elapsed_nanos"),
        "training_runtime_preparation_nanos": at(trained, "runtime_preparation_elapsed_nanos"),
        "observed_first_program_binary_return": type(at(first, "actual_actor_goal_error")) is bool,
        "learned_feature_forwards": at(stages, "FEATURES", "actual_forwards"),
        "learned_feature_prompt_tokens": at(stages, "FEATURES", "actual_prompt_tokens"),
        "learned_feature_process_elapsed_nanos": at(stages, "FEATURES", "actual_process_elapsed_nanos"),
        "completed_research_dot_products": at(stages, "SCORES", "actual_numerical_return", "completed_dot_products"),
        "completed_behavior_words": at(stages, "ORIGINAL-DRAW", "original_entropy_return", "complete_words"),
        "returned_behavior_bytes": at(stages, "ORIGINAL-DRAW", "original_entropy_return", "actual_returned_bytes_count"),
        "original_actor_pid": at(stages, "PROGRAM", "original_process", "pid"),
        "original_actor_exit_code": at(stages, "PROGRAM", "original_process", "original_exit_code"),
        "original_actor_group_absent": at(stages, "PROGRAM", "original_process", "cleanup", "group_absence_observed"),
        "native_stage_originals_are_overlapping_diagnostics": stages,
        "observed_command_wall_ns_sum": sum(item["wall_ns"] for item in terminal),
        "observed_waited_child_user_seconds_sum": sum(item["waited_child_user_seconds"] for item in terminal),
        "observed_waited_child_system_seconds_sum": sum(item["waited_child_system_seconds"] for item in terminal),
        "all_five_command_terminals_observed": len(terminal) == 5,
        "missing_partial_work_is_unknown_not_zero": True,
        "diagnostic_scopes_must_not_be_added_to_command_totals": True,
        "GPU_energy_or_external_device_cost_measured": False,
        "independent_science_n": 0,
    }
