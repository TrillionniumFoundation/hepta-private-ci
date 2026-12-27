"""Real bounded native updates for five explicit sequential-memory mechanisms."""
import time

from memory_data import replay_batch, validate_training_family
from memory_math import (batch_gradient, checked_weights, label_numerator, prediction_numerator,
                         rebase_fast, selection_gate, sum_banks)
from t7_contract import ARMS, S, append, digest, encoded, validate_protocol

FAST_ARMS = {"fast_only", "fast_slow_always", "fast_slow_guarded"}


def snapshot(state, stage, native):
    first, second = list(state[0]), list(state[1])
    effective = sum_banks(first, second)
    return {"stage": stage, "banks_q32": [first, second], "effective_q32": effective,
            "native_return_sequence": native.completed,
            "state_sha256": digest({"banks_q32": [first, second], "effective_q32": effective})}


def actual_update(identity, target, forward, rows, targets, divisor, target_kinds, native, log):
    cpu, wall = time.process_time(), time.perf_counter()
    checked_weights(target)
    gradient = batch_gradient(forward, rows, targets, divisor)
    before = native.calls
    intent = {**identity, "phase": "intent", "target_before_q32": list(target),
              "forward_weights_q32": list(forward), "forward_sha256": digest(forward),
              "example_ids": [row["id"] for row in rows], "examples_sha256": digest(rows),
              "target_kinds": target_kinds, "target_numerators": targets,
              "target_denominator": 32 * S, "gradient": gradient,
              "native_sequence_first": native.sequence + 1, "native_expected_count": 4}
    append(log, intent, durable=True)
    delta = [native.delta(value) for value in gradient["values"]]
    # eta=1/4 and m=-1 give exactly trunc_toward_zero(-raw_gradient/4).
    unclipped = [(-1 if raw > 0 else 1) * (abs(raw) // 4) for raw in gradient["q32"]]
    if delta != unclipped or native.calls - before != 4:
        raise AssertionError("Native update clipped, differed or did not complete four returns")
    candidate = checked_weights([value + change for value, change in zip(target, delta)])
    returned = {**identity, "phase": "returned", "target_after_q32": candidate,
                "delta_q32": delta, "native_sequence_last": native.completed,
                "cpu_seconds_before_return_record": time.process_time() - cpu,
                "wall_seconds_before_return_record": time.perf_counter() - wall,
                "gradient_example_visits": len(rows), "projection_or_clipping": False}
    append(log, returned, durable=True)
    return candidate


def fit_stream(family, arm, protocol, native, update_log, block_log):
    """No target parameters, Evaluation examples or assessment callbacks accepted."""
    validate_training_family(family)
    validate_protocol(protocol)
    if arm not in ARMS:
        raise ValueError("Unknown fixed arm")
    seed = family["seed"]
    fast_arm = arm in FAST_ARMS
    state = [[0] * 4, [0] * 4]
    buffers, select = {}, {}
    rows = []
    start_call = native.calls
    cpu, wall = time.process_time(), time.perf_counter()
    for block in family["blocks"]:
        block_cpu, block_wall = time.process_time(), time.perf_counter()
        number, task = block["block"], block["task"]
        identity = {"seed": seed, "arm": arm, "block": number, "task": task, "visit": block["visit"]}
        before_block_calls = native.calls
        before_reset = snapshot(state, "before_block_reset", native)
        if arm == "reset_retrain":
            state = [[0] * 4, [0] * 4]
        elif fast_arm:
            state[1] = [0] * 4
        if block["new_select"]:
            if task in select:
                raise ValueError("A task cannot reveal Select twice")
            select[task] = list(block["new_select"])
        if task not in select:
            raise ValueError("Missing current task Select")
        current = block["train"]
        checkpoints = [snapshot(state, "after_reset_before_current", native)]
        fast_cpu, fast_wall = time.process_time(), time.perf_counter()
        for step in range(4):
            bank = 1 if fast_arm else step % 2
            batch = current[4 * step:4 * (step + 1)]
            state[bank] = actual_update({**identity, "update_phase": "current", "step": step,
                                        "target_bank": bank}, state[bank], sum_banks(*state), batch,
                                       [label_numerator(row) for row in batch], 1,
                                       ["Train_label"] * 4, native, update_log)
            checkpoints.append(snapshot(state, f"after_current_{4 * (step + 1)}", native))
        fast_cost = {"cpu_seconds": time.process_time() - fast_cpu,
                     "wall_seconds": time.perf_counter() - fast_wall}
        hot_teacher = sum_banks(*state)
        reference = list(state[0]) if fast_arm else list(hot_teacher)
        slow_candidate = list(state[0])
        teacher_predictions = 0
        batch_plan = []
        consolidation_cpu, consolidation_wall = time.process_time(), time.perf_counter()
        for step in range(2):
            batch, current_mask = replay_batch(number, step, current, buffers, task)
            if fast_arm:
                targets = [prediction_numerator(hot_teacher, row) if current_row else label_numerator(row)
                           for row, current_row in zip(batch, current_mask)]
                kinds = ["frozen_hot_teacher" if flag else "old_Train_label" for flag in current_mask]
                teacher_predictions += sum(current_mask)
                slow_candidate = actual_update({**identity, "update_phase": "consolidation", "step": step,
                                                "target_bank": "candidate_slow"},
                                               slow_candidate, slow_candidate, batch, targets, 2, kinds,
                                               native, update_log)
            else:
                bank = step
                targets = [label_numerator(row) for row in batch]
                kinds = ["current_Train_label" if flag else "old_Train_label" for flag in current_mask]
                state[bank] = actual_update({**identity, "update_phase": "replay", "step": step,
                                            "target_bank": bank}, state[bank], sum_banks(*state), batch,
                                           targets, 2, kinds, native, update_log)
            batch_plan.append({"step": step, "ids": [row["id"] for row in batch],
                               "current_task_flags": current_mask, "target_kinds": kinds})
        candidate = slow_candidate if fast_arm else sum_banks(*state)
        gate_cpu, gate_wall = time.process_time(), time.perf_counter()
        gate = selection_gate(reference, candidate, select, task)
        gate_cost = {"cpu_seconds": time.process_time() - gate_cpu,
                     "wall_seconds": time.perf_counter() - gate_wall}
        if arm == "fast_only":
            accepted, reason = False, "mechanism_ablation_always_rejects_computed_candidate"
        elif arm == "fast_slow_guarded":
            accepted, reason = gate["accept"], "predeclared_Select_point_gate"
        else:
            accepted, reason = True, "predeclared_unconditional_adoption"
        if fast_arm and accepted:
            rebased = rebase_fast(state[0], state[1], candidate)
            state = [list(candidate), rebased]
        hot = snapshot(state, "after_consolidation_hot", native)
        if fast_arm and hot["effective_q32"] != hot_teacher:
            raise AssertionError("A fast/slow adoption or rejection changed the hot model")
        if fast_arm:
            state[1] = [0] * 4
        durable = snapshot(state, "durable_after_boundary", native)
        consolidation_cost = {"cpu_seconds": time.process_time() - consolidation_cpu,
                              "wall_seconds": time.perf_counter() - consolidation_wall}
        buffers[task] = list(current[-4:])
        actual_calls = native.calls - before_block_calls
        if actual_calls != 24:
            raise AssertionError("A complete block must retain all 24 actual native returns")
        row = {**identity, "before_reset": before_reset, "current_learning_checkpoints": checkpoints,
               "hot": hot, "durable": durable,
               "consolidation": {"reference_q32": reference, "candidate_q32": list(candidate),
                                 "hot_teacher_q32": hot_teacher if fast_arm else None,
                                 "accepted": accepted, "reason": reason, "gate": gate,
                                 "gate_controls_adoption": arm == "fast_slow_guarded",
                                 "hot_sum_identity_checked": fast_arm,
                                 "native_calls_even_if_rejected": 8, "replay_batches": batch_plan},
               "buffer_after_ids": {key: [example["id"] for example in value] for key, value in sorted(buffers.items())},
               "select_ids": {key: [example["id"] for example in value] for key, value in sorted(select.items())},
               "resource_accounting": {"persistent_bank_scalars": 8, "candidate_extra_scalars": 4 if fast_arm else 0,
                                       "current_batch_rows": 16, "replay_rows": sum(map(len, buffers.values())),
                                       "select_rows": sum(map(len, select.values())),
                                       "replay_json_bytes": len(encoded(buffers)), "select_json_bytes": len(encoded(select)),
                                       "peak_process_memory_measured_by_outer_runner": True},
               "native_calls": actual_calls, "gradient_updates": 6, "gradient_example_visits": 32,
               "new_train_presentations": 16, "teacher_example_predictions": teacher_predictions,
               "selector_example_predictions": gate["selector_example_predictions"],
               "costs": {"fast": fast_cost, "consolidation_including_gate": consolidation_cost,
                         "gate": gate_cost,
                         "rejected_consolidation": consolidation_cost if not accepted else {"cpu_seconds": 0, "wall_seconds": 0},
                         "block_cpu_seconds_before_record": time.process_time() - block_cpu,
                         "block_wall_seconds_before_record": time.perf_counter() - block_wall}}
        append(block_log, row, durable=True)
        rows.append(row)
    return {"seed": seed, "arm": arm, "training_input_sha256": digest(family), "blocks": rows,
            "native_sequence_first": start_call + 1, "native_sequence_last": native.completed,
            "native_calls": native.calls - start_call,
            "final_banks_q32": [list(bank) for bank in state],
            "accepted_consolidations": sum(row["consolidation"]["accepted"] for row in rows),
            "rejected_consolidations": sum(not row["consolidation"]["accepted"] for row in rows),
            "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall,
            "production_owner_or_adoption_authority": False}
