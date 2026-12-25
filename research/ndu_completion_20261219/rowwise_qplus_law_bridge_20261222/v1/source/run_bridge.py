"""One fixed selected-path witness phase followed by charged full row-wise audit."""
import hashlib
import time
import traceback
import numpy as np
import torch
from forward_ledger import need
from pinned_inputs import public_rows, target_rows, load_model, model_identity, Arms, saved_batch
from saved_anchor import load_anchor
from attempt_bridge import live, audit
from transfer_bounds import finish
from bridge_io import Output
from work_accounting import Work

PLAN = {"arms": ["baseline", "V3_proposed"], "directed_witness": {"actor_calls": 54, "actor_macs": 15552, "after_T_token": 1, "dense_calls": 246, "draft_calls": 30, "fixture_change_on_refusal": False, "generator_linear_calls": 192, "generator_macs": 320064, "image_refiner_calls": 18, "initial_token": 0, "input_index": 0, "paths": 30, "positive_count_required": True, "qplus_compile": 102, "random_draws": 0, "reference_node_checks": 102, "routes": ["STOP", "T", "TI", "I", "IT"], "text_refiner_calls": 18, "total_macs": 335616}, "full_audit": {"actor_calls": 368640, "actor_macs": 106168320, "corresponding_leaf_law_comparisons": 983040, "dense_calls": 774144, "draft_calls": 1536, "fraction_node_checks_old_and_new": 801792, "generator_linear_calls": 405504, "generator_macs": 939835392, "image_refiner_calls": 168960, "new_qplus_CE_interval_calls": 3072, "new_qplus_compile": 400896, "new_reward_evaluations": 491520, "qplus_laws_old_and_new": 6144, "qplus_leaf_numerators": 1966080, "reward_fraction_difference_evaluations": 491520, "text_refiner_calls": 30720, "total_macs": 1046003712}, "grid_size": 4503599627370496, "inputs_per_seed": 512, "leaf_common_denominator_power": 208, "leaves_per_arm_input": 320, "observed": None, "phase": "planned_not_executed", "proposed_resources": {"cpu_quota_percent": 200, "host_seconds": 1020, "memory_max_bytes": 2147483648, "output_limit_bytes": 1073741824, "owner_kill_grace_seconds": 5, "owner_seconds": 960, "owner_term_grace_seconds": 5, "prestart_free_bytes": 2147483648, "science_seconds": 900}, "rows": 1536, "schema": "hepta.rowwise-qplus.v3-law.work-plan.v1", "seeds": [7103, 8207, 9301], "total": {"actor_calls": 368694, "actor_macs": 106183872, "backward_calls": 0, "dense_calls": 774390, "draft_calls": 1566, "fraction_node_checks": 801894, "generator_linear_calls": 405696, "generator_macs": 940155456, "gpu_calls": 0, "image_refiner_calls": 168978, "model_tree_calls": 0, "native_calls": 0, "npz_opens": 59, "old_batch_body_forwards": 0, "optimizer_updates": 0, "qplus_compile": 400998, "random_draws": 0, "selected_old_batch_members": 1344, "text_refiner_calls": 30738, "total_macs": 1046339328, "unique_npz_inputs": 58}}


def error(result, phase):
    entry = dict(phase=phase, traceback=traceback.format_exc())
    result["failures"].append(entry)
    if result["first_error"] is None:
        result["first_error"] = entry


def attempt_save(result, phase, operation):
    try:
        operation()
        return True
    except BaseException:
        error(result, phase)
        return False


def public_identity(x, ids):
    return dict(x=hashlib.sha256(x.detach().numpy().astype("<f8", copy=False).tobytes()).hexdigest(),
                ids=hashlib.sha256(ids.astype("<i8", copy=False).tobytes()).hexdigest())


def witnesses(models, x, ids, io, work, checkpoint, result):
    delivered, records = [], result["witnesses"]
    for entry in models:
        seed, model, arms = entry["seed"], entry["model"], entry["arms"]
        for arm in ("baseline", "edited"):
            for route in PLAN["directed_witness"]["routes"]:
                spec = dict(seed=seed, arm=arm, input_index=0, input_id=int(ids[0]), route=route)
                record = {}
                records.append(record)
                image = live(model, x[:1], spec, arms, checkpoint, io, work, record)
                delivered.append(image.detach().numpy().copy())
    expected = [dict(seed=s, arm=a, input_index=0, input_id=int(ids[0]), route=r)
                for s in PLAN["seeds"] for a in ("baseline", "edited")
                for r in PLAN["directed_witness"]["routes"]]
    need([r["spec"] for r in records] == expected and len(delivered) == 30
         and all(r["complete"] and r["outer_restore_observed"] is True for r in records),
         "exact_30_witness_combinations_and_order")
    io.arrays("WITNESS_IMAGES.npz", dict(images=np.stack(delivered)))
    io.close_stream("WITNESSES.jsonl.gz")
    need(not io.errors, "witness_evidence_closed")
    return records


