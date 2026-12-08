"""Read-only replay of 60 serialized heads and all 15 post-fit test scores.

No candidate is fitted, modified or selected on test data. The already audited
NumPy body implementation is reused; this is not a third body implementation.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np

from replay_phase_numpy import features


ARMS = ("phase", "leaky", "surrogate_lif", "transformer", "mlp")
SEEDS = (812081, 812083, 812089)
PENALTIES = (1e-6, 1e-4, 1e-2, 1.)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def same(actual, expected, name, atol=3e-10, rtol=3e-10):
    require(np.isfinite(actual).all() and np.isfinite(expected).all(), name+": nonfinite")
    require(np.allclose(actual, expected, atol=atol, rtol=rtol), name)


def independent_splits(path, metadata):
    """Reconstruct declared membership and fit-only FP32 input normalization."""
    require(sha(path) == metadata["dataset_sha256"], "original data identity")
    with zipfile.ZipFile(path) as archive:
        arrays = []
        for filename in ("pendigits.tra", "pendigits.tes"):
            matched = [key for key in archive.namelist() if key.endswith(filename)]
            require(len(matched) == 1, "unique UCI member")
            arrays.append(np.loadtxt(io.BytesIO(archive.read(matched[0])), delimiter=",", dtype=np.float32))
    original, official_test = arrays
    require(original.shape == (7494, 17) and official_test.shape == (3498, 17), "official data shapes")
    rng = np.random.Generator(np.random.PCG64(812080))
    validation_mask = np.zeros(len(original), dtype=bool)
    for label in range(10):
        indices = np.flatnonzero(original[:, -1] == label)
        rng.shuffle(indices)
        validation_mask[indices[:int(.2*len(indices))]] = True
    fit, valid = np.flatnonzero(~validation_mask), np.flatnonzero(validation_mask)
    require(len(fit) == 5999 and len(valid) == 1495, "declared split sizes")
    for rows, key in ((fit, "train"), (valid, "validation")):
        require(hashlib.sha256(rows.tobytes()).hexdigest() == metadata[key+"_split_sha256"],
                "declared split identity: "+key)
    # Preserve the upstream normalization arithmetic, which ran on FP32 data.
    points = original[fit, :16].reshape(-1, 2)
    mean, scale = points.mean(axis=0), points.std(axis=0)
    require(np.isfinite(mean).all() and np.all(scale > 0), "input normalization")
    result = []
    for rows in (original[fit], original[valid], official_test):
        value = ((rows[:, :16].reshape(-1, 8, 2)-mean)/scale).astype(np.float64)
        label = rows[:, -1].astype(np.int64)
        require(np.all((label >= 0) & (label < 10)), "class domain")
        result.append((value, label))
    return result


def rounding_radius(value):
    """Conservative radius of an FP32 round-to-nearest coefficient cell."""
    require(value.dtype == np.float32 and np.isfinite(value).all(), "stored finite FP32 coefficient")
    center = value.astype(np.float64)
    below = np.nextafter(value, np.float32(-np.inf)).astype(np.float64)
    above = np.nextafter(value, np.float32(np.inf)).astype(np.float64)
    radius = .5*np.maximum(center-below, above-center)
    require(np.isfinite(radius).all(), "finite FP32 rounding interval")
    return radius


def record_map(rows, name):
    expected = {(seed, arm) for seed in SEEDS for arm in ARMS}
    require(len(rows) == 15 and {(r["seed"], r["arm"]) for r in rows} == expected, name+" matrix")
    return {(r["seed"], r["arm"]): r for r in rows}


def verify(source, data, output):
    began = time.perf_counter()
    here = Path(__file__).resolve().parent
    seal, candidate_seal, result = (read(output/name) for name in
                                  ("SOURCE_SEAL.json", "CANDIDATES_SEAL.json", "RESULT.json"))
    metadata = read(source/"RESULT.json")
    identities = {
        "protocol_sha256": here/"POSTFIT_PROTOCOL.md", "script_sha256": here/"postfit_heads.py",
        "forward_sha256": here/"replay_phase_numpy.py", "models_sha256": source/"selected_models.npz",
        "dataset_sha256": data,
    }
    require(set(seal) == set(identities), "source-seal fields")
    for key, path in identities.items():
        require(sha(path) == seal[key], "source seal: "+key)
    require(metadata["selected_models_sha256"] == seal["models_sha256"], "upstream model identity")
    require(candidate_seal["source_seal_sha256"] == sha(output/"SOURCE_SEAL.json"), "source/candidate seal link")
    require(candidate_seal["candidates_sha256"] == sha(output/"candidates.npz"), "candidate archive identity")
    require(candidate_seal["all_candidates_saved_before_new_test_scores"] is True
            and candidate_seal["benchmark_test_was_seen_in_prior_experiment"] is True, "declared post-fit chronology/scope")
    require(result["candidate_seal_sha256"] == sha(output/"CANDIDATES_SEAL.json"), "result/candidate seal link")
    require(result["predictions_sha256"] == sha(output/"predictions.npz"), "test predictions identity")
    original_rows = record_map(metadata["architecture_results"], "upstream encoders")
    sealed_rows = record_map(candidate_seal["records"], "sealed heads")
    result_rows = record_map(result["records"], "post-fit results")
    train, valid, test = independent_splits(data, metadata)
    onehot_train, onehot_valid, onehot_test = (np.eye(10)[rows[1]] for rows in (train, valid, test))
    prefixes = {f"s{seed}_{arm}" for seed in SEEDS for arm in ARMS}
    expected_candidates = {f"{prefix}_candidate{i}_{kind}" for prefix in prefixes for i in range(4)
                           for kind in ("weight", "bias", "validation_logits")}
    before = {name: sha(output/name) for name in ("SOURCE_SEAL.json", "CANDIDATES_SEAL.json", "candidates.npz",
                                                "RESULT.json", "predictions.npz")}
    model_before = sha(source/"selected_models.npz")
    rows, total_accounted = [], 0.
    maxima = dict(validation_logit_error=0., test_logit_error=0., original_cuda_logit_error=0.,
                  stored_kkt_max_abs=0., original_fp64_objective_rounding_bound=0.)
    with np.load(source/"selected_models.npz", allow_pickle=False) as states, \
            np.load(source/"test_predictions.npz", allow_pickle=False) as old_predictions, \
            np.load(output/"candidates.npz", allow_pickle=False) as candidates, \
            np.load(output/"predictions.npz", allow_pickle=False) as predictions:
        require(set(candidates.files) == expected_candidates, "complete 60-head artifact matrix")
        require(set(predictions.files) == prefixes|{"target"}, "complete 15-test artifact matrix")
        require(np.array_equal(predictions["target"], test[1]) and np.array_equal(old_predictions["target"], test[1]),
                "official test labels")
        for seed in SEEDS:
            for arm in ARMS:
                key, prefix = (seed, arm), f"s{seed}_{arm}"
                sealed, reported, prior = sealed_rows[key], result_rows[key], original_rows[key]
                for field, value in sealed.items():
                    require(reported[field] == value, "post-test alteration of sealed field: "+field)
                require(set(reported)-set(sealed) == {"test_feature_seconds", "test_head_seconds", "test_accuracy",
                                                     "test_ce", "test_mse", "changed_decisions"}, "post-test record schema")
                require(len(sealed["candidates"]) == 4, "candidate count per encoder")
                same(sealed["prior_body_and_head_training_seconds"], prior["fit_and_selection_seconds"], "retained BP cost", 0, 0)
                same(sealed["prior_cuda_test_accuracy"], prior["test_accuracy"], "original accuracy provenance", 0, 0)
                state = {k[len(prefix)+1:]: states[k].astype(np.float64) for k in states.files if k.startswith(prefix+"_")}
                require(bool(state), "source state present")
                ftrain, fvalid, ftest = (features(split[0], state, arm) for split in (train, valid, test))
                require(np.isfinite(ftrain).all() and np.isfinite(fvalid).all() and np.isfinite(ftest).all(), "finite body features")
                mean, scale = ftrain.mean(0), np.maximum(ftrain.std(0), 1e-7)
                design = np.column_stack(((ftrain-mean)/scale, np.ones(len(ftrain))))
                gram = design.T@design/len(design)
                mse_values, diagnostics = [], []
                for index, penalty in enumerate(PENALTIES):
                    candidate = sealed["candidates"][index]
                    require(candidate["lambda"] == penalty, "unchanged four-penalty menu")
                    label = f"{prefix}_candidate{index}_"
                    weight32, bias32 = candidates[label+"weight"], candidates[label+"bias"]
                    require(weight32.shape == (10, ftrain.shape[1]) and bias32.shape == (10,), "raw head dimensions")
                    radius_w, radius_b = rounding_radius(weight32), rounding_radius(bias32)
                    weight, bias = weight32.astype(np.float64), bias32.astype(np.float64)
                    logits = fvalid@weight.T+bias
                    saved = candidates[label+"validation_logits"]
                    require(saved.shape == (1495, 10) and saved.dtype == np.float64, "validation prediction representation")
                    same(logits, saved, "serialized validation replay")
                    maxima["validation_logit_error"] = max(maxima["validation_logit_error"], float(np.max(abs(logits-saved))))
                    mse = float(np.mean(np.sum((logits-onehot_valid)**2, axis=1)))
                    same(mse, candidate["validation_mse"], "validation MSE")
                    same(np.sqrt(np.sum(weight*weight)), candidate["raw_head_l2"], "stored raw head norm")
                    mse_values.append(mse)
                    # Original FP64 solver coefficients were not archived. Check
                    # their diagnostics against rounding intervals, without refit.
                    radius_valid = np.abs(fvalid)@radius_w.T+radius_b
                    allowed_logit = float(np.max(radius_valid))
                    require(0 <= candidate["serialized_logit_max_error"] <= allowed_logit+3e-10,
                            "reported serialization gap exceeds the FP32 rounding envelope")
                    standard_weight = scale[:, None]*weight.T
                    standard_bias = bias+mean@weight.T
                    radius_standard = scale[:, None]*radius_w.T
                    radius_bias_standard = radius_b+np.abs(mean)@radius_w.T
                    radius_fitted = np.vstack((radius_standard, radius_bias_standard))
                    residual = ftrain@weight.T+bias-onehot_train
                    radius_train = np.abs(ftrain)@radius_w.T+radius_b
                    objective = float(np.mean(np.sum(residual**2, axis=1))+penalty*np.sum(standard_weight**2))
                    error_bound = float(np.mean(np.sum(2*np.abs(residual)*radius_train+radius_train**2, axis=1))
                                        +penalty*np.sum(2*np.abs(standard_weight)*radius_standard+radius_standard**2))
                    require(abs(objective-candidate["training_objective_fp64"]) <= error_bound+3e-10,
                            "original FP64 objective incompatible with its rounded coefficients")
                    hessian = gram+penalty*np.diag(np.r_[np.ones(len(scale)), 0.])
                    stationarity = design.T@residual/len(design)+penalty*np.vstack((standard_weight, np.zeros(10)))
                    stationarity_bound = np.abs(hessian)@radius_fitted
                    require(np.all(np.abs(stationarity) <= stationarity_bound+3e-10), "stored head exceeds rounded optimum KKT envelope")
                    maxima["stored_kkt_max_abs"] = max(maxima["stored_kkt_max_abs"], float(np.max(abs(stationarity))))
                    maxima["original_fp64_objective_rounding_bound"] = max(maxima["original_fp64_objective_rounding_bound"], error_bound)
                    diagnostics.append(dict(index=index, penalty=penalty, validation_mse=mse,
                        stored_training_objective=objective, original_objective_rounding_bound=error_bound,
                        serialization_logit_bound=allowed_logit, stored_kkt_max_abs=float(np.max(abs(stationarity)))))
                selected = int(np.argmin(mse_values))
                require(sealed["candidate_index"] == selected and sealed["selected_lambda"] == PENALTIES[selected],
                        "earliest serialized validation minimum")
                # Selection uses all four independently replayed serialized
                # validation losses; np.argmin implements the earliest tie.
                label = f"{prefix}_candidate{selected}_"
                logits = ftest@candidates[label+"weight"].astype(np.float64).T+candidates[label+"bias"].astype(np.float64)
                saved = predictions[prefix]
                require(saved.shape == (3498, 10) and saved.dtype == np.float64, "test prediction representation")
                same(logits, saved, "selected serialized test replay")
                maxima["test_logit_error"] = max(maxima["test_logit_error"], float(np.max(abs(logits-saved))))
                decision = np.argmax(logits, axis=1)
                accuracy = float(np.mean(decision == test[1]))
                maximum = np.max(logits, axis=1)
                lse = maximum+np.log(np.sum(np.exp(logits-maximum[:, None]), axis=1))
                ce = float(np.mean(lse-logits[np.arange(len(test[1])), test[1]]))
                mse = float(np.mean(np.sum((logits-onehot_test)**2, axis=1)))
                changed = int(np.sum(decision != np.argmax(old_predictions[prefix], axis=1)))
                same(accuracy, reported["test_accuracy"], "test accuracy", 1e-15, 0)
                same(ce, reported["test_ce"], "test cross entropy")
                same(mse, reported["test_mse"], "test one-hot MSE")
                require(changed == reported["changed_decisions"], "changed decisions")
                original_head = "3" if arm == "mlp" else "head"
                old_logits = ftest@state[original_head+".weight"].T+state[original_head+".bias"]
                same(old_logits, old_predictions[prefix], "existing independent body/CUDA envelope", 5e-5, 3e-5)
                old_changed = int(np.sum(old_logits.argmax(1) != old_predictions[prefix].argmax(1)))
                require(old_changed == 0, "old body replay decisions changed")
                maxima["original_cuda_logit_error"] = max(maxima["original_cuda_logit_error"],
                                                          float(np.max(abs(old_logits-old_predictions[prefix]))))
                old_accuracy = float(np.mean(old_predictions[prefix].argmax(1) == test[1]))
                correct_count = np.count_nonzero(old_predictions[prefix].argmax(1) == test[1])
                # CUDA's FP32 mean multiplies the exactly representable count
                # by an FP32 reciprocal. Check that arithmetic exactly instead
                # of comparing it with an FP64 rational under a guessed bound.
                cuda_accuracy = float(np.float32(correct_count)*np.float32(1/len(test[1])))
                same(cuda_accuracy, prior["test_accuracy"], "prior CUDA FP32 accuracy", 0, 0)
                costs = [reported[name] for name in ("fit_validation_feature_seconds", "all_four_solves_and_selection_seconds",
                                                     "test_feature_seconds", "test_head_seconds")]
                require(all(np.isfinite(v) and v >= 0 for v in costs), "finite nonnegative edit cost")
                require(np.isfinite(reported["prior_body_and_head_training_seconds"])
                        and reported["prior_body_and_head_training_seconds"] > 0, "positive retained BP cost")
                total_accounted += sum(costs)
                rows.append(dict(seed=seed, arm=arm, candidate_index=selected, selected_lambda=PENALTIES[selected],
                    prior_accuracy=old_accuracy, test_accuracy=accuracy, test_ce=ce, test_mse=mse,
                    changed_decisions=changed, candidate_diagnostics=diagnostics,
                    new_accounted_edit_seconds=sum(costs), prior_training_seconds=reported["prior_body_and_head_training_seconds"]))
    require(np.isfinite(result["whole_seconds"]) and result["whole_seconds"] >= total_accounted-.05,
            "whole post-fit time does not cover accounted costs")
    require(before == {name: sha(output/name) for name in before}
            and model_before == sha(source/"selected_models.npz"), "read-only artifact identity after replay")
    return dict(passed=True, verifier_sha256=sha(Path(__file__)),
        source_seal_sha256=sha(output/"SOURCE_SEAL.json"), candidate_seal_sha256=sha(output/"CANDIDATES_SEAL.json"),
        source_metadata_sha256=sha(source/"RESULT.json"), source_test_predictions_sha256=sha(source/"test_predictions.npz"),
        upstream_metadata_and_test_predictions_were_in_original_source_seal=False,
        dataset_sha256=sha(data), candidate_count=60, validation_replays=60, test_replays=15,
        candidates_or_encoders_modified=False, any_refitting=False, benchmark_test_previously_seen=True,
        body_implementation="Reused existing independently written NumPy replay; old CUDA outputs rechecked, not a third independent body",
        fp64_solver_coefficients_available=False,
        fp64_diagnostic_scope="Reported original objective/gap checked against FP32 rounding bounds, not exact FP64 coefficient replay",
        rounding_envelope_numeric_budget=3e-10, outward_rounded_interval_certificate=False,
        chronology_scope="Hash-linked artifacts and producer phase order; no external timestamp attestation",
        maxima=maxima, rows=rows, accounted_edit_seconds=total_accounted,
        whole_edit_seconds=result["whole_seconds"], verification_seconds=time.perf_counter()-began,
        claims="Post-fit head edits on already BP-trained bodies; changed MSE objective and previously inspected benchmark; no BP-free encoder or fresh holdout claim")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).with_name("results"))
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("postfit_results"))
    args = parser.parse_args()
    verification = verify(args.source, args.data, args.output)
    target = args.output/"POSTFIT_VERIFICATION.json"
    target.write_text(json.dumps(verification, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: verification[key] for key in ("passed", "candidate_count", "validation_replays",
                                                       "test_replays", "maxima", "verification_seconds")}))
