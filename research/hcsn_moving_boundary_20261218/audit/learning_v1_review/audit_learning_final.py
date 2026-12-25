"""Read-only audit of published arrays/results; no model execution or imports."""

import ast
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent


def decode_payload(name):
    """Read immutable Git objects rather than mutable current working files."""
    payload = json.loads((ROOT / "publication_metadata.json").read_text())[name]
    repository = ROOT.parents[3]
    result, checks = {}, {}
    for key, item in payload["files"].items():
        process = subprocess.run(
            [
                "git",
                "-C",
                str(repository),
                "show",
                payload["commit"] + ":" + item["path"],
            ],
            capture_output=True,
            check=False,
        )
        if process.returncode:
            raise RuntimeError(
                "Required pinned Git object is unavailable: " + process.stderr.decode()
            )
        raw = process.stdout
        digest = hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest()
        checks[key] = {
            "published_blob_sha": item["sha"],
            "git_blob_matches": digest == item["sha"],
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        }
        assert digest == item["sha"], key
        result[key] = raw
    return payload["commit"], result, checks


def read_npy(raw):
    assert raw[:6] == b"\x93NUMPY"
    width = 2 if raw[6] == 1 else 4
    length = int.from_bytes(raw[8 : 8 + width], "little")
    offset = 8 + width + length
    header = ast.literal_eval(raw[8 + width : offset].decode().strip())
    assert not header["fortran_order"]
    shape = header["shape"]
    count = math.prod(shape)
    code = {"<f8": "d", "<i8": "q"}[header["descr"]]
    assert len(raw) - offset == count * 8
    return {
        "shape": list(shape),
        "dtype": header["descr"],
        "values": list(struct.unpack("<" + str(count) + code, raw[offset:])),
    }


def metrics(prediction, truth):
    n = len(truth)
    assert len(prediction) == n and all(0 < p < 1 for p in prediction)
    nll = (
        math.fsum(
            -q * math.log(p) - (1 - q) * math.log1p(-p)
            for p, q in zip(prediction, truth)
        )
        / n
    )
    rmse = math.sqrt(math.fsum((p - q) ** 2 for p, q in zip(prediction, truth)) / n)
    return nll, rmse


def affine_probability(x, drift, sigma, horizon):
    scale = sigma * math.sqrt(horizon)
    return (
        math.erfc((x + drift * horizon) / (scale * math.sqrt(2))) / 2
        + math.exp(-2 * drift * x / sigma**2)
        * math.erfc((x - drift * horizon) / (scale * math.sqrt(2)))
        / 2
    )


