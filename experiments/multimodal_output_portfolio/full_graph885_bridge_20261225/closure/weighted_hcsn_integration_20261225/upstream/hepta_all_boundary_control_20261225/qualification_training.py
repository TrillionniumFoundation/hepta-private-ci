"""Synthetic cold/warm map, complete Adam resume and candidate-union checks."""
import json
import numpy as np

import all_boundary_core as core
import all_boundary_study as study
import all_boundary_validation as validation
from base_dependencies import adam, model
from train_all_boundary_study import fit_segment


def map_qualification(parameters, observed, mean):
    rng = np.random.default_rng(202612277)
    hidden_w, hidden_b = rng.normal(0, .35, (5, 8)), rng.normal(0, .1, 8)
    mapped = {k: parameters[k].copy() for k in study.MAPPED_KEYS}
    mapped["adapter"][:, :5] = 2*hidden_w.T
    mapped["adapter"][:, 5] = 2*hidden_b-parameters["body"][68:76]
    initialized = study.inject_mapping(model.initialize(17, parameters["body"]), mapped, parameters["body"])
    tree = core.forward(initialized, observed, mean)
    encoded = np.tanh((observed-mean) @ mapped["encoder_w"]+mapped["encoder_b"])
    hidden = np.tanh(encoded @ hidden_w+hidden_b)
    direct = hidden @ mapped["head_w"]+mapped["head_b"]
    error = float(np.max(np.abs(tree.nodes[()].outputs-direct)))
    feature_error = float(np.max(np.abs(tree.nodes[()].readout-hidden)))
    if error > 2e-13 or feature_error > 2e-13:
        raise AssertionError("synthetic parameter-only direct-to-HCSN mapping differs")
    baseline = model.initialize(17, parameters["body"])
    if (not np.array_equal(initialized["actor_w"], baseline["actor_w"])
            or not np.array_equal(initialized["driver_raw"], baseline["driver_raw"])):
        raise AssertionError("warm mapping changed prespecified actor/driver initialization")
    for row in hidden:
        jacobian = np.diag(1-row**2) @ hidden_w.T
        old = np.vstack((jacobian[4:], jacobian[4:]))
        if np.linalg.matrix_rank(jacobian) != 5 or np.linalg.matrix_rank(old) > 4:
            raise AssertionError("synthetic rank comparison is not 5 versus at most 4")
    return initialized, {"output_max_abs": error, "feature_max_abs": feature_error,
                         "reads_targets": False, "all8_rank": 5, "legacy_d0_rank_upper_bound": 4,
                         "mass_error": tree.nodes[()].state.validate(),
                         "maximum_absolute_parameter": max(float(np.max(np.abs(v))) for v in initialized.values()),
                         "trained_benchmark_checkpoint_opened": False}


def equal_states(left, right):
    for name in ("parameters", "first", "second"):
        for key, a in getattr(left, name).items():
            b = getattr(right, name)[key]
            if a.dtype != b.dtype or a.shape != b.shape or a.tobytes() != b.tobytes():
                return False
    return left.step == right.step and left.base_initial.tobytes() == right.base_initial.tobytes()


