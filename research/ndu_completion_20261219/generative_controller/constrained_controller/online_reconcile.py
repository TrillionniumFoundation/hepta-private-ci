"""Reconcile fresh decisions, durable prefix tickets and observed online costs."""
import json

from freeze_decisions import ledger, need, sha
from .contracts import CORE
from .data import finite_nonnegative
from .online_semantics import POLICIES, expected_choice, schedule
from .predict import DIAGNOSTICS


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def reconcile(values, indexed, entries, gate_sha):
    decisions_doc, runs_doc = values["DECISIONS.json"], values["POLICY_RUNS.json"]
    runtime, gate = values["RUN_MANIFEST.json"], values["ONLINE_GATE.json"]
    decisions, runs = decisions_doc["decisions"], runs_doc["policy_runs"]
    need(len(decisions) == len(runs) == 96, "all online policy slots completed")
    packets = {row["packet_index"]: row for row in values["INPUTS.json"]["packets"]}
    expected_calls, normalized = [], {policy: [] for policy in POLICIES}
    previous_ticket_time = 0.0
    for expected, decision, run in zip(schedule(), decisions, runs):
        slot, index, policy = expected["slot"], expected["packet_index"], expected["policy"]
        need(all(decision[key] == value and run[key] == value for key, value in expected.items()), "online decision/run rotation")
        need(decision["schema"] == "hepta.ndu.constrained-online-decision.v1"
             and run["schema"] == "hepta.ndu.constrained-online-policy-run.v1", "online decision/run schemas")
        initial = indexed[2*slot]
        need(initial["action"] == "initial" and initial["decision_ticket"] is None, "fresh initial with no future ticket")
        choice = expected_choice(policy, initial, gate)
        need(all(decision[key] == value for key, value in choice.items()), "recomputed online choice")
        need(decision["chosen_before_refine_dispatch"] is True and decision["initial_record_ordinal"] == 2*slot
             and decision["initial_record_decoded_sha256"] == initial["decoded_record_sha256"]
             and decision["initial_raw_text_sha256"] == initial["raw_text_sha256"]
             and decision["initial_output_token_count"] == initial["output_token_count"], "choice binds fresh retained initial")
        need(decision["online_gate_sha256"] == gate_sha
             and decision["inference_source_sha256"] == CORE["constrained_controller/inference.py"]
             and decision["uncertainty_source_sha256"] == CORE["constrained_controller/uncertainty_observation.py"], "choice source/gate identity")
        finite_nonnegative(decision["control_compute_wall_seconds"], "online control computation")
        ticket = run["decision_ticket"]
        need(all(ticket[key] == expected[key] for key in ("slot", "packet_index", "policy"))
             and ticket["decision_index"] == slot and ticket["decision_sha256"] == sha(canonical_bytes(decision)), "durable ticket decision identity")
        prefix = {"schema": decisions_doc["schema"], "decisions": decisions[:slot+1], "complete": False}
        need(ticket["decisions_prefix_sha256"] == sha(canonical_bytes(prefix)), "reconstructed durable decision prefix")
        ticket_time = ticket["durable_checkpoint_elapsed_task_seconds"]
        finite_nonnegative(ticket_time, "decision checkpoint task elapsed")
        need(previous_ticket_time <= initial["dispatch_elapsed_task_seconds"] <= ticket_time <= runtime["wall_seconds"],
             "causal initial/decision checkpoint clocks")
        previous_ticket_time = ticket_time
        prefix_rows = [initial]
        if choice["action"] == "refine":
            need(2*slot+1 in indexed, "selected refinement is actually observed")
            refined = indexed[2*slot+1]
            need(refined["decision_ticket"] == ticket, "refinement binds previously durable decision")
            prefix_rows.append(refined)
        else:
            need(2*slot+1 not in indexed, "stopped policy has no unexecuted branch presented as observed")
        expected_calls.extend(row["record_ordinal"] for row in prefix_rows)
        cost = ledger(prefix_rows)
        selected = prefix_rows[-1]
        need(run["selected_action"] == choice["action"] and run["selected_variant"] == "raw"
             and run["selected_record_ordinal"] == selected["record_ordinal"]
             and run["selected_record_decoded_sha256"] == selected["decoded_record_sha256"]
             and run["selected_output_sha256"] == selected["raw_text_sha256"], "selected online raw identity")
        mapping = {"actual_model_calls": "call_count", "input_tokens": "input_token_count", "output_tokens": "output_token_count",
                   "generation_call_wall_seconds": "generation_call_wall_seconds", "cuda_event_span_milliseconds": "cuda_event_span_milliseconds"}
        need(all(run[key] == cost[field] for key, field in mapping.items()) and cost["output_token_count"] <= 128, "actual online prefix costs")
        auxiliary = {field: sum(row[field] for row in prefix_rows) for field in DIAGNOSTICS}
        need(all(run[field] == auxiliary[field] for field in DIAGNOSTICS[:2]), "nested observation costs")
        need(run["control_compute_wall_seconds"] == decision["control_compute_wall_seconds"], "online control cost binding")
        elapsed = run["policy_elapsed_before_receipt_write_seconds"]
        finite_nonnegative(elapsed, "policy elapsed before receipt write")
        need(elapsed >= cost["generation_call_wall_seconds"] + auxiliary["output_persistence_wall_seconds"]
             + run["control_compute_wall_seconds"], "nested measured policy spans")
        normalized[policy].append({"packet_index": index, "damaged_text": packets[index]["damaged_text"],
            "selected_text": selected["raw_text"], "selected_action": choice["action"], "actual_cost": cost,
            "control_compute_wall_seconds": run["control_compute_wall_seconds"],
            "policy_elapsed_before_receipt_write_seconds": elapsed, "actual_call_diagnostics": auxiliary,
            "initial_raw_text_sha256": initial["raw_text_sha256"], "initial_output_token_ids": initial["output_token_ids"]})
    need([entry["record_ordinal"] for entry in entries] == expected_calls and set(indexed) == set(expected_calls), "exact observed branch sequence")
    attempts = runtime["generation_attempts"]
    need([attempt["record_ordinal"] for attempt in attempts] == expected_calls, "actual attempt sequence")
    dispatch_times = [indexed[ordinal]["dispatch_elapsed_task_seconds"] for ordinal in expected_calls]
    need(dispatch_times == sorted(dispatch_times) and all(0 <= value <= runtime["wall_seconds"] for value in dispatch_times), "ordered bounded physical intent times")
    need(128 <= len(expected_calls) <= 160 and all(runtime[field] == len(expected_calls) for field in
         ("dispatch_intents", "synchronized_completed_calls", "output_retained_calls"))
         and runtime["uncertain_physical_call_count"] == 0, "complete physical counts")
    policy_wall = sum(run["policy_elapsed_before_receipt_write_seconds"] for run in runs)
    need(policy_wall <= runtime["wall_seconds"], "policy clocks fit the full actual runtime")
    batch = {"all_recorded_call_cost": ledger(list(indexed.values())), "run_wall_seconds": runtime["wall_seconds"],
             "load_seconds": runtime["load_seconds"], "preflight_seconds": runtime["preflight_seconds"],
             "download_and_preflight_seconds": runtime["download_and_preflight_seconds"],
             "policy_elapsed_before_receipt_write_seconds_sum": policy_wall,
             "run_wall_outside_policy_spans_seconds": runtime["wall_seconds"] - policy_wall,
             "uncertain_physical_call_count": 0,
             **{field + "_sum": sum(row[field] for row in indexed.values()) for field in DIAGNOSTICS}}
    return {"policies": normalized, "actual_batch": batch, "primary_regularization": gate["regularization"],
            "counterfactual_prefix_replay": False, "target_free_admission_passed": True}
