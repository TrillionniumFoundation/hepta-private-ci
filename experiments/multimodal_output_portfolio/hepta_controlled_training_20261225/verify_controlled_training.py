"""Frozen synthetic gates for fixed-route learning and exact120+120 resume."""
import argparse
import json
from pathlib import Path
import time
import traceback

import numpy as np
from PIL import __version__ as pillow_version

import controlled_qvi as model
from controlled_objective import evaluate, static_bypass_candidates
from controlled_validation import candidate_law, output_laws, visible_path_weights
from evaluate_controlled_study import evaluate_model, selected_index
from qualification_support import fixture, zero_direction, normalize, perturb, contraction
import static_training
import training_checkpoint as checkpoint
from study_data import source_identity
from train_controlled_study import ARMS, ensure_threads, fit_segment


def static_directions(parameters, batch):
    tree = model.forward(parameters, batch["observed"], batch["mean"])
    reference = {r["candidate_id"]: r for r in static_bypass_candidates(evaluate(tree, batch["labels"], batch["targets"]))}
    rng = np.random.default_rng(202612262)
    records, value_errors = [], {}
    args = (batch["observed"], batch["labels"], batch["targets"], batch["mean"])
    for arm, route in static_training.ROUTES.items():
        loss, gradient, _, _ = static_training.loss_and_grad(parameters, *args, route=route)
        value_errors[arm] = abs(loss+reference[arm]["root_ce"])
        if np.any(gradient["actor_w"] != 0) or np.any(gradient["actor_b"] != 0):
            raise AssertionError("static route acquired an actor derivative")
        for family in model.SHAPES:
            direction = zero_direction(parameters)
            direction[family] = rng.normal(size=parameters[family].shape)
            direction = normalize(direction)
            analytic = contraction(gradient, direction)
            for step in (2e-5, 1e-5):
                plus = static_training.loss_and_grad(perturb(parameters, direction, step), *args, route=route)[0]
                minus = static_training.loss_and_grad(perturb(parameters, direction, -step), *args, route=route)[0]
                central = (plus-minus)/(2*step)
                error = abs(analytic-central)/(1+abs(analytic)+abs(central))
                records.append({"arm": arm, "family": family, "difference_step": step,
                                "analytic": analytic, "central": central, "scaled_error": error})
    if max(value_errors.values()) > 2e-13 or max(r["scaled_error"] for r in records) > 2e-6:
        raise AssertionError("fixed-route value or actual QVI gradient qualification failed")
    return {"comparisons": records, "count": len(records), "independent_value_errors": value_errors,
            "maximum_scaled_error": max(r["scaled_error"] for r in records)}


def same_state(first, second):
    if first.step != second.step or first.base_initial.tobytes() != second.base_initial.tobytes():
        return False
    return all(a[name].tobytes() == b[name].tobytes()
               for a, b in ((first.parameters, second.parameters), (first.first, second.first),
                            (first.second, second.second)) for name in model.SHAPES)


