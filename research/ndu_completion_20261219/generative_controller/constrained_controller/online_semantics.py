"""Independent fixed-slot scheduling, raw-response replay and online choices."""
from freeze_decisions import COSTS, need, prompt, sha
from .contracts import PRIMARY
from .data import SCORE_STAGE, finite_nonnegative
from .inference import decide, raw_features
from .raw_validation import EOS_IDS, replay_completed_output
from .uncertainty_observation import ARITHMETIC

POLICIES = (PRIMARY, "always_initial/raw", "always_refine/raw")


def schedule():
    result = []
    for index in range(64, 96):
        offset = index % 3
        for position, policy in enumerate(POLICIES[offset:] + POLICIES[:offset]):
            result.append({"packet_index": index, "order_position": position,
                           "policy": policy, "slot": 3*(index - 64) + position})
    return result


def admit_raw_call(packet, row, attempt, entry, table, table_sha, contract_sha, prior_raw=None):
    index, slot, policy, action = row["packet_index"], row["slot"], row["policy"], row["action"]
    need(type(slot) is int and 0 <= slot < 96 and schedule()[slot]["packet_index"] == index
         and schedule()[slot]["policy"] == policy and index == packet["packet_index"], "fixed online rotation slot")
    need(action in ("initial", "refine") and row["record_ordinal"] == 2*slot + (action == "refine")
         and row["order_position"] == slot % 3, "online record branch/order")
    need(row["schema"] == "hepta.ndu.ascii-mask-decoded-output.v1" and row["experimental_split"] == "sealed_test", "online raw schema/split")
    need(row["postprocessing_applied"] is False and row["projection_applied"] is False, "online unmodified raw output")
    need(row["input_sha256"] == packet["input_sha256"] and row["raw_text_sha256"] == sha(row["raw_text"].encode("ascii")), "online raw/input identity")
    need(row["token_table_sha256"] == table_sha and row["tokenizer_admission_contract_sha256"] == contract_sha, "online tokenizer contract")
    need(row["score_stage"] == SCORE_STAGE and row["normalization_arithmetic"] == ARITHMETIC
         and all(step["score_stage"] == SCORE_STAGE for step in row["token_observations"]), "online actual final scores")
    replay = replay_completed_output(packet["damaged_text"], row, table)
    termination = row["termination_record"]
    need(all(termination[key] == row[key] for key in ("raw_text_sha256", "token_table_sha256", "maximum_new_tokens", "terminal_eos_id"))
         and termination["mask_sha256"] == packet["input_sha256"] and row["output_ascii_bytes"] == packet["input_bytes"], "online termination identity")
    need((action == "initial" and prior_raw is None) or (action == "refine" and type(prior_raw) is str), "online predecessor role")
    need(row["prompt"] == prompt(packet["damaged_text"], prior_raw), "online exact raw predecessor")
    seed = (2026122900 if action == "initial" else 2026123900) + index
    need(row["seed"] == seed and row["effective_eos_token_ids"] == list(EOS_IDS), "online predeclared seed and EOS")
    need(type(row["input_token_count"]) is int and 0 < row["input_token_count"] <= 1024, "online input token count")
    state = ("model_dispatch_started", "model_generate_returned", "synchronized_completed", "output_validated")
    need(all(row["execution_state"][key] is True and attempt[key] is True for key in state)
         and attempt["dispatch_intent_recorded"] is True and attempt["output_retained"] is True
         and not attempt.get("failed", False) and not attempt.get("known_not_dispatched", False), "online completed physical call")
    binding = ("packet_index", "experimental_split", "action", "slot", "policy", "record_ordinal", "order_position", "decision_ticket", "seed", "input_sha256",
               "maximum_new_tokens", "output_token_count", "output_token_ids", "raw_text_sha256",
               "score_reduction_wall_seconds", "whole_output_validation_wall_seconds", "cuda_event_span_milliseconds")
    need(all(attempt[key] == row[key] for key in binding) and attempt["record_artifact"] == entry["record_artifact"], "online durable decoded-output ledger")
    for field in (*COSTS[2:], "score_reduction_wall_seconds", "whole_output_validation_wall_seconds"):
        finite_nonnegative(row[field], "online " + field)
    for field in ("wall_to_synchronization_seconds", "output_persistence_wall_seconds", "dispatch_elapsed_task_seconds"):
        finite_nonnegative(attempt[field], "online " + field)
    need((action == "initial" and row["decision_ticket"] is None) or (action == "refine" and
         row["decision_ticket"]["durable_checkpoint_elapsed_task_seconds"] <= attempt["dispatch_elapsed_task_seconds"]), "durable choice precedes refine intent")
    need(row["generation_call_wall_seconds"] >= attempt["wall_to_synchronization_seconds"]
         + row["score_reduction_wall_seconds"] + row["whole_output_validation_wall_seconds"], "online nested call spans")
    compact = {key: row[key] for key in ("packet_index", "slot", "policy", "action", "record_ordinal", "raw_text", "raw_text_sha256",
               "output_token_ids", *COSTS, "score_reduction_wall_seconds", "whole_output_validation_wall_seconds", "decision_ticket")}
    compact.update(features=raw_features(packet["damaged_text"], row, "uncertainty10") if action == "initial" else None,
                   output_persistence_wall_seconds=attempt["output_persistence_wall_seconds"],
                   dispatch_elapsed_task_seconds=attempt["dispatch_elapsed_task_seconds"],
                   decoded_record_sha256=entry["record_artifact"]["decoded_sha256"])
    return compact, replay


def expected_choice(policy, initial, gate):
    need(policy in POLICIES and initial["action"] == "initial" and initial["policy"] == policy, "online decision sees its own initial")
    tokens = initial["output_token_count"]
    if policy == PRIMARY:
        values = initial["features"]
        return {"features": values, **decide(values, tokens, gate["heads"], "uncertainty10", "ndu", 1/256, budget=128)}
    action = "refine" if policy == "always_refine/raw" else "initial"
    return {"features": None, "action": action, "refinement_admissible": tokens + 64 <= 128,
            "reserved_output_tokens": 64 if action == "refine" else 0, "fixed_baseline": True}