def main():
    commit, raw, publication = decode_payload("learning_remote_payload.json")
    source_commit, source_raw, source_checks = decode_payload(
        "learning_source_payload.json"
    )
    summary = json.loads(raw["summary.json"])
    started = json.loads(raw["started.json"])
    protocol = json.loads(source_raw["protocol.json"])["learning"]
    source_match = {
        name: source_checks[name]["sha256"] == digest
        for name, digest in summary["source_sha256"].items()
    }
    assert all(source_match.values())
    assert started["source_sha256"] == summary["source_sha256"]
    audit = {
        "schema": "hepta.hcsn.learning-final-independent-review.v1",
        "result_commit": commit,
        "source_commit": source_commit,
        "method": "Python standard library only: decode NPZ arrays, inspect JSON and source, recompute saved prediction metrics and closed-form scalar baselines; no model or training execution.",
        "publication_files": publication,
        "source_hash_checks": source_match,
        "start_and_finish_source_hashes_match": True,
        "current_learn_py_identity_note": "Parent added a model_type factory after this run. Formal learning_v1 belongs to f3bbaf9, not the current mutable working file.",
        "prior_commit_6440f2f_note": "Read-only local Git check before the executor reset found learn.py, learning_data.py and protocol.json matching, but both numerical kernel files differed. It is not the exact execution source commit.",
        "seeds": [],
        "aggregate": {},
    }
    all_covariates = set()
    for record in summary["results"]:
        seed = record["seed"]
        npz_raw = raw[f"inputs_{seed}.npz"]
        assert hashlib.sha256(npz_raw).hexdigest() == record["data_sha256"]
        with zipfile.ZipFile(io.BytesIO(npz_raw)) as archive:
            arrays = {
                name[:-4]: read_npy(archive.read(name)) for name in archive.namelist()
            }
        covariates = {}
        for split, size in [("train", 128), ("validation", 64), ("test", 256)]:
            array = arrays[split + "_covariates"]
            assert array["shape"] == [size, 2]
            flat = array["values"]
            assert all(math.isfinite(x) and -1 <= x <= 1 for x in flat)
            pairs = list(zip(flat[::2], flat[1::2]))
            assert len(set(pairs)) == size
            assert not set(pairs) & all_covariates
            all_covariates.update(pairs)
            covariates[split] = pairs
        for split, trials in [("train", 256), ("validation", 1024)]:
            counts = arrays[split + "_counts"]["values"]
            assert all(isinstance(x, int) and 0 <= x <= trials for x in counts)
        truth = arrays["test_true_risk"]["values"]
        assert len(truth) == 256 and all(0 < q < 1 and math.isfinite(q) for q in truth)
        seed_out = {
            "seed": seed,
            "npz_sha256_matches_summary": True,
            "array_shapes": {k: v["shape"] for k, v in arrays.items()},
            "all_splits_and_seeds_have_distinct_exact_covariate_rows": True,
            "truth_risk_range": [min(truth), max(truth)],
            "count_ranges": {
                name: [min(arrays[name]["values"]), max(arrays[name]["values"])]
                for name in ["train_counts", "validation_counts"]
            },
            "models": {},
        }
        for name, model in record["models"].items():
            assert not model.get("failed", False)
            prediction = model["test_predictions"]
            nll, rmse = metrics(prediction, truth)
            out = {
                "test_expected_nll": nll,
                "test_risk_rmse": rmse,
                "nll_recompute_absolute_error": abs(nll - model["test_expected_nll"]),
                "rmse_recompute_absolute_error": abs(rmse - model["test_risk_rmse"]),
                "fit_wall_seconds": model["fit_wall_seconds"],
                "test_wall_seconds": model.get("test_wall_seconds"),
                "recorded_prediction_refinement_max_absolute_error": model.get(
                    "test_prediction_refinement_max_absolute_error"
                ),
            }
            if name != "frozen_boundary":
                history = model["history"]
                assert [h["step"] for h in history] == list(range(1, 161))
                values = [h["validation_nll"] for h in history]
                best = min(values)
                step = values.index(best) + 1
                assert (
                    step == model["selection_step"] and best == model["validation_nll"]
                )
                sorted_values = sorted(values)
                out.update(
                    {
                        "selection_step": step,
                        "validation_nll": best,
                        "second_best_gap": sorted_values[1] - best,
                        "last_validation_minus_selected": values[-1] - best,
                        "parameters": model["parameters"],
                        "steps_within_1e_6_of_best": [
                            i + 1
                            for i, value in enumerate(values)
                            if value <= best + 1e-6
                        ],
                        "steps_within_1e_5_of_best": [
                            i + 1
                            for i, value in enumerate(values)
                            if value <= best + 1e-5
                        ],
                    }
                )
            if name in ["logistic_features", "endpoint_chord", "frozen_boundary"]:
                rebuilt = {}
                for split in ["test", "validation"]:
                    if name == "logistic_features":
                        w = model["parameters"]
                        rebuilt[split] = [
                            1
                            / (
                                1
                                + math.exp(
                                    -(
                                        w[0]
                                        + w[1] * z[0]
                                        + w[2] * z[1]
                                        + w[3] * z[0] * z[1]
                                    )
                                )
                            )
                            for z in covariates[split]
                        ]
                    else:
                        coefficient = model.get("parameters", [0.0])[0]
                        rebuilt[split] = [
                            affine_probability(
                                0.2, 0.02 - coefficient * z[0], 0.25, 1.5
                            )
                            for z in covariates[split]
                        ]
                out["independent_prediction_max_absolute_error"] = max(
                    abs(a - b) for a, b in zip(rebuilt["test"], prediction)
                )
                if name != "frozen_boundary":
                    val_truth = [
                        x / 1024 for x in arrays["validation_counts"]["values"]
                    ]
                    val_nll, _ = metrics(rebuilt["validation"], val_truth)
                    out["independent_selected_validation_nll_absolute_error"] = abs(
                        val_nll - model["validation_nll"]
                    )
            seed_out["models"][name] = out
        full = record["models"]["full_polygon"]
        logistic = record["models"]["logistic_features"]
        crossing = [
            h["step"]
            for h in full["history"]
            if h["validation_nll"] <= logistic["validation_nll"]
        ]
        seed_out["full_vs_logistic"] = {
            "logistic_minus_full_test_nll": logistic["test_expected_nll"]
            - full["test_expected_nll"],
            "logistic_minus_full_test_rmse": logistic["test_risk_rmse"]
            - full["test_risk_rmse"],
            "full_to_logistic_fit_time_ratio": full["fit_wall_seconds"]
            / logistic["fit_wall_seconds"],
            "first_full_step_at_logistic_selected_validation_nll": min(crossing)
            if crossing
            else None,
            "matched_quality_wall_time_measured": False,
        }
        audit["seeds"].append(seed_out)
    for name in protocol["comparators"]:
        rows = [s["models"][name] for s in audit["seeds"]]
        audit["aggregate"][name] = {
            "mean_test_expected_nll": statistics.mean(
                r["test_expected_nll"] for r in rows
            ),
            "mean_seed_test_risk_rmse": statistics.mean(
                r["test_risk_rmse"] for r in rows
            ),
            "pooled_test_risk_rmse": math.sqrt(
                statistics.mean(r["test_risk_rmse"] ** 2 for r in rows)
            ),
            "mean_fit_wall_seconds": statistics.mean(
                r["fit_wall_seconds"] for r in rows
            ),
            "total_fit_wall_seconds": sum(r["fit_wall_seconds"] for r in rows),
            "selection_steps": [r.get("selection_step") for r in rows],
            "maximum_recorded_refinement_error": max(
                (
                    r["recorded_prediction_refinement_max_absolute_error"]
                    for r in rows
                    if r["recorded_prediction_refinement_max_absolute_error"]
                    is not None
                ),
                default=None,
            ),
        }
    audit["aggregate"]["all"] = {
        "model_runs": 12,
        "fitted_runs": 9,
        "distinct_covariate_rows_all_seeds": len(all_covariates),
        "maximum_nll_recompute_error": max(
            m["nll_recompute_absolute_error"]
            for s in audit["seeds"]
            for m in s["models"].values()
        ),
        "maximum_rmse_recompute_error": max(
            m["rmse_recompute_absolute_error"]
            for s in audit["seeds"]
            for m in s["models"].values()
        ),
        "runner_measured_wall_seconds": summary["wall_seconds"],
        "wall_scope": "Includes warmup, data generation/write, fit, evaluation and refinement from the main timer; excludes module import and earlier source/start-record setup.",
        "max_prediction_refinement_scope": "Copied from the existing formal run; no quadrature replay performed during this audit.",
    }
    (ROOT / "LEARNING_FINAL_REVIEW.json").write_text(
        json.dumps(audit, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps(audit["aggregate"], indent=2))
    print(
        json.dumps(
            [
                {k: v for k, v in s.items() if k in ["seed", "full_vs_logistic"]}
                for s in audit["seeds"]
            ],
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