def resume_checks(parameters, batch, output):
    results, final_states = [], {}
    for arm in ("joint", "static_AB"):
        initial = checkpoint.initialize(parameters)
        continuous, continuous_history, elapsed_full = fit_segment(initial, batch, arm, 240, [], announce=False)
        segment1, history1, elapsed1 = fit_segment(checkpoint.initialize(parameters), batch, arm, 120, [], announce=False)
        identity = {"profile": "synthetic-resume-qualification", "arm": arm, "source_sha256": source_identity()}
        path = output/(arm+"_step120.npz")
        digest = checkpoint.save(path, segment1, batch["mean"], identity, history1, elapsed1, {"segment": 1})
        restored, mean, _, restored_history, _, _ = checkpoint.load(path, identity, digest)
        if not same_state(segment1, restored) or mean.tobytes() != batch["mean"].tobytes():
            raise AssertionError("checkpoint serialization changed a scientific state word")
        resumed, history2, elapsed2 = fit_segment(restored, batch, arm, 240, restored_history, announce=False)
        history_bytes = lambda rows: json.dumps(rows, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
        if not same_state(continuous, resumed) or history_bytes(continuous_history) != history_bytes(history2):
            raise AssertionError("120+120 Adam continuation differs from continuous240")
        checkpoint.save(output/(arm+"_continuous240.npz"), continuous, batch["mean"], identity,
                        continuous_history, elapsed_full, {"execution": "continuous240"})
        checkpoint.save(output/(arm+"_resumed240.npz"), resumed, batch["mean"], identity,
                        history2, elapsed1+elapsed2, {"execution": "120+120", "previous_checkpoint_sha256": digest})
        final_states[arm] = resumed
        results.append({"arm": arm, "global_step": resumed.step, "bitwise_parameters_and_moments": True,
                        "exact_numerical_history": True, "continuous_seconds": elapsed_full,
                        "segmented_seconds": elapsed1+elapsed2, "checkpoint120_sha256": digest})
        if arm == "joint":
            negative = negative_resume(segment1, batch, history1, identity, path, digest)
    return results, final_states, negative


def negative_resume(boundary, batch, history, identity, path, digest):
    wrong = checkpoint.AdamState({k: v.copy() for k, v in boundary.parameters.items()},
                                  {k: np.zeros_like(v) for k, v in boundary.first.items()},
                                  {k: np.zeros_like(v) for k, v in boundary.second.items()},
                                  boundary.step, boundary.base_initial.copy())
    good3, _, _ = fit_segment(boundary, batch, "joint", 123, history, announce=False)
    wrong3, _, _ = fit_segment(wrong, batch, "joint", 123, history, announce=False)
    difference = max(float(np.max(np.abs(good3.parameters[k]-wrong3.parameters[k]))) for k in model.SHAPES)
    if difference <= 1e-10:
        raise AssertionError("moment-reset negative control did not expose a state difference")
    rejected = []
    for name, other_identity, other_digest in (
            ("wrong_source_identity", {**identity, "source_sha256": {}}, digest),
            ("wrong_checkpoint_bytes", identity, "0"*64)):
        try:
            checkpoint.load(path, other_identity, other_digest)
        except ValueError as error:
            rejected.append({"case": name, "message": str(error)})
        else:
            raise AssertionError("an incorrect resume identity was accepted")
    return {"moment_reset_detected": True, "maximum_parameter_difference_after3": difference,
            "rejections": rejected}


def candidate_checks(parameters, batch, output, final_states):
    all_candidates, costs = [], {}
    for arm in ARMS:
        state = final_states.get(arm, checkpoint.initialize(parameters))
        current, diagnostics = evaluate_model(arm, state, batch["mean"], batch,
                                               output/arm, 17, len(all_candidates))
        all_candidates.extend(current)
        costs[arm] = {"fixture_optimizer_step": state.step, **diagnostics}
    if len(all_candidates) != 58 or sum(c["kind"] == "static" for c in all_candidates) != 56:
        raise AssertionError("candidate pipeline omitted a registered policy")
    selected, baseline = selected_index(all_candidates), selected_index(all_candidates, static_only=True)
    gain = all_candidates[selected]["validation"]["root_ce_eta4"]-all_candidates[baseline]["validation"]["root_ce_eta4"]
    if gain < 0:
        raise AssertionError("baseline inclusion was lost")
    artificial = [
        {"kind": "static", "validation": {"root_ce_eta4": .4, "mean_conditional_ce_eta4": .8, "mean_work": 3}},
        {"kind": "sampled", "validation": {"root_ce_eta4": .5, "mean_conditional_ce_eta4": .6, "mean_work": 21}},
        {"kind": "static", "validation": {"root_ce_eta4": .5, "mean_conditional_ce_eta4": .55, "mean_work": 19}},
        {"kind": "greedy", "validation": {"root_ce_eta4": .5, "mean_conditional_ce_eta4": .9, "mean_work": 19}}]
    if selected_index(artificial) != 2:
        raise AssertionError("selector did not apply root CE, work, then frozen index")
    tree = model.forward(parameters, batch["observed"], batch["mean"])
    physical = output_laws(tree, batch["labels"], batch["targets"], batch["indices"], output/"fee_shift.png.zip")
    errors = {}
    for name, route in static_training.ROUTES.items():
        weights = visible_path_weights(tree, "static", route)
        static, _ = candidate_law(physical, weights, dynamic=False)
        dynamic, _ = candidate_law(physical, weights, dynamic=True)
        errors[name] = abs(static["root_ce_eta4"]-dynamic["root_ce_eta4"]-model.PRICE*(len(route)+1))
    if max(errors.values()) > 2e-13:
        raise AssertionError("constant controller fee shift changed the same terminal law")
    result = {"candidate_count": 58, "static_count": 56, "candidates": all_candidates,
              "fixture_costs": costs, "selected_candidate_id": all_candidates[selected]["candidate_id"],
              "baseline_candidate_id": all_candidates[baseline]["candidate_id"],
              "empirical_inclusion_gain": gain, "fee_shift_errors": errors,
              "not_a_fair_training_comparison": True, "selector_root_work_index_check": True}
    (output/"synthetic_candidate_pipeline.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return {k: v for k, v in result.items() if k != "candidates"}


def main():
    ensure_threads()
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {"schema": "hepta.controlled-qvi.training-qualification.v1",
              "source_sha256": source_identity(), "teacher_sha256": checkpoint.sha(args.teacher),
              "benchmark_rows_read": 0, "numpy_version": np.__version__, "pillow_version": pillow_version}
    failure = None
    try:
        parameters, observed, labels, targets, mean = fixture(args.teacher)
        batch = {"observed": observed, "labels": labels, "targets": targets,
                 "mean": mean, "indices": np.arange(len(labels))}
        result["static_gradients"] = static_directions(parameters, batch)
        print(json.dumps({"stage": "static_gradient_qualification", "status": "passed"}), flush=True)
        checks, final_states, negative = resume_checks(parameters, batch, args.output)
        result.update(resume_checks=checks, resume_negative=negative)
        print(json.dumps({"stage": "exact_120_plus_120_resume", "status": "passed"}), flush=True)
        result["candidate_pipeline"] = candidate_checks(parameters, batch, args.output/"candidate_pipeline", final_states)
        result["status"] = "passed"
    except Exception as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        failure = error
    result["wall_seconds"] = time.perf_counter()-started
    result["artifacts"] = {str(path.relative_to(args.output)): checkpoint.sha(path)
                           for path in sorted(args.output.rglob("*")) if path.is_file()}
    receipt = args.output/"qualification.json"
    receipt.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": result["status"], "wall_seconds": result["wall_seconds"], "receipt": str(receipt)}), flush=True)
    if failure is not None:
        raise failure


if __name__ == "__main__":
    main()
