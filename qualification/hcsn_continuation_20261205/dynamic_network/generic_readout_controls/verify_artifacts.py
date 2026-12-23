"""Read saved arrays and identities only; no fitting, generation or forward pass."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(generic, primary, precision, output):
    seal, fit, evaluation = (read(generic/name) for name in
                             ("CANDIDATES_SEAL.json", "FIT.json", "EVALUATION.json"))
    assert digest(generic/"FIT.json") == seal["fit_sha256"]
    assert digest(generic/"SOURCE_SEAL.json") == seal["source_seal_sha256"]
    assert evaluation["candidates_seal_sha256"] == digest(generic/"CANDIDATES_SEAL.json")
    for name, sha in seal["artifacts"].items():
        assert digest(generic/name) == sha
    for name, sha in seal["primary_data_sha256"].items():
        assert digest(primary/name) == sha
    grid_checks = []
    for item in fit["records"]:
        with np.load(generic/item["candidate"], allow_pickle=False) as candidate, \
             np.load(generic/item["fit_arrays"], allow_pickle=False) as arrays, \
             np.load(primary/f'{item["seed"]}_{item["arm"]}.npz', allow_pickle=False) as original, \
             np.load(primary/f'data_{item["seed"]}.npz', allow_pickle=False) as data:
            for key in ("input", "bias", "recurrent"):
                assert np.array_equal(candidate[key], original["initial_"+key])
            best = min(range(5), key=lambda k: item["selection"]["grid"][k]["validation_half_mse"])
            assert best == item["selection"]["selected_grid_index"] == int(arrays["selected_grid_index"])
            assert np.array_equal(np.r_[candidate["readout"], candidate["offset"]], arrays["grid_weights"][best])
            assert arrays["grid_weights"].shape == (5, 25)
            for k, row in enumerate(item["selection"]["grid"]):
                weight = arrays["grid_weights"][k]
                for split in ("train", "validation"):
                    prediction = arrays[f'{split}_features']@weight[:-1]+weight[-1]
                    assert np.array_equal(prediction, arrays[f'grid_{split}_prediction'][k])
                    target = data[f'{split}_y']
                    mse = float(np.mean((prediction-target)**2))
                    label = "training_half_mse" if split == "train" else "validation_half_mse"
                    assert abs(mse-2*row[label]) <= 2e-15+1e-12*mse
            grid_checks.append({"seed": item["seed"], "arm": item["arm"],
                                "hidden_identity": True, "all_five_grid_predictions": True,
                                "selected_validation_minimum": True})
    external = read(precision/"EVALUATION.json")
    same_population, paired_hcsn, own_mse = [], [], []
    for dataset in evaluation["datasets"]:
        corresponding = [(name, row) for name, row in external["data"].items()
                         if row["rng_seed"] == dataset["data_seed"]]
        assert len(corresponding) == 1
        name, row = corresponding[0]
        assert digest(generic/dataset["artifact"]) == dataset["sha256"]
        assert digest(precision/name) == row["sha256"]
        with np.load(generic/dataset["artifact"], allow_pickle=False) as ours, \
             np.load(precision/name, allow_pickle=False) as theirs:
            for key in ("x", "target"):
                assert np.array_equal(ours[key], theirs[key])
                raw = hashlib.sha256(np.ascontiguousarray(ours[key]).tobytes()).hexdigest()
                assert raw == dataset[key]["contiguous_bytes_sha256"] == row["arrays"][key]["raw_sha256"]
                assert str(ours[key].dtype) == dataset[key]["dtype"] == row["arrays"][key]["dtype"]
                assert list(ours[key].shape) == dataset[key]["shape"] == row["arrays"][key]["shape"]
            target = ours["target"].copy()
        same_population.append({"rng_seed": dataset["data_seed"], "x_and_target_equal": True})
        selected = [r for r in external["records"] if r["seed"] == dataset["model_seed"]
                    and r["scope"].lower() == dataset["population"]
                    and r["origin"] == "head" and r["method"] == "frozen_ridge_selected"
                    and r["arm"] == "hcsn" and r["precision"] == "float64"]
        assert len(selected) == 1
        selected = selected[0]
        assert digest(precision/selected["prediction_artifact"]) == selected["prediction_sha256"]
        with np.load(precision/selected["prediction_artifact"], allow_pickle=False) as saved:
            mse = float(np.mean((saved["float64"]-target)**2))
        assert abs(mse-selected["mse"]) <= 2e-15+1e-12*mse
        paired_hcsn.append({"seed": dataset["model_seed"], "population": dataset["population"],
                            "mse": mse, "candidate_id": selected["id"],
                            "prediction_sha256": selected["prediction_sha256"]})
        for record in (r for r in evaluation["records"] if r["seed"] == dataset["model_seed"]
                       and r["population"] == dataset["population"]):
            assert digest(generic/record["prediction_artifact"]) == record["prediction_sha256"]
            with np.load(generic/record["prediction_artifact"], allow_pickle=False) as saved:
                mse = float(np.mean((saved["prediction"]-target)**2))
            assert abs(mse-record["mse"]) <= 2e-15+1e-12*mse
            own_mse.append({"seed": record["seed"], "arm": record["arm"],
                            "population": record["population"], "mse_reproduced": True})
    result = {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "all_checks_pass": True,
              "verification_script_sha256": digest(Path(__file__)), "fit_checks": grid_checks,
              "fresh_prediction_checks": own_mse, "same_populations_as_precision": same_population,
              "paired_hcsn_frozen_fp64": paired_hcsn,
              "generic_evaluation_sha256": digest(generic/"EVALUATION.json"),
              "precision_evaluation_sha256": digest(precision/"EVALUATION.json"),
              "precision_candidate_seal_sha256": digest(precision/"CANDIDATES_SEAL.json"),
              "candidate_fits_performed": 0, "datasets_generated": 0, "model_forwards": 0,
              "same_populations_are_independent_repetitions": False}
    with output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"all_checks_pass": True, "fit_candidates": len(grid_checks),
                      "fresh_predictions": len(own_mse), "same_populations": len(same_population)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("generic", "primary", "precision", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    verify(args.generic.resolve(), args.primary.resolve(), args.precision.resolve(), args.output.resolve())
