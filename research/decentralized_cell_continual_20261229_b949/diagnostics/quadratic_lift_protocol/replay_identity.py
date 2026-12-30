"""Exact original train/validation replay; no fitting is permitted here."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np


class IdentityFailure(ValueError):
    def __init__(self, gate, observed=None, expected=None):
        self.receipt = dict(gate=gate, observed=observed, expected=expected)
        super().__init__(gate)


def require(condition, gate, observed=None, expected=None):
    if not condition:
        raise IdentityFailure(gate, observed, expected)


def same_array(actual, expected):
    return (actual.dtype == expected.dtype and actual.shape == expected.shape
            and actual.tobytes(order="C") == expected.tobytes(order="C"))


def load_npz(path, names):
    with np.load(path, allow_pickle=False) as archive:
        require(set(archive.files) == set(names), "NPZ exact schema", archive.files, sorted(names))
        return {name: archive[name].copy() for name in names}


def load_original_modules(repo):
    original = repo / "research/decentralized_cell_20261229/natural_text_zero_bp"
    frozen = original / "frozen"
    sys.path.insert(0, str(original))
    sys.path.insert(0, str(frozen / "research/ndu_portfolio_continuation_20261229/natural_inputs"))
    import corpus
    import ridge_readout
    import run_text_comparison
    import text_models
    config, model_type = text_models.hcsn_types(frozen)
    return dict(corpus=corpus, ridge=ridge_readout, runner=run_text_comparison,
                config=config, model_type=model_type)


def validate_windows(inputs, pin, chapters, array_digest, source_sha):
    seed = pin["seed"]
    values = load_npz(inputs / f"run/windows_{seed}.npz", ("x", "y"))
    x, y = values["x"], values["y"]
    require(x.dtype == y.dtype == np.dtype("int64") and x.shape == y.shape == (100, 8, 64),
            "original window dtype/shape")
    digest = array_digest(x, y)
    require(digest == pin["exact_window_stream_sha256"], "original window stream", digest,
            pin["exact_window_stream_sha256"])
    ledger = json.loads((inputs / f"run/window_ledger_{seed}.json").read_bytes())
    required = dict(seed=seed, rng_seed=seed + 100000, steps=100, batch=8, length=64,
                    target_updates=51200, exact_input_target_sha256=digest, source_sha256=source_sha,
                    repeated_phrases_not_deduplicated=True)
    for key, expected in required.items():
        require(ledger.get(key) == expected, "window ledger " + key, ledger.get(key), expected)
    rows = ledger["rows"]
    require(len(rows) == 800, "window ledger row count", len(rows), 800)
    starts, previous = {}, 0
    for chapter in range(1, 9):
        starts[chapter] = previous
        previous += len(chapters[chapter]) - 64
    unique = set()
    for index, row in enumerate(rows):
        step, batch = divmod(index, 8)
        chapter, offset = row["chapter"], row["input_offset"]
        require(row["step"] == step + 1 and row["batch_index"] == batch and row["length"] == 64,
                "original ledger order")
        require(type(chapter) is int and chapter in range(1, 9) and type(offset) is int
                and 0 <= offset < len(chapters[chapter]) - 64, "training chapter/offset whitelist")
        require(row["draw"] == starts[chapter] + offset, "original draw/offset relation")
        raw = chapters[chapter][offset:offset + 65].astype(np.int64)
        require(np.array_equal(raw[:-1], x[step, batch]) and np.array_equal(raw[1:], y[step, batch]),
                "original corpus/window identity")
        require(array_digest(x[step, batch], y[step, batch]) == row["input_target_sha256"],
                "original row digest")
        unique.update((chapter, offset + position) for position in range(1, 65))
    require(len(unique) == ledger["unique_source_target_offsets"], "original unique offset count")
    return x, y, dict(rows=800, target_exposures=51200, exact_window_stream_sha256=digest,
                     all_original_corpus_offsets_match=True, resampled=False)


def frozen_state(model, pin, runner, phase):
    digest = runner.state_hash(model)
    expected = pin["checkpoint_state_sha256"]
    require(expected == pin["initial_state_sha256"] == pin["encoder_frozen_hash"],
            "declared original state identities")
    require(digest == expected, phase + ": state identity", digest, expected)
    require(all(not parameter.requires_grad and parameter.grad is None for parameter in model.parameters()),
            phase + ": frozen parameters and absent gradients")
    return dict(phase=phase, state_sha256=digest, all_requires_grad_false=True, all_grad_none=True)


def score_head(head, cache, expected, ridge, budget, phase, *, retain):
    metrics = ridge.Metrics(retain=retain)
    raw_rows, raw_sum = ([] if retain else None), 0.0
    raw_digest = hashlib.sha256()
    timing = dict(score_multiply_seconds=0.0, raw_loss_seconds=0.0,
                  probability_projection_seconds=0.0, metric_seconds=0.0)
    for hidden, labels in cache:
        budget.check(phase)
        started = time.perf_counter()
        scores = head.scores(hidden)
        timing["score_multiply_seconds"] += time.perf_counter() - started
        started = time.perf_counter()
        raw = np.einsum("ij,ij->i", scores, scores) - 2 * scores[np.arange(labels.size), labels] + 1
        require(np.isfinite(raw).all(), phase + ": finite raw losses")
        raw_sum += float(raw.sum(dtype=np.float64))
        raw_digest.update(np.ascontiguousarray(labels, dtype="<i8").tobytes())
        raw_digest.update(np.ascontiguousarray(raw, dtype="<f8").tobytes())
        if retain:
            raw_rows.append(raw.copy())
        timing["raw_loss_seconds"] += time.perf_counter() - started
        started = time.perf_counter()
        probabilities = ridge.mixed_probabilities(ridge.simplex_projection(scores))
        timing["probability_projection_seconds"] += time.perf_counter() - started
        started = time.perf_counter()
        metrics.add(probabilities, labels)
        timing["metric_seconds"] += time.perf_counter() - started
    result = metrics.result(expected)
    result.update(raw_squared_loss=raw_sum / expected,
                  raw_loss_stream_sha256=raw_digest.hexdigest(), timing=timing)
    return result, (metrics.retained, raw_rows) if retain else None


def preflight_seed(inputs, pin, chapters, validation, modules, budget):
    import torch
    seed = pin["seed"]
    runner, ridge = modules["runner"], modules["ridge"]
    receipt = dict(seed=seed, status="in_progress", phases={}, states=[])
    budget.seed_receipts.append(receipt)
    prefix = f"seed_{seed}"
    started = time.perf_counter()
    x, y, receipt["windows"] = validate_windows(inputs, pin, chapters, runner.array_digest,
                                                runner.SOURCE_SHA)
    receipt["phases"]["window_validation_seconds"] = time.perf_counter() - started
    budget.check(prefix + "/checkpoint-load")
    started = time.perf_counter()
    model = modules["model_type"](modules["config"](width=32, layers=2, vocab_size=256,
                                                  scan_mode="parallel"))
    original = torch.load(inputs / f"run/zero_bp_ridge_{seed}.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(original, strict=True)
    del original
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    model.eval()
    receipt["states"].append(frozen_state(model, pin, runner, "loaded"))
    receipt["phases"]["checkpoint_load_seconds"] = time.perf_counter() - started
    train, train_receipt = runner.cache_hidden(model, zip(x, y), budget, prefix + "/train-hidden")
    receipt["train_cache"] = train_receipt
    receipt["states"].append(frozen_state(model, pin, runner, "train hidden"))
    for key, value in pin["train_cache"].items():
        require(train_receipt[key] == value, "original train cache " + key, train_receipt[key], value)
    val, val_receipt = runner.cache_hidden(model, validation, budget, prefix + "/validation-hidden")
    receipt["validation_cache"] = val_receipt
    receipt["states"].append(frozen_state(model, pin, runner, "validation hidden"))
    for key, value in pin["validation_cache"].items():
        require(val_receipt[key] == value, "original validation cache " + key, val_receipt[key], value)
    budget.retained_cache_bytes += sum(h.nbytes + t.nbytes for h, t in train + val)
    budget.check(prefix + "/original-moments")
    started = time.perf_counter()
    names = ("count", "x", "xx", "xy", "counts", "minimum", "maximum")
    saved = load_npz(inputs / f"run/ridge_statistics_{seed}.npz", names)
    replayed = ridge.RidgeStatistics(32)
    for hidden, labels in train:
        budget.check(prefix + "/original-moments")
        replayed.add(hidden, labels)
    matched = {name: same_array(np.asarray(getattr(replayed, name)), saved[name]) for name in names}
    require(all(matched.values()), "original moment dtype/shape/bytes", matched, {k: True for k in names})
    receipt["original_moment_arrays_exact"] = matched
    receipt["phases"]["original_moment_seconds"] = time.perf_counter() - started
    values = load_npz(inputs / f"run/ridge_readout_{seed}.npz",
                      ("mean", "scale", "label_mean", "weight", "regularizer"))
    require(all(v.dtype == np.dtype("float64") for v in values.values()), "original affine float64")
    require(values["regularizer"].shape == () and float(values.pop("regularizer")) == 1e-6,
            "original selected fixed lambda")
    require(values["mean"].shape == values["scale"].shape == (32,)
            and values["weight"].shape == (32, 256) and values["label_mean"].shape == (256,)
            and all(np.isfinite(v).all() for v in values.values())
            and np.all(values["scale"] > 0), "original affine shape and finite values")
    affine = ridge.RidgeReadout(**values, regularizer=1e-6, diagnostics={})
    affine_train, _ = score_head(affine, train, 51200, ridge, budget,
                                prefix + "/affine-train-score", retain=False)
    affine_val, val_rows = score_head(affine, val, 26149, ridge, budget,
                                     prefix + "/affine-validation-score", retain=True)
    for key, expected in pin["original_validation_control"].items():
        require(affine_val[key] == expected, "original affine validation " + key,
                affine_val[key], expected)
    receipt["affine_validation_control_exact"] = True
    receipt["affine_train"], receipt["affine_validation"] = affine_train, affine_val
    receipt["states"].append(frozen_state(model, pin, runner, "original moment and affine replay"))
    receipt["status"] = "passed"
    budget.check(prefix + "/preflight-passed")
    return dict(seed=seed, pin=pin, model=model, train=train, validation=val,
                original_statistics=saved, affine=affine, affine_validation_rows=val_rows,
                receipt=receipt)
