"""Explicit one-shot qualification. Do not run before freeze and review."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys
import time
import traceback
from bundle_identity import HERE, digest, identity, load_upstream
from case_table import cases


def delta(after, before):
    return {k: v - before.get(k, 0) for k, v in after.items() if v != before.get(k, 0)}


def qualify(result, arrays, counts, expected_manifest):
    result["source_before"] = identity(expected_manifest)
    modules = load_upstream()
    upstream, checks = modules["root_dependencies"], modules["execution_checks"]
    policy_module, compiler = modules["observable_policy"], modules["policy_compiler"]
    import numpy as np
    np.seterr(over="raise", invalid="raise", divide="raise", under="ignore")
    from native_binding import FrozenNativeActor
    import native_lazy_runtime as runtime

    reference = HERE / "inputs/reference/weighted_floor_constrained_recovery_v2_20261225"
    export = json.loads((reference / "exports/recovery_v2/MODEL_EXPORT.json").read_bytes())
    selected_policy = json.loads((reference / "math_solver/results/recovery_v2/SELECTED_POLICY.json").read_bytes())
    prior = json.loads((reference / "results/recovery_v2/RUNTIME_QUALIFICATION.json").read_bytes())
    if not prior["passed"] or not selected_policy["qualification_passed"] or selected_policy["baseline_fallback"]:
        raise ValueError("The retained exact-floor selection was not qualified")
    selected, anchor, observed, mean, signal, provider = upstream.load()
    model = policy_module.RuntimeModel(selected, mean, signal)
    metadata = next(m for m in export["models"] if m["name"] == "selected")
    workload = json.loads((HERE / "WORKLOAD.json").read_bytes())
    generated_cases = [case for context in metadata["contexts"] for case in cases(context)]
    if json.loads(json.dumps(generated_cases)) != workload["cases"]:
        raise ValueError("The explicit frozen 172-trace workload differs from the admitted support")
    words = [tuple(c["word"]) for c in selected_policy["contexts"]]
    if words != [(0,)*5, (0,)*5] or model.model_id != runtime.MODEL_ID:
        raise ValueError("The fixed two-context constant Emit-floor deployment differs")
    policy = compiler.vertices(metadata, words)
    if policy.policy_id != runtime.POLICY_ID or prior["selected_policy_id"] != policy.policy_id:
        raise ValueError("The immutable selected lookup reference differs")
    original_rows = prior["actual_model_executions"]["selected"]["actual_paths"]
    original_masses = {(r["context"], tuple(map(tuple, r["path"]))): r["mass"] for r in original_rows}
    if len(original_masses) != 42:
        raise ValueError("The retained two-context reference path law is incomplete")
    result.update(profile=runtime.PROFILE, selected_model_id=model.model_id,
                  selected_policy_id=policy.policy_id, upstream_identity=modules["original_identity"])
    records, collapsed = [], defaultdict(list)
    result["actual_paths"] = records
    max_ce_error, maximum_mass_error = 0., 0.
    original_profile = sys.getprofile()

    def execute(data, native, buckets, outcomes, *, execution_model=None, **kwargs):
        sys.setprofile(checks.profiler(counts))
        try:
            return runtime.run(model if execution_model is None else execution_model,
                               policy, data, native, actor_buckets=buckets,
                               result_uniforms=outcomes, **kwargs)
        finally:
            sys.setprofile(original_profile)

    with np.load(reference / "results/recovery_v2/REPLAY_ARRAYS.npz", allow_pickle=False) as retained:
        with FrozenNativeActor(HERE / "inputs/native.so") as native:
            result["native_calls"] = native.calls
            result["native_binding"] = native.receipt
            for context in metadata["contexts"]:
                index = context["index"]
                law = provider.bind(observed[index:index+1])  # Offline oracle; never passed to runtime.
                path_numbers = {path: (number, key) for number, (path, key) in enumerate(checks.paths(context))}
                for case in cases(context):
                    before, native_before = dict(counts), len(native.calls)
                    run = execute(observed[index:index+1], native, case["actor_buckets"], case["result_uniforms"])
                    changes = delta(counts, before)
                    # Preserve the actual completed run before comparisons can reject it.
                    row = {**case, "validation_passed": False, "actual_path": run.path,
                        "actual_work_units": run.work_units, "remaining_units": run.remaining_units,
                        "actual_function_calls": changes, "ledger": run.ledger,
                        "actual_visits": [{k: v for k, v in visit.items() if k != "state_words"}
                                          for visit in run.visits]}
                    records.append(row)
                    for generation, visit in enumerate(run.visits):
                        arrays[f"c{index}_r{case['case_index']}_g{generation}_state"] = visit["state_words"].copy()
                    arrays[f"c{index}_r{case['case_index']}_outputs"] = run.outputs.copy()
                    depth = len(case["path"])
                    if (run.path != case["path"] or run.consumed_actor_buckets != case["consumed_buckets"]
                            or len(native.calls) - native_before != depth + 1
                            or run.work_units != case["work_units"]
                            or run.remaining_units != 40 - run.work_units
                            or run.visible_kernel_source_id != metadata["visible_kernel_source_id"]
                            or run.target_or_target_law_consumed or run.full_tree_computed_online
                            or run.floating_physics_executed_in_hia
                            or any(e["status"] != "completed" for e in run.ledger)):
                        raise AssertionError("The actual native/physical execution contract differs")
                    if ([visit["native_call"]["input_code"] for visit in run.visits] != case["native_input_codes"]
                            or [visit["native_call"]["returned_word"] for visit in run.visits] != case["native_expected_words"]):
                        raise AssertionError("The actual native input/return trace differs from the frozen workload")
                    for name, expected in (("observable_policy.lookup", depth+1),
                            ("visible_kernel.evaluate", depth), ("qvi.step", 16*depth),
                            ("qvi.initial_state", 1), ("original_prepare", 1)):
                        for status in ("calls", "completed"):
                            if changes.get(name + "." + status, 0) != expected:
                                raise AssertionError("Actual paid operations differ: " + name)
                    for name in ("full_tree.forward", "actor", "qvi.rollout", "original_target_map.bind",
                                 "original_joint_terminal.terminal", "weighted_implicit.solve",
                                 "qvi.pullback", "qvi.initial_pullback", "weighted_adapter.forward"):
                        if changes.get(name + ".calls", 0):
                            raise AssertionError("Forbidden offline/model operation occurred during deployment")
                    path_number, terminal_key = path_numbers[run.path]
                    key, mass = context["root_key"], 1.
                    for generation, visit in enumerate(run.visits):
                        node = context["nodes"][key]
                        state_raw = policy_module.words(visit["state_words"])
                        old_state = retained[f"selected_{index}_{path_number}_{generation}_state"]
                        if (visit["public_key"] != key or not visit["quote_reconciled"]
                                or state_raw != policy_module.words([node["state"]])
                                or state_raw != policy_module.words(old_state)):
                            raise AssertionError("Exact visible state differs from the retained full400 execution")
                        if visit["bucket_is_random_draw"]:
                            mass /= 16
                        elif generation != 2 or visit["bucket"] != 0:
                            raise AssertionError("Only the forced leaf may omit a random bucket")
                        if generation < depth:
                            action, sign = run.path[generation]
                            branch = node["refinements"][str(action)]
                            plus = visit["actual_probability_plus"]
                            if (visit["action"] != action or plus != branch["p_plus"]
                                    or visit["sampled_sign_for_audit_only"] != sign):
                                raise AssertionError("The actual selected innovation differs from the frozen law")
                            mass *= plus if sign == 1 else 1-plus
                            key = branch["plus" if sign == 1 else "minus"]
                        elif visit["action"] != 0:
                            raise AssertionError("The stated terminal action was not emitted")
                    if key != terminal_key or terminal_key != case["terminal_key"]:
                        raise AssertionError("Terminal public state identity differs")
                    prior_output = retained[f"selected_{index}_{path_number}_outputs"]
                    if policy_module.words(run.outputs) != policy_module.words(prior_output):
                        raise AssertionError("The actual terminal head bytes differ from the retained lookup execution")
                    terminal = upstream.dep.terminal.terminal(run.outputs, observed[index:index+1], law)
                    gross = float(terminal.value[0])
                    ce_error = abs(gross - context["nodes"][terminal_key]["terminal_ce"])
                    max_ce_error = max(max_ce_error, ce_error)
                    mass_error = abs(mass - case["expected_mass"])
                    maximum_mass_error = max(maximum_mass_error, mass_error)
                    if ce_error > 2e-13 or mass_error > 2e-15:
                        raise AssertionError("Terminal value or consumed-bucket mass differs")
                    row.update(mass=mass, original_terminal_ce=gross, validation_passed=True,
                               external_net_terminal_ce=gross - upstream.core.PRICE*run.work_units)
                    collapsed[index, run.path].append(mass)
            positive_counts = dict(counts)
            positive_native_calls = len(native.calls)
            if positive_native_calls != 348 or native.started != 348 or len(records) != 172:
                raise AssertionError("The full native prefix enumeration is incomplete")
            for name, expected in (("original_prepare.calls", 172), ("qvi.initial_state.calls", 172),
                                  ("qvi.step.calls", 2816), ("visible_kernel.evaluate.calls", 176),
                                  ("observable_policy.lookup.calls", 348)):
                if positive_counts.get(name, 0) != expected:
                    raise AssertionError("Positive execution count differs: " + name)
            result["positive_execution_counts"] = positive_counts
            result["positive_native_calls"] = positive_native_calls
            result["rejections"] = rejection_checks(execute, native, observed, counts,
                                                    upstream, policy_module, anchor, mean, signal)
            if len(native.calls) != positive_native_calls or native.started != positive_native_calls:
                raise AssertionError("A rejected admission unexpectedly reached native code")

    aggregated = {key: math.fsum(values) for key, values in collapsed.items()}
    if set(aggregated) != set(original_masses):
        raise AssertionError("The native paths do not cover exactly the retained law")
    maximum_aggregate_error = max(abs(value-original_masses[key]) for key, value in aggregated.items())
    context_masses = [math.fsum(r["mass"] for r in records if r["context"] == index) for index in (0, 1)]
    moment = math.fsum(r["mass"]*math.exp(-4*r["external_net_terminal_ce"]) for r in records)/2
    gross_moment = math.fsum(r["mass"]*math.exp(-4*r["original_terminal_ce"]) for r in records)/2
    metrics = {"moment": moment, "external_net_ce": -math.log(moment)/4,
               "gross_terminal_ce": -math.log(gross_moment)/4,
               "mean_work": math.fsum(r["mass"]*r["work_units"] for r in records)/2,
               "maximum_work": max(r["work_units"] for r in records)}
    metric_errors = {k: abs(v-prior["actual_selected_metrics"][k]) for k, v in metrics.items()}
    if (maximum_aggregate_error > 2e-13 or any(abs(x-1) > 2e-13 for x in context_masses)
            or max(metric_errors.values()) > 2e-12 or abs(metrics["mean_work"]-209/32) > 2e-13):
        raise AssertionError("The complete native policy law or global risk differs from the selected table")
    result.update(passed=True, metrics=metrics, metric_errors_against_retained_lookup=metric_errors,
        context_masses=context_masses, maximum_terminal_ce_error=max_ce_error,
        maximum_case_mass_error=maximum_mass_error, maximum_collapsed_path_mass_error=maximum_aggregate_error,
        aggregate_physical_paths=len(aggregated), positive_physical_paths=len(records),
        positive_depth_histogram=dict(Counter(len(r["path"]) for r in records)),
        source_after=identity(expected_manifest))


def rejection_checks(execute, native, observed, counts, upstream, policy_module, anchor, mean, signal):
    import numpy as np
    tests = [
        ("cap38", observed[:1], [0, 0], [0., 0.], {"budget": 38}),
        ("boolean_cap", observed[:1], [0, 0], [0., 0.], {"budget": True}),
        ("batch_two", observed, [0, 0], [0., 0.], {}),
        ("bucket_boolean", observed[:1], [True, 0], [0., 0.], {}),
        ("bucket_negative", observed[:1], [-1, 0], [0., 0.], {}),
        ("bucket_16", observed[:1], [16, 0], [0., 0.], {}),
        ("bucket_count", observed[:1], [0], [0., 0.], {}),
        ("uniform_nan", observed[:1], [0, 0], [float("nan"), 0.], {}),
        ("uniform_count", observed[:1], [0, 0], [0.], {}),
    ]
    rows = []
    for name, data, buckets, outcomes, extra in tests:
        before, native_before = dict(counts), len(native.calls)
        try:
            execute(data, native, buckets, outcomes, **extra)
        except ValueError as error:
            if delta(counts, before) or len(native.calls) != native_before:
                raise AssertionError("A preflight rejection performed billed model/native work")
            rows.append({"case": name, "reason": str(error), "physical_units": 0, "native_calls": 0})
        else:
            raise AssertionError("A malformed input was accepted: " + name)
    other = policy_module.RuntimeModel(anchor, mean, signal)
    before, native_before = dict(counts), len(native.calls)
    try:
        execute(observed[:1], native, [0, 0], [0., 0.], execution_model=other)
    except ValueError as error:
        if delta(counts, before) or len(native.calls) != native_before:
            raise AssertionError("The cross-model rejection performed billed model/native work")
        rows.append({"case": "cross_model", "reason": str(error), "physical_units": 0, "native_calls": 0})
    else:
        raise AssertionError("A cross-model deployment was accepted")
    changed = observed[:1].copy()
    changed[0, int(np.flatnonzero(upstream.core.VISIBLE)[0])] += 1e-6
    before, native_before = dict(counts), len(native.calls)
    try:
        execute(changed, native, [0, 0], [0., 0.])
    except upstream.runtime.ExecutionFailure as error:
        change = delta(counts, before)
        if (sum(e["units"] for e in error.ledger) != 2 or error.remaining != 38
                or error.ledger[-1]["kind"] != "hia_actor_and_public_admission"
                or error.ledger[-1]["status"] != "failed_attempt"
                or len(native.calls) != native_before
                or change.get("original_prepare.calls") != 1
                or change.get("qvi.initial_state.calls") != 1
                or change.get("qvi.step.calls", 0) != 0):
            raise AssertionError("A paid unknown-state rejection lost physical cost")
        rows.append({"case": "paid_unknown_public_input", "reason": str(error),
                     "physical_units": 2, "native_calls": 0, "ledger": error.ledger,
                     "remaining": error.remaining, "actual_function_calls": change})
    else:
        raise AssertionError("An unknown exact visible state was accepted")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    result = {"schema": "hepta.hia.full400.qualification.v1", "passed": False,
        "execution_identity": "hia_floor_full400_v2_418b8fb2f8fc",
        "scope": {"contexts": "two previously known public synthetic contexts",
            "new_contexts": False, "private_media_read": False, "training": False,
            "native_full400_float": False, "random_generator_certified": False,
            "hardware_acceleration_claim": False, "statistical_confidence": False,
            "old_results_reexecution_claim": False}}
    arrays, counts, started = {}, {}, time.monotonic()
    try:
        # NumPy is imported only after all source/input/environment pins pass.
        qualify(result, arrays, counts, options.source_manifest_sha256)
    except Exception as error:
        result.update(passed=False, exception=type(error).__name__, reason=str(error),
                      traceback=traceback.format_exc())
        if hasattr(error, "ledger"):
            result["failed_runtime_ledger"] = error.ledger
            result["failed_runtime_remaining"] = error.remaining
            result["failed_runtime_visits"] = []
            for number, visit in enumerate(getattr(error, "visits", ())):
                arrays[f"failed_visit_{number}_state"] = visit["state_words"].copy()
                result["failed_runtime_visits"].append({k: v for k, v in visit.items() if k != "state_words"})
    result.update(wall_seconds=time.monotonic()-started, all_runtime_function_counts=counts,
                  retained_array_count=len(arrays))
    if arrays:
        import numpy as np
        np.savez_compressed(options.output / "ACTUAL_ARRAYS.npz", **arrays)
        result["actual_arrays_sha256"] = digest(options.output / "ACTUAL_ARRAYS.npz")
    (options.output / "QUALIFICATION.json").write_text(json.dumps(result, indent=2) + "\n")
    files = {p.name: {"bytes": p.stat().st_size, "sha256": digest(p)}
             for p in sorted(options.output.iterdir()) if p.is_file()}
    (options.output / "RESULT_MANIFEST.json").write_text(json.dumps(files, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k in (
        "passed", "reason", "wall_seconds", "positive_physical_paths", "positive_native_calls",
        "metrics", "all_runtime_function_counts")}, indent=2), flush=True)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