def volume_arrays(rows, indices):
    need(rows and len(rows) == len(indices) <= 32, "bounded_nonempty_volume")
    keys = set(rows[0])
    need(all(set(r) == keys for r in rows), "complete_volume_array_schema")
    values = {k: np.stack([r[k] for r in rows]) for k in sorted(keys)}
    values["input_index"] = np.asarray(indices, dtype=np.int64)
    return values


def audit_seed(entry, pins, x, ids, target, label, witnesses, io, work, checkpoint, result):
    seed, model, arms = entry["seed"], entry["model"], entry["arms"]
    anchor = load_anchor(pins["result"], seed, entry["original"], entry["checkpoint_metadata"])
    io.json(str(seed) + "/ANCHOR.json", anchor[2])
    metrics = []
    selected = [r for r in witnesses if r["spec"]["seed"] == seed]
    need(len(selected) == 10 and all(r["complete"] for r in selected), "seed_witness_set")
    for start in range(0, 512, 32):
        checkpoint()
        batch = saved_batch(pins["batches"][str(start)], ids, result["decodes"], seed, start)
        arrays_rows, indices, primary = [], [], None
        name = str(seed) + "/AUDIT_" + str(start).zfill(3) + ".jsonl.gz"
        volume = dict(seed=seed, start=start, complete=False, rows=0, jsonl=name)
        result["volumes"].append(volume)
        try:
            for index in range(start, start + 32):
                row, arrays = {}, {}
                result["last_row"] = row
                spec = dict(seed=seed, input_index=index, input_id=int(ids[index]))
                try:
                    measured = audit(model, x[index:index + 1], spec, arms, checkpoint, io, work, name,
                                     row, arrays, batch, target[index], int(label[index]), selected)
                    metrics.append(measured)
                    arrays_rows.append(arrays)
                    indices.append(index)
                except BaseException:
                    error(result, "row_attempt")
                    if arrays:
                        attempt_save(result, "partial_row_arrays",
                            lambda: io.arrays(str(seed) + "/PARTIAL_" + str(index).zfill(3) + ".npz", arrays))
                    raise
                checkpoint()
        except BaseException as caught:
            primary = caught
            error(result, "volume")
        finally:
            volume["rows"] = len(indices)
            if arrays_rows:
                volume["arrays"] = str(seed) + "/ARRAYS_" + str(start).zfill(3) + ".npz"
                volume["arrays_saved"] = attempt_save(result, "volume_arrays",
                    lambda: io.arrays(volume["arrays"], volume_arrays(arrays_rows, indices)))
            io.close_stream(name)
            volume["complete"] = (primary is None and indices == list(range(start, start + 32))
                                  and volume.get("arrays_saved") is True and not io.errors)
        if primary is not None:
            raise primary
        need(volume["complete"], "complete_volume")
        del batch, arrays_rows
    need([m["input_index"] for m in metrics] == list(range(512)), "complete_per_seed_input_order")
    summary = finish(anchor, metrics)
    io.json(str(seed) + "/SUMMARY.json", summary)
    result["seeds"].append(summary)
    return summary