def resume_qualification(parameters, observed, labels, targets, mean, output):
    batch = {"observed": observed[:1].copy(), "labels": labels[:1].copy(),
             "targets": targets[:1].copy(), "mean": mean.copy()}
    records, final_states = [], {}
    for arm in ("joint", "static_AB"):
        initial = adam.initialize(parameters)
        continuous, complete_history, full_seconds = fit_segment(initial, batch, arm, 240, [], announce=False)
        first, first_history, first_seconds = fit_segment(adam.initialize(parameters), batch, arm, 120, [], announce=False)
        identity = {"profile": "hepta.all-boundary.synthetic-resume.v1", "readout_profile": core.PROFILE,
                    "arm": arm, "benchmark_rows": 0, "source_sha256": study.source_identity()}
        path = output/(arm+"_step120.npz")
        digest = adam.save(path, first, mean, identity, first_history, first_seconds, {"qualification_only": True})
        resumed, restored_mean, _, restored_history, restored_seconds, _ = adam.load(path, identity, digest)
        if restored_mean.tobytes() != mean.tobytes() or restored_seconds != first_seconds:
            raise AssertionError("resume altered the normalizer or retained duration")
        final, history, second_seconds = fit_segment(resumed, batch, arm, 240, restored_history, announce=False)
        if (not equal_states(continuous, final)
                or json.dumps(complete_history, sort_keys=True) != json.dumps(history, sort_keys=True)):
            raise AssertionError("all8 actual 240 differs from 120+restore+120")
        final_path = output/(arm+"_step240.npz")
        adam.save(final_path, final, mean, identity, history, first_seconds+second_seconds,
                  {"qualification_only": True, "previous_checkpoint_sha256": digest})
        reset = adam.AdamState({k: v.copy() for k, v in first.parameters.items()},
                              {k: np.zeros_like(v) for k, v in first.first.items()},
                              {k: np.zeros_like(v) for k, v in first.second.items()}, first.step, first.base_initial.copy())
        correct, _, _ = fit_segment(first, batch, arm, 123, first_history, announce=False)
        wrong, _, _ = fit_segment(reset, batch, arm, 123, first_history, announce=False)
        difference = max(float(np.max(np.abs(correct.parameters[k]-wrong.parameters[k]))) for k in correct.parameters)
        if difference <= 1e-9:
            raise AssertionError("resetting Adam moments was not exposed")
        records.append({"arm": arm, "continuous_updates": 240, "segmented_updates": [120, 120],
                        "parameter_moment_and_history_bitwise_equal": True,
                        "continuous_seconds": full_seconds, "segmented_seconds": first_seconds+second_seconds,
                        "reset_adam_negative_parameter_error": difference,
                        "step120_sha256": digest, "step240_sha256": adam.sha(final_path)})
        final_states[arm] = final
    identity = study.run_identity("cold", "joint", 17)
    study.validate_identity(identity)
    rejected = []
    for name, wrong in (("legacy_profile", {**identity, "profile": "hepta.controlled-qvi.root-training.v1"}),
                        ("legacy_readout", {**identity, "readout_profile": "upper_mean_last8"}),
                        ("source_identity", {**identity, "source_sha256": {}})):
        try:
            study.validate_identity(wrong)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError("new profile accepted a stale or legacy identity")
    try:
        adam.load(output/"joint_step120.npz", expected_sha256="0"*64)
    except ValueError:
        rejected.append("checkpoint_sha256")
    else:
        raise AssertionError("wrong checkpoint bytes accepted")
    return final_states, {"cases": records, "identity_rejections": rejected, "benchmark_rows_read": 0}


def candidate_union(parameters, mapped, batch, output):
    candidates = []
    for panel in study.PANELS:
        state = adam.initialize(parameters if panel == "cold" else mapped)
        for arm in study.ARMS:
            current, _ = validation.evaluate_model(panel, arm, state, batch["mean"], batch,
                                                   output/(panel+"__"+arm), 17, len(candidates))
            candidates += current
    current, _ = validation.evaluate_model("warm", "no_update", adam.initialize(mapped), batch["mean"],
                                           batch, output/"warm__no_update", 17, len(candidates), baseline_only=True)
    candidates += current
    counts = {p: sum(c["panel"] == p for c in candidates) for p in study.PANELS}
    if counts != {"cold": 58, "warm": 59} or len(candidates) != 117 or sum(c["kind"] == "static" for c in candidates) != 113:
        raise AssertionError("registered all8 cold/warm candidate union differs")
    for panels in (("cold",), ("warm",), study.PANELS):
        chosen = validation.selected_index(candidates, panels=panels)
        baseline = validation.selected_index(candidates, panels=panels, static_only=True)
        if candidates[chosen]["validation"]["root_ce_eta4"] < candidates[baseline]["validation"]["root_ce_eta4"]:
            raise AssertionError("declared baseline inclusion failed")
    work = np.array([3, 38])
    probability = np.full((1, 2, 1), .5)
    reward = .6-core.PRICE*work[None, :, None]
    net = float(-np.log(np.sum(probability*np.exp(-core.ETA*reward)))/core.ETA)
    quality = validation.quality_metrics({"root_ce_eta4": net}, {
        "atom_probability": probability, "atom_reward": reward, "work_per_path": work})
    wrong = net+core.PRICE*work.mean()
    if abs(quality["root_quality_ce_eta4"]-.6) > 2e-15 or abs(wrong-.6) < 1e-8:
        raise AssertionError("random controller fee must be removed atomwise before CE")
    (output/"candidate_union.json").write_text(json.dumps(candidates, indent=2, allow_nan=False)+"\n")
    return {"candidate_counts": counts, "total_candidates": 117, "static_candidates": 113,
            "all_training_initializers_are_synthetic": True, "predictive_comparison_claim": False,
            "random_fee_naive_add_mean_error": abs(wrong-.6),
            "atomwise_gross_quality_ce": quality["root_quality_ce_eta4"]}
