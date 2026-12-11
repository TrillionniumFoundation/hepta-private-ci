"""Independent artifact-only checks; no solver, generator or encoder invocation."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RUN = HERE / "fp32_run"
PRIMARY = HERE.parent / "task_run"
ARMS = ("hcsn", "generic_rewards", "generic_force", "tanh_state_matched")
SEEDS = (65201, 65203, 65209)
HIDDEN = ("input", "bias", "recurrent")
GRID = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name] for name in archive.files}


def require(value, message):
    if not value:
        raise AssertionError(message)


def same(left, right, message):
    require(left.shape == right.shape and left.dtype == right.dtype
            and np.array_equal(left, right), message)


def loss(prediction, target):
    error = prediction.astype(np.float64)-target
    return float(np.mean(error*error))


def head(features, center, scale, weights):
    z = (features-center)/scale
    prediction = z@weights[:-1]+weights[-1]
    require(z.dtype == prediction.dtype == np.float32, "head arithmetic is not FP32")
    return z, prediction


def main():
    start = time.perf_counter()
    source, seal = read(RUN/"SOURCE_SEAL.json"), read(RUN/"CANDIDATES_SEAL.json")
    fit, evaluation = read(RUN/"FIT.json"), read(RUN/"EVALUATION.json")
    require(digest(RUN/"FIT.json") == seal["fit_sha256"], "fit identity")
    require(digest(RUN/"SOURCE_SEAL.json") == seal["source_seal_sha256"], "source identity")
    require(digest(PRIMARY/"SUMMARY.json") == source["primary_summary_sha256"], "primary summary")
    require(digest(PRIMARY/"SOURCE_SEAL.json") == source["primary_source_seal_sha256"], "primary source")
    for name, expected in source["sha256"].items():
        require(digest(ROOT/name) == expected, "source identity: "+name)
    for name, expected in seal["primary_data_sha256"].items():
        require(digest(PRIMARY/name) == expected, "primary data: "+name)
    for name, expected in seal["artifacts"].items():
        require(digest(RUN/name) == expected, "candidate/grid identity: "+name)
    expected_pairs = {(seed, arm) for seed in SEEDS for arm in ARMS}
    require(len(fit["records"]) == 12 and
            {(row["seed"], row["arm"]) for row in fit["records"]} == expected_pairs,
            "fit candidate coverage")
    candidate_by_pair, fit_checks = {}, []
    for row in fit["records"]:
        seed, arm = row["seed"], row["arm"]
        saved = arrays(RUN/row["fit_arrays"])
        candidate = arrays(RUN/row["candidate"])
        primary_data = arrays(PRIMARY/f"data_{seed}.npz")
        primary_model = arrays(PRIMARY/f"{seed}_{arm}.npz")
        for name in HIDDEN:
            same(candidate[name], primary_model["initial_"+name].astype(np.float32),
                 "initial hidden conversion")
        require(all(v.dtype == np.float32 for v in candidate.values()), "candidate dtype")
        require(sum(value.size for value in candidate.values()) == 313, "candidate scalar budget")
        ft, fv = saved["raw_train_features32"], saved["raw_validation_features32"]
        require(ft.shape == (128, 24) and fv.shape == (64, 24), "feature shapes")
        require(ft.dtype == fv.dtype == np.float32, "raw feature dtype")
        mean = ft.astype(np.float64).mean(axis=0)
        std = ft.astype(np.float64).std(axis=0, ddof=0)
        center, scale = mean.astype(np.float32), np.where(std == 0, 1., std).astype(np.float32)
        same(saved["training_mean64"], mean, "training mean")
        same(saved["training_std64"], std, "training std")
        same(candidate["center32"], center, "serialized center")
        same(candidate["scale32"], scale, "serialized scale")
        same(saved["center32"], center, "grid center")
        same(saved["scale32"], scale, "grid scale")
        same(saved["zero_variance"], std == 0, "zero variance decision")
        same(saved["grid_weights32"], saved["grid_weights64"].astype(np.float32), "head serialization")
        require(np.array_equal(saved["lambda_grid"], np.asarray(GRID)), "lambda grid")
        losses = []
        for index, record in enumerate(row["selection"]["grid"]):
            weights = saved["grid_weights32"][index]
            train_z, train_prediction = head(ft, center, scale, weights)
            val_z, val_prediction = head(fv, center, scale, weights)
            same(train_z, saved["normalized_train_features32"], "training normalization")
            same(val_z, saved["normalized_validation_features32"], "validation normalization")
            same(train_prediction, saved["grid_train_prediction32"][index], "training FP32 prediction")
            same(val_prediction, saved["grid_validation_prediction32"][index], "validation FP32 prediction")
            train_loss = loss(train_prediction, primary_data["train_y"])
            val_loss = loss(val_prediction, primary_data["validation_y"])
            require(train_loss == record["actual_fp32_training_mse"], "training loss")
            require(val_loss == record["actual_fp32_validation_mse"], "validation loss")
            eligible = bool(np.all(np.isfinite(weights)) and np.all(np.isfinite(train_prediction))
                            and np.all(np.isfinite(val_prediction)) and np.isfinite(val_loss))
            require(eligible == record["eligible"], "eligibility")
            losses.append(val_loss if eligible else float("inf"))
        selected = int(np.argmin(losses))
        require(selected == row["selection"]["selected_grid_index"] == int(saved["selected_grid_index"]),
                "strict first validation minimum")
        require(GRID[selected] == row["selection"]["selected_lambda"], "selected lambda")
        same(np.r_[candidate["readout"], candidate["offset"]], saved["grid_weights32"][selected],
             "selected head identity")
        candidate_by_pair[(seed, arm)] = candidate
        fit_checks.append({"seed": seed, "arm": arm, "selected_index": selected,
                           "selected_lambda": GRID[selected], "all_grid_predictions_bitwise_equal": True})
    require(len(evaluation["datasets"]) == 6 and len(evaluation["records"]) == 24,
            "fresh population/result count")
    datasets, dataset_checks = {}, []
    for row in evaluation["datasets"]:
        path = RUN/row["artifact"]
        require(digest(path) == row["sha256"], "fresh archive identity")
        saved = arrays(path)
        for name, identity in row["arrays"].items():
            value = saved[name]
            require(list(value.shape) == identity["shape"] and str(value.dtype) == identity["dtype"],
                    "fresh array metadata")
            require(hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()
                    == identity["contiguous_bytes_sha256"], "fresh raw byte identity")
        x, target = saved["x"], saved["target"]
        require(x.shape == (1024, 40, 5) and target.shape == (1024,), "fresh shapes")
        same(saved["x32"], x.astype(np.float32), "fresh input conversion")
        b = x[np.arange(1024), np.argmax(x[:, :, 3], axis=1), 2]
        same(target, np.where(x[:, 30, 4] < 0, x[:, 0, 0], b), "target matches shown query/message")
        expected_seed = {65201: 65421, 65203: 65423, 65209: 65429}[row["model_seed"]]
        expected_seed += 10000 if row["population"] == "ood" else 0
        require(row["data_seed"] == expected_seed, "fresh RNG seed declaration")
        datasets[(row["model_seed"], row["population"])] = saved
        dataset_checks.append({"seed": row["model_seed"], "population": row["population"],
                               "data_seed": row["data_seed"], "target_from_saved_message_checked": True})
    fresh_checks = []
    observed = set()
    for row in evaluation["records"]:
        key = row["seed"], row["arm"]
        observed.add((*key, row["population"]))
        candidate = candidate_by_pair[key]
        require(digest(RUN/row["candidate"]) == row["candidate_sha256"], "fresh candidate identity")
        require(digest(RUN/row["prediction_artifact"]) == row["prediction_sha256"], "prediction identity")
        saved = arrays(RUN/row["prediction_artifact"])
        z, prediction = head(saved["raw_features32"], candidate["center32"], candidate["scale32"],
                             np.r_[candidate["readout"], candidate["offset"]])
        same(z, saved["normalized_features32"], "fresh normalization")
        same(prediction, saved["prediction32"], "fresh FP32 prediction")
        target = datasets[(row["seed"], row["population"])]["target"]
        score = loss(prediction, target)
        require(score == row["mse"] and np.all(np.isfinite(prediction)), "fresh MSE/finite")
        state = saved["first_four_final_states32"]
        require(state.dtype == np.float32 and state.shape == (4, 8, 28), "saved final-state dtype/shape")
        require(np.all(np.isfinite(state)), "saved final-state finite")
        if row["arm"] != "tanh_state_matched":
            require(np.max(np.abs(state.sum(axis=-1)-1)) <= 1e-4 and np.min(state) >= -1e-7,
                    "saved final-state probability invariants")
            require(row["mass_error"] <= 1e-4 and row["minimum_state"] >= -1e-7,
                    "reported all-forward probability invariants")
        fresh_checks.append({"seed": row["seed"], "arm": row["arm"], "population": row["population"],
                             "mse": score, "prediction_bitwise_equal": True})
    require(observed == {(s, a, p) for s in SEEDS for a in ARMS for p in ("id", "ood")}, "fresh coverage")
    result = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "passed": True,
              "verification_source_sha256": digest(Path(__file__)),
              "candidates_seal_sha256": digest(RUN/"CANDIDATES_SEAL.json"),
              "evaluation_sha256": digest(RUN/"EVALUATION.json"),
              "source_and_primary_identities_verified": True,
              "training_or_solver_rerun": False, "fresh_generator_called": False,
              "encoder_rerun": False, "fit_checks": fit_checks, "dataset_checks": dataset_checks,
              "fresh_checks": fresh_checks, "whole_verification_seconds": time.perf_counter()-start,
              "scope_limit": "Recomputes archived FP32 normalization/head arithmetic and labels; does not independently replay hidden encoders. Only the saved first four final states are directly rechecked; all-step invariant fields are runner-reported."}
    with (HERE/"POSTRUN_VERIFICATION.json").open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": True, "candidate_count": len(fit_checks), "fresh_records": len(fresh_checks),
                      "seconds": result["whole_verification_seconds"]}))


if __name__ == "__main__":
    main()