def run(bindings, output, checkpoint):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = dict(schema="hepta.rowwise-qplus-bridge.actual.v1", passed=False, plan=PLAN, first_error=None,
                  failures=[], decodes=[], witnesses=[], volumes=[], seeds=[], models=[], last_row={},
                  target_read_gate_passed=False, targets_decoded_after_all_witnesses=False,
                  work_plan_validated=False, all_seed_bridge_positive=None)
    io, models, work, input_before, x, ids = None, [], Work(), None, None, None
    try:
        io = Output(output)
        checkpoint()
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        need(torch.__version__ == "2.14.0+cpu" and np.__version__ == "2.3.5"
             and torch.get_num_threads() == torch.get_num_interop_threads() == 1, "fixed_numerical_environment")
        x, ids = public_rows(bindings["data"], result["decodes"])
        input_before = public_identity(x, ids)
        result["public_identity_before"] = input_before
        io.json("PUBLIC_INPUT_ORDER.json", dict(ids=ids.tolist(), identity=input_before))
        for seed in PLAN["seeds"]:
            checkpoint()
            model, original, metadata = load_model(bindings["models"][str(seed)], seed, result["decodes"])
            entry = dict(seed=seed, model=model, original=original, checkpoint_metadata=metadata, arms=None)
            models.append(entry)
            entry["arms"] = Arms(model, seed, bindings["v3"][str(seed)]["proposal"])
        need([e["seed"] for e in models] == PLAN["seeds"], "complete_model_order")
        live_wall, live_cpu = time.perf_counter_ns(), time.process_time_ns()
        records = witnesses(models, x, ids, io, work, checkpoint, result)
        result["witness_phase"] = dict(wall_ns=time.perf_counter_ns() - live_wall,
                                      cpu_ns=time.process_time_ns() - live_cpu)
        need(public_identity(x, ids) == input_before, "witness_public_inputs_unchanged")
        result["target_read_gate_passed"] = True
        target, label = target_rows(bindings["data"], result["decodes"], records)
        result["targets_decoded_after_all_witnesses"] = True
        audit_wall, audit_cpu = time.perf_counter_ns(), time.process_time_ns()
        for entry in models:
            audit_seed(entry, bindings["v3"][str(entry["seed"])], x, ids, target, label,
                       records, io, work, checkpoint, result)
        result["audit_phase"] = dict(wall_ns=time.perf_counter_ns() - audit_wall,
                                    cpu_ns=time.process_time_ns() - audit_cpu)
        need(len(result["volumes"]) == 48 and all(v["complete"] for v in result["volumes"])
             and [s["seed"] for s in result["seeds"]] == PLAN["seeds"], "complete_three_seed_audit")
        result["observed"] = work.validate(PLAN, result["decodes"])
        result["work_plan_validated"] = True
        result["all_seed_bridge_positive"] = all(s["strict_bridge_positive"] for s in result["seeds"])
        result["passed"] = True
    except BaseException:
        error(result, "science")
    finally:
        for entry in models:
            model, arms = entry["model"], entry["arms"]
            row = dict(seed=entry["seed"], before=entry["original"], restored=None,
                       arm_identity_calls=arms.calls if arms is not None else None)
            result["models"].append(row)
            try:
                if arms is not None:
                    with torch.inference_mode():
                        arms("baseline")
                row["after"] = model_identity(model)
                row["restored"] = row["after"] == entry["original"]
                need(row["restored"] and "linear" not in vars(model), "final_original_model_and_binding")
                row["observer_binding_original"] = True
                row["arm_identity_calls"] = arms.calls if arms is not None else None
            except BaseException:
                error(result, "final_model_restore")
        if x is not None:
            try:
                result["public_identity_after"] = public_identity(x, ids)
                need(result["public_identity_after"] == input_before, "final_public_inputs")
            except BaseException:
                error(result, "final_public_identity")
        result["observed"] = work.snapshot(result["decodes"])
        if io is not None:
            for name, value in (("LAST_ROW.json", result["last_row"]), ("DECODE_EVENTS.json", result["decodes"]),
                                ("MODEL_IDENTITIES.json", result["models"]), ("VOLUMES.json", result["volumes"])):
                attempt_save(result, "final_" + name, lambda n=name, v=value: io.json(n, v))
            io.close()
            result["io"] = io.report()
        result.update(elapsed_before_result_wall_ns=time.perf_counter_ns() - began,
                      elapsed_before_result_cpu_ns=time.process_time_ns() - cpu,
                      inference_inputs="current returned state only; labels/targets/old arrays first used after 30 directed paths",
                      path_spent_scope="Per-history registered dense MAC; does not include separate full-audit work.",
                      audit_spent_scope="All executed counterfactual dense calls; loading, compilation, exact arithmetic, checks and IO have wall/CPU records.",
                      random_scope="Zero sampling/RNG calls in this scientific source; no claim of zero internal initialization RNG.",
                      output_law_scope="Same 320 history labels; new image-word pushforward only, old image payload absent.",
                      timing_scope="Recorded and checked CPU execution, not production latency or a speed comparison.",
                      no_retraining=True, four_modal_completion=False)
        result["passed"] = bool(result["passed"] and not result["failures"] and io is not None and not io.errors
                                and len(result["models"]) == 3 and all(r["restored"] is True for r in result["models"]))
        compact = {k: v for k, v in result.items() if k not in ("witnesses", "last_row")}
        if io is not None:
            io.json("RESULT.json", compact)
    return compact
