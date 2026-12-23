"""Fixed real selected paths, then saved-array checks; no whole-tree model evaluation."""
from collections import Counter
import time
import traceback

import numpy as np
import torch

from cost_trace import need
from model_inputs import input_rows, target_rows, load_model, model_identity, set_arm, saved_batch
from path_attempt import attempt_path
from saved_compare import compare_path
from selected_io import Output

PLAN = {"seeds": [7103, 8207, 9301], "edits": {"7103": -10, "8207": -8, "9301": -8},
        "input_rows": 32, "witness_routes": ["STOP", "T", "TI", "I", "IT"], "witness_row": 0,
        "natural_paths": 192, "witness_paths": 30, "total_paths": 222,
        "max_nodes": 870, "max_raw_u64": 768, "max_linear_calls": 2166, "max_macs": 3118848,
        "max_audit_fraction_tables": 1740, "npz_decodes": 14, "required_free_bytes": 134217728}


def run(bindings, output, checkpoint):
    io, decodes, attempts, delivered, model_rows, audits = Output(output), [], [], [], [], []
    result = dict(passed=False, plan=PLAN, failures=[], optimizer_updates=0, critic_forwards=0,
                  full_tree_forwards=0, source_model="frozen STEP600 JointLowCost CPU float64")
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        need(torch.__version__ == "2.14.0+cpu" and np.__version__ == "2.3.5"
             and torch.get_num_threads() == torch.get_num_interop_threads() == 1, "fixed_numerical_environment")
        rng_before = torch.get_rng_state().clone()
        x, ids = input_rows(bindings["public_inputs"], decodes)
        for seed in PLAN["seeds"]:
            checkpoint()
            model, original = load_model(bindings["models"][str(seed)], seed, decodes)
            alpha, beta = model.alpha.detach().clone(), model.beta.detach().clone()
            model_row = dict(seed=seed, original=original, arms=[], restored=None)
            model_rows.append(model_row)
            try:
                with torch.no_grad():
                    for arm, c in (("baseline", 0.0), ("edited", float(PLAN["edits"][str(seed)]))):
                        set_arm(model, alpha, beta, c)
                        prepared = model_identity(model)
                        need({k: v for k, v in prepared.items() if k not in ("parameter::alpha", "parameter::beta")}
                             == {k: v for k, v in original.items() if k not in ("parameter::alpha", "parameter::beta")},
                             "unedited_model_identity")
                        arm_row = dict(arm=arm, c=c, before=prepared, after=None)
                        model_row["arms"].append(arm_row)
                        specs = [(0, route) for route in PLAN["witness_routes"]] + [(r, None) for r in range(32)]
                        try:
                            for row, witness in specs:
                                checkpoint()
                                spec = dict(seed=seed, input_id=int(ids[row]), row=row, arm=arm, witness=witness)
                                attempt = {}
                                attempts.append(attempt)
                                try:
                                    image = attempt_path(model, x[row:row + 1], spec, attempt)
                                    delivered.append(image.detach().numpy().copy())
                                    checkpoint()
                                finally:
                                    io.append("PATHS.jsonl.gz", attempt)
                        finally:
                            arm_row["after"] = model_identity(model)
                            need(arm_row["after"] == prepared, "path_mutated_model")
            finally:
                with torch.no_grad():
                    set_arm(model, alpha, beta, 0.0)
                model_row["restored"] = model_identity(model)
                need(model_row["restored"] == original, "original_baseline_restored")
            del model
        need(len(attempts) == len(delivered) == PLAN["total_paths"] and all(a["complete"] for a in attempts),
             "all_222_paths_returned")
        need(torch.equal(torch.get_rng_state(), rng_before), "no_torch_rng_change_after_imports")
        result["torch_rng_unchanged_after_imports"] = True
        result["all_paths_returned_before_target_decode"] = True
        target, label, target_ids = target_rows(bindings["targets"], decodes)
        need(np.array_equal(ids, target_ids), "post_return_target_ids")
        audit_began, audit_cpu = time.perf_counter_ns(), time.process_time_ns()
        for seed in PLAN["seeds"]:
            checkpoint()
            saved = saved_batch(bindings["saved_batches"][str(seed)], ids, decodes, seed)
            for index, attempt in enumerate(attempts):
                spec = attempt["request"]
                if spec["seed"] != seed:
                    continue
                checkpoint()
                audit = dict(index=index, request=spec, comparison={})
                audits.append(audit)
                w, c = time.perf_counter_ns(), time.process_time_ns()
                try:
                    compare_path(attempt["path"], delivered[index], saved, spec["row"],
                                 target[spec["row"]], int(label[spec["row"]]), audit["comparison"])
                except BaseException:
                    audit["error"] = traceback.format_exc()
                    raise
                finally:
                    audit.update(wall_ns=time.perf_counter_ns() - w, cpu_ns=time.process_time_ns() - c)
                    io.append("COMPARISONS.jsonl.gz", audit)
            del saved
        result["post_return_audit_time"] = dict(wall_ns=time.perf_counter_ns() - audit_began,
                                                cpu_ns=time.process_time_ns() - audit_cpu)
        finalize_tables(attempts, audits, ids, io, result, len(decodes))
    except BaseException:
        result["passed"] = False
        result["failures"].append(traceback.format_exc())
    finally:
        try:
            io.json("LAST_ATTEMPT.json", attempts[-1] if attempts else {})
            io.json("LAST_COMPARISON.json", audits[-1] if audits else {})
            io.json("MODEL_IDENTITIES.json", model_rows)
            io.json("DECODE_EVENTS.json", decodes)
            io.arrays("DELIVERED_IMAGES.npz", {"image": np.array(delivered, dtype=np.float64).reshape(-1, 64)})
        except BaseException:
            result["passed"] = False
            result["failures"].append(traceback.format_exc())
        io.close()
        result.update(io_errors=io.errors, stream_uncompressed_bytes=io.raw_sizes,
                      attempts_started=len(attempts), paths_returned=len(delivered), audit_attempts=len(audits),
                      elapsed_before_result_wall_ns=time.perf_counter_ns() - began,
                      elapsed_before_result_cpu_ns=time.process_time_ns() - cpu,
                      inference_does_not_receive_targets=True, inference_does_not_receive_saved_tree=True,
                      timing_scope="recorded/checked CPU paths, with load/audit/IO separately observable; no speed claim")
        result["passed"] = result["passed"] and not io.errors
        io.json("RESULT.json", result)
    return result


