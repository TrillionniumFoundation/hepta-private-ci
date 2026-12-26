"""Readout-only direct fit with the seed's unchanged initial HCSN encoder."""

import time
import hashlib

import numpy as np
import torch

from model import make_model
from runtime_common import (BudgetExceeded, fingerprint, increment, load_test, metrics,
                            new_ledger, predict, save_json, save_npz, selection_key, timed)


def fit(seed, data, protocol, budget, output):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    ledger = new_ledger()
    record = {"model": "ridge", "seed": seed, "status": "running", "ledger": ledger,
              "candidates": [], "selected_lambda": None, "test": None,
              "fitted_readout_coefficients": 534, "frozen_encoder_parameters": 101640,
              "backward_calls": 0, "test_evaluations_started": 0}
    batch_size = protocol["training"]["batch_size"]
    torch.cuda.reset_peak_memory_stats()
    record["cuda_baseline_allocated_bytes"] = torch.cuda.memory_allocated()
    raw = {}
    try:
        budget.check()
        with timed(ledger, "setup"):
            classifier = make_model("hcsn", seed).to("cuda").requires_grad_(False)
            record["initial_encoder_sha256"] = fingerprint(classifier)
        with timed(ledger, "training_feature_extraction"):
            train_features = predict(classifier, data["train_x"], batch_size, budget, ledger,
                                     "training_feature", features=True).astype(np.float64)
        with timed(ledger, "validation_feature_extraction"):
            validation_features = predict(classifier, data["validation_x"], batch_size, budget, ledger,
                                          "validation_feature", features=True).astype(np.float64)
        with timed(ledger, "feature_standardization_and_gram"):
            mean, std = train_features.mean(0), train_features.std(0, ddof=0)
            scale = np.maximum(std, protocol["ridge"]["feature_standardization"]["std_floor"])
            training = np.column_stack(((train_features - mean) / scale, np.ones(len(train_features))))
            validation = np.column_stack(((validation_features - mean) / scale, np.ones(len(validation_features))))
            x, xv = torch.tensor(training, device="cuda"), torch.tensor(validation, device="cuda")
            targets = torch.nn.functional.one_hot(data["train_y"], 6).double()
            gram, rhs = x.T @ x / len(x), x.T @ targets / len(x)
            penalty = torch.eye(x.shape[1], dtype=torch.float64, device="cuda")
            penalty[-1, -1] = 0
            record["training_features_sha256"] = hashlib.sha256(train_features.astype("<f4").tobytes()).hexdigest()
            record["validation_features_sha256"] = hashlib.sha256(validation_features.astype("<f4").tobytes()).hexdigest()
            raw.update({"training_gram": gram.cpu().numpy(), "training_rhs": rhs.cpu().numpy(),
                        "mean": mean, "raw_std": std, "scale": scale,
                        "training_labels": data["train_y"].cpu().numpy(),
                        "validation_labels": data["validation_y"]})
        selected = None
        for index, strength in enumerate(protocol["ridge"]["lambdas"]):
            budget.check()
            before_solve = ledger["seconds"].get("solves", 0.0)
            with timed(ledger, "solves"):
                coefficients = torch.linalg.solve(gram + strength * penalty, rhs)
                if not torch.isfinite(coefficients).all():
                    raise ArithmeticError("nonfinite direct readout solve")
                increment(ledger, "linear_solves")
            with timed(ledger, "validation"):
                scores = (xv @ coefficients).cpu().numpy()
                validation_metrics = metrics(scores, data["validation_y"])
                increment(ledger, "validation_passes")
                increment(ledger, "validation_readout_examples", len(scores))
            candidate = {"lambda": strength, "validation": validation_metrics,
                         "solve_seconds": ledger["seconds"]["solves"] - before_solve}
            record["candidates"].append(candidate)
            if selected is None or selection_key(validation_metrics) < selection_key(selected["validation"]):
                selected = candidate
                best_coefficients = coefficients.clone()
                record["selected_lambda"] = strength
            raw[f"coefficients_{index}"] = coefficients.cpu().numpy()
            raw[f"validation_scores_{index}"] = scores
            with timed(ledger, "checkpoint"):
                save_npz(output / "fit_arrays.npz", **raw)
            record["elapsed_seconds"] = time.perf_counter() - started
            save_json(output / "record.json", record)
        budget.check()
        with timed(ledger, "test_preparation"):
            test_x, test_y, test_subjects = load_test(data, "cuda")
        with timed(ledger, "test"):
            record["test_evaluations_started"] += 1
            features = predict(classifier, test_x, batch_size, budget, ledger, "test_feature", features=True)
            design = np.column_stack(((features.astype(np.float64) - mean) / scale, np.ones(len(features))))
            scores = (torch.tensor(design, device="cuda") @ best_coefficients).cpu().numpy()
            record["test"] = metrics(scores, test_y)
            increment(ledger, "test_passes")
            increment(ledger, "test_readout_examples", len(scores))
        with timed(ledger, "checkpoint"):
            save_npz(output / "test_predictions.npz", scores=scores, labels=test_y,
                                predictions=scores.argmax(1), subjects=test_subjects,
                                official_window_indices=np.arange(len(test_y)),
                                selected_coefficients=best_coefficients.cpu().numpy())
        record["status"] = "complete"
    except Exception as error:
        record["status"] = "budget-exhausted" if isinstance(error, BudgetExceeded) else "failed"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
        if raw:
            try:
                with timed(ledger, "checkpoint"):
                    save_npz(output / "fit_arrays.npz", **raw)
            except Exception as save_error:
                record["partial_save_error"] = str(save_error)
    record["full_grid_completed"] = len(record["candidates"]) == len(protocol["ridge"]["lambdas"])
    record["elapsed_seconds"] = time.perf_counter() - started
    record["cuda_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    record["cuda_peak_reserved_bytes"] = torch.cuda.max_memory_reserved()
    save_json(output / "record.json", record)
    return record
