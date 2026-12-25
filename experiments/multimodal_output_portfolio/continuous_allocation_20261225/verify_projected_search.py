"""Synthetic qualification of fixed physical schedules and projected updates."""
import argparse
import json
from pathlib import Path
import time
import traceback
import zipfile

import numpy as np

import allocation_study as study
import evaluate_allocation as evaluation
import train_allocation as trainer
from projected_search import SearchConfig, parameter_digest, projected_step


FIXTURE = {"parameters.npz": "3a0cc6e3d1760a4780f1b6984f21c41aa97722b792267e6a9f6c1c350f558e6d",
           "synthetic_inputs.npz": "0ea3904ea695817e20486d360378a9bef31199714ef431f74cfd48254c908e63",
           "qualification.json": "c96d8db6251fd311f171f78351a425204b4ff78e85225fe1102f7b8c9b256fb4"}


def optimizer_cases():
    parameters, gradients = {"x": np.array([1.])}, {"x": np.array([100.])}
    before = parameter_digest(parameters)
    candidate, decision = projected_step(parameters, gradients, 50., lambda p: 50*p["x"][0]**2)
    assert decision["accepted"] and len(decision["proposals"]) > 1
    assert decision["after_loss"] < 50 and parameter_digest(parameters) == before
    boundary, boundary_receipt = projected_step({"x": np.array([16.])}, {"x": np.array([-1.])},
                                                -16., lambda p: -p["x"][0])
    assert boundary_receipt["status"] == "zero_projected_step" and not boundary_receipt["proposals"]
    bad, nonfinite = projected_step(parameters, gradients, 50., lambda p: np.nan,
                                    config=SearchConfig(maximum_proposals=3))
    assert nonfinite["status"] == "search_exhausted" and len(nonfinite["proposals"]) == 3
    assert all(not row["finite"] for row in nonfinite["proposals"]) and np.array_equal(bad["x"], parameters["x"])
    exhausted, receipt = projected_step(parameters, gradients, 50., lambda p: 50.,
                                        config=SearchConfig(maximum_proposals=2))
    assert receipt["status"] == "search_exhausted" and np.array_equal(exhausted["x"], parameters["x"])
    try:
        projected_step({"x": np.array([0.])}, {"x": np.array([1e-200])}, 0., lambda p: 0.)
    except FloatingPointError as error:
        assert "underflowed squared norm" in str(error)
    else:
        raise AssertionError("a nonzero representable step was mislabeled as zero")
    invalid = []
    for name, gradient, masks in (("nonfinite_gradient", {"x": np.array([np.nan])}, None),
                                  ("wrong_mask_type", gradients, {"x": np.array([1.])}),
                                  ("wrong_mask_keys", gradients, {"y": np.array([True])})):
        try:
            projected_step(parameters, gradient, 50., lambda p: 0., masks=masks)
        except ValueError:
            invalid.append(name)
        else:
            raise AssertionError("accepted invalid optimizer input "+name)
    return {"quadratic_backtracking": decision, "constrained_boundary": boundary_receipt,
            "nonfinite_proposals": nonfinite, "unchanged_on_exhaustion": receipt,
            "invalid_rejections": invalid, "nonzero_underflowed_norm_rejected": True,
            "caller_parameters_unchanged": parameter_digest(parameters) == before}