def finalize_tables(attempts, audits, ids, io, result, decode_count):
    groups, pairs = [], []
    for seed in PLAN["seeds"]:
        by_arm = {}
        for arm in ("baseline", "edited"):
            by_arm[arm] = {a["request"]["input_id"]: a["comparison"] for a in audits
                          if a["request"]["seed"] == seed and a["request"]["arm"] == arm
                          and a["request"]["witness"] is None}
            for mode in ("natural", "witness"):
                subset = [a for a in attempts if a["request"]["seed"] == seed and a["request"]["arm"] == arm
                          and (a["request"]["witness"] is None) == (mode == "natural")]
                groups.append(dict(seed=seed, arm=arm, mode=mode, count=len(subset),
                    routes=dict(Counter(a["path"]["route"] for a in subset)), macs=sum(a["path"]["macs"] for a in subset),
                    attempt_wall_ns=sum(a["wall_ns"] for a in subset), attempt_cpu_ns=sum(a["cpu_ns"] for a in subset)))
        need(set(by_arm["baseline"]) == set(by_arm["edited"]) == set(map(int, ids)), "all_natural_pairs")
        for input_id in map(int, ids):
            left, right = by_arm["baseline"][input_id], by_arm["edited"][input_id]
            pairs.append(dict(seed=seed, input_id=input_id,
                **{key: right[key] - left[key] for key in ("quality", "reward", "macs", "pixel_error")}))
    natural = [a for a in attempts if a["request"]["witness"] is None]
    witness = [a for a in attempts if a["request"]["witness"] is not None]
    totals = dict(paths=len(attempts), natural_paths=len(natural), witness_paths=len(witness),
        nodes=sum(len(a["path"]["draws"]) for a in attempts), raw_u64=sum(len(a["path"]["draws"]) for a in natural),
        linear_calls=sum(len(a["path"]["linear_calls"]) for a in attempts), macs=sum(a["path"]["macs"] for a in attempts),
        audit_fraction_tables=2 * sum(len(a["path"]["draws"]) for a in attempts), npz_decodes=decode_count, comparisons=len(audits))
    need((len(natural), len(witness), len(audits), decode_count) == (192, 30, 222, 14), "fixed_observed_counts")
    for key in ("nodes", "raw_u64", "linear_calls", "macs", "audit_fraction_tables"):
        need(totals[key] <= PLAN["max_" + key], "fixed_work_cap:" + key)
    need(sum(a["path"]["macs"] for a in witness) == 335616, "all_directed_route_costs")
    io.json("GROUPS.json", groups)
    io.json("PAIRED_REALIZATIONS.json", dict(scope="96 paired single realizations; not CE estimates or deployment claims", rows=pairs))
    result.update(passed=True, observed=totals, groups=groups,
                  natural_negative_delta_counts={k: sum(r[k] < 0 for r in pairs) for k in ("quality", "reward", "macs")})