def qualify(fixture, output):
    for name, expected in FIXTURE.items():
        if study.sha(fixture/name) != expected:
            raise ValueError("wrong frozen synthetic fixture "+name)
    with np.load(fixture/"parameters.npz", allow_pickle=False) as archive:
        parameters = {k: archive[k].copy() for k in study.a.SHAPES}
    with np.load(fixture/"synthetic_inputs.npz", allow_pickle=False) as archive:
        batch = {k: archive[k].copy() for k in ("centered", "labels", "targets")}
    optimizer = optimizer_cases()
    rng = np.random.default_rng(202612281)
    checks, forward_checks = [], []
    for arm in study.SHARES:
        loss, gradient, _, cache, _ = study.evaluate(parameters, **batch, arm=arm, derivatives=True)
        forced = np.broadcast_to(np.array(study.SHARES[arm])[:, None], (2, 3))
        reference = study.a.forward(parameters, batch["centered"], forced_shares=forced)
        error = float(np.max(np.abs(reference["outputs"]-cache["outputs"])))
        assert error < 2e-13 and cache["allocation_calls"] == 0 and cache["charged_work"] == 35
        assert np.all(gradient["allocation_w"] == 0) and np.all(gradient["allocation_b"] == 0)
        forward_checks.append({"arm": arm, "output_maximum_difference": error,
                               "allocator_calls": 0, "work": 35})
        for name, value in parameters.items():
            direction = rng.normal(size=value.shape)
            direction /= np.linalg.norm(direction)
            analytic = float(np.sum(direction*gradient[name]))
            for h in (2e-5, 1e-5):
                values = []
                for sign in (-1, 1):
                    p = {k: v.copy() for k, v in parameters.items()}
                    p[name] += sign*h*direction
                    values.append(study.evaluate(p, **batch, arm=arm)[0])
                numerical = (values[1]-values[0])/(2*h)
                checks.append({"arm": arm, "parameter": name, "h": h, "analytic": analytic,
                               "numeric": numerical, "scaled_error": abs(analytic-numerical)/max(1., abs(analytic), abs(numerical))})
        np.savez(output/("fixed_gradient_"+arm+".npz"), **gradient)
    (output/"directions.json").write_text(json.dumps(checks, indent=2)+"\n")
    assert len(checks) == 100 and max(row["scaled_error"] for row in checks) < 2e-8
    full, history = trainer.optimize(parameters, batch, "feedback", 4)
    partial, first = trainer.optimize(parameters, batch, "feedback", 2)
    assert len(history) == 4 and len(first) == 2 and all(row["accepted"] for row in history)
    identity = {"synthetic_only": True, "source": study.source_identity()}
    mean = np.zeros(64)
    metadata = {"identity": identity, "history": first, "accepted_updates": 2,
                "attempted_updates": 2, "parameter_sha256": parameter_digest(partial),
                "cumulative_optimizer_seconds": 0., "previous_checkpoint_sha256": None}
    checkpoint_sha = trainer.save_checkpoint(output/"synthetic_resume.npz", partial, mean, metadata)
    restored, restored_mean, restored_metadata = trainer.load_checkpoint(output/"synthetic_resume.npz", checkpoint_sha, identity)
    split, split_history = trainer.optimize(restored, batch, "feedback", 4, restored_metadata["history"])
    def identical(left, right):
        return left.shape == right.shape and left.dtype == right.dtype and left.tobytes() == right.tobytes()
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    assert identical(restored_mean, mean) and canonical(history) == canonical(split_history)
    assert all(identical(full[k], split[k]) for k in full)
    broken = json.loads(canonical(metadata))
    broken["history"][-1]["after_sha256"] = "0"*64
    broken_sha = trainer.save_checkpoint(output/"broken_history.npz", partial, mean, broken)
    try:
        trainer.load_checkpoint(output/"broken_history.npz", broken_sha, identity)
    except ValueError:
        pass
    else:
        raise AssertionError("a mismatched final history was accepted")
    assert np.array_equal(full["body"][68:76], parameters["body"][68:76])
    assert all(row["after_loss"] < row["before_loss"] for row in history)
    np.savez(output/"synthetic_final.npz", **full)
    (output/"optimization_history.json").write_text(json.dumps(history, indent=2)+"\n")
    observed = np.where(study.a.model.legacy.VISIBLE, study.a.q.sigmoid(batch["centered"]), 0.)
    full_targets = observed.copy()
    full_targets[:, study.a.model.legacy.MISSING] = batch["targets"]
    physical_batch = {**batch, "observed": observed, "full_targets": full_targets}
    candidates = []
    with zipfile.ZipFile(output/"synthetic_physical_outputs.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for trained_arm in study.ARMS:
            for arm in study.ARMS:
                cache = study.forward(parameters, batch["centered"], arm)
                law, metrics = evaluation.physical_law(cache["outputs"], physical_batch, cache["charged_work"],
                                                       archive, trained_arm+"__"+arm)
                candidates.append({"candidate_id": trained_arm+"__"+arm, "execution_arm": arm,
                                   "validation": metrics})
        base = {k: parameters[k] for k in study.a.BASE_KEYS}
        cache = study.a.model.forward(base, batch["centered"], depths=(0,))
        law, metrics = evaluation.physical_law(cache["outputs"][:, 0], physical_batch, 4, archive, "depth0")
        candidates.append({"candidate_id": "depth0", "execution_arm": "depth0", "validation": metrics})
    selected, baseline = evaluation.select(candidates), evaluation.select(candidates, fixed_only=True)
    assert len(candidates) == 37 and candidates[selected]["validation"]["root_ce_eta4"] >= candidates[baseline]["validation"]["root_ce_eta4"]
    ties = [{"execution_arm": "AA", "validation": {"root_ce_eta4": .7, "work": 35}},
            {"execution_arm": "depth0", "validation": {"root_ce_eta4": .7, "work": 4}},
            {"execution_arm": "depth0", "validation": {"root_ce_eta4": .7, "work": 4}}]
    assert evaluation.select(ties) == 1
    (output/"synthetic_candidate_pipeline.json").write_text(json.dumps(candidates, indent=2)+"\n")
    return {"schema": "hepta.continuous-allocation.projected-qualification.v1", "status": "passed",
            "benchmark_rows_read": 0, "synthetic_rows": 3, "optimizer_cases": optimizer,
            "fixed_schedule_forward": forward_checks, "fixed_gradient_comparisons": len(checks),
            "maximum_scaled_error": max(row["scaled_error"] for row in checks),
            "synthetic_accepted_updates": 4, "resume_parameter_and_history_bitwise_equal": True,
            "last_history_checkpoint_mismatch_rejected": True,
            "synthetic_before_loss": history[0]["before_loss"], "synthetic_after_loss": history[-1]["after_loss"],
            "synthetic_candidates": 37, "physical_png_roundtrips": 111,
            "fixed_coordinate_scope": "box intersected with the frozen base bias and fixed-arm allocator coordinates",
            "qualification_does_not_claim_benchmark_performance": True,
            "global_optimality_claim": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        result = qualify(args.fixture, args.output)
    except Exception as error:
        (args.output/"qualification.json").write_text(json.dumps({"status": "failed", "error": repr(error),
            "traceback": traceback.format_exc(), "source_sha256": study.source_identity(),
            "wall_seconds": time.perf_counter()-started}, indent=2)+"\n")
        raise
    result.update(source_sha256=study.source_identity(), fixture_sha256=FIXTURE,
                  wall_seconds=time.perf_counter()-started)
    (args.output/"qualification.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("source_sha256", "optimizer_cases")}, indent=2))


if __name__ == "__main__":
    main()
