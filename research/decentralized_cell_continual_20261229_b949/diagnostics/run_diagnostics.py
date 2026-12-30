"""Run exploratory diagnostics on the frozen public corpus or retained NPZ data."""
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform

import numpy as np
from sufficiency import (checked_q24, collision_floor, disjoint_partition_ids,
                         exact_linear_floor, numeric_linear_residual,
                         numeric_moment_residual, refinement_gain)

BOOK_SHA = "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"
HISTORY = (1, 2, 4, 8)


def file_identity(path):
    content = path.read_bytes()
    return {"name": path.name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def history_rows(corpus, chapters, ids):
    keys, targets = {length: [] for length in HISTORY}, []
    for xs, ys in corpus.evaluation_batches(chapters, ids, batch=8, length=64):
        for row, labels in zip(xs, ys):
            values = row.tolist()
            for t, label in enumerate(labels):
                targets.append(int(label))
                for length in HISTORY:
                    prefix = values[max(0, t + 1 - length):t + 1]
                    keys[length].append(tuple([-1] * (length - len(prefix)) + prefix))
    return keys, targets


def lookup_validation(train_keys, train_y, validation_keys, validation_y):
    groups, fallback = defaultdict(Counter), defaultdict(Counter)
    for key, label in zip(train_keys, train_y):
        groups[key][label] += 1
        fallback[key[-1]][label] += 1
    alpha, classes, cache, brier, nll, correct, hits = 0.1, 256, {}, [], [], 0, 0
    for key, label in zip(validation_keys, validation_y):
        hits += key in groups
        if key not in cache:
            counts = groups.get(key, fallback.get(key[-1], Counter()))
            n = sum(counts.values())
            denominator = n + classes * alpha
            squares = (sum(v * v for v in counts.values()) + 2 * alpha * n
                       + classes * alpha * alpha) / denominator ** 2
            prediction = min(counts, key=lambda k: (-counts[k], k)) if counts else 0
            cache[key] = counts, denominator, squares, prediction
        counts, denominator, squares, prediction = cache[key]
        probability = (counts[label] + alpha) / denominator
        brier.append(1 + squares - 2 * probability)
        nll.append(-math.log(probability))
        correct += prediction == label
    n = len(validation_y)
    return {"brier": math.fsum(brier) / n, "nll_nats_per_byte": math.fsum(nll) / n,
            "accuracy": correct / n, "seen_train_context_fraction": hits / n,
            "stored_train_contexts": len(groups), "fit_targets": len(train_y),
            "validation_targets": n, "smoothing_per_class": alpha,
            "unseen_context_fallback": "train-only current-byte counts, otherwise uniform",
            "matched_hcsn_parameter_or_exposure_budget": False}


def natural_text_report(book, repo):
    parser = repo / "research/decentralized_cell_20261229/natural_text_zero_bp/frozen/research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py"
    spec = importlib.util.spec_from_file_location("frozen_natural_corpus", parser)
    corpus = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(corpus)
    chapters, manifest = corpus.load_book(book, BOOK_SHA)
    train, train_y = history_rows(corpus, chapters, corpus.SPLITS["train"])
    validation, validation_y = history_rows(corpus, chapters, corpus.SPLITS["validation"])
    partitions = disjoint_partition_ids({"fit": corpus.SPLITS["train"],
                                        "selection": corpus.SPLITS["validation"],
                                        "evaluation": corpus.SPLITS["test"]})
    rows = []
    for length in HISTORY:
        row = {"history_bytes": length,
               "train_empirical_oracle": collision_floor(train[length], train_y, 256),
               "validation_empirical_oracle": collision_floor(validation[length], validation_y, 256),
               "train_fitted_validation": lookup_validation(
                   train[length], train_y, validation[length], validation_y)}
        if length > 1:
            row["train_refinement_from_current_byte"] = refinement_gain(train[1], train[length], train_y, 256)
            row["validation_refinement_from_current_byte"] = refinement_gain(
                validation[1], validation[length], validation_y, 256)
        rows.append(row)
    return {"schema": "hepta.representation-sufficiency.natural-text.v1",
            "source": file_identity(book), "parser": file_identity(parser),
            "chapter_partition": manifest["splits"], "partition_ids": partitions,
            "history_lengths_predeclared": list(HISTORY), "chunk_reset_length": 64,
            "targets_shared_by_all_history_lengths": True, "rows": rows,
            "evaluation_test_chapters_scored": False, "automatic_candidate_selection": False,
            "production_adoption": False, "useful_work_reward": False,
            "interpretation": ["Actual public text, not generated tasks or user-agent trajectories.",
                               "Oracle floors fit labels of their own observed split.",
                               "Predictive controls fit training labels only; all four are reported, none selected.",
                               "Singleton training floors do not establish generalization.",
                               "History keys are not HCSN hidden states or its complete observable input.",
                               "Full source identity was checked; test targets were never scored.",
                               "This previously studied text supports exploration, not a new blind evaluation."]}


def npz_report(path, classes):
    with np.load(path, allow_pickle=False) as data:
        moments = ("count", "x", "xx", "xy", "counts", "minimum", "maximum")
        if all(key in data for key in moments):
            if data["counts"].size != classes:
                raise ValueError("moment label dimension differs from classes")
            return {"schema": "hepta.representation-sufficiency.moments.v1",
                    "input": file_identity(path), "data_role": "exploratory diagnostic",
                    "numeric_moments": numeric_moment_residual(*(data[key] for key in moments)),
                    "source_hidden_rows_available": False,
                    "production_adoption": False, "useful_work_reward": False}
        name = next((key for key in ("features_q24", "hidden", "features") if key in data), None)
        if name is None or "target" not in data:
            raise ValueError("NPZ requires complete moments or features and target")
        x, y = data[name], data["target"]
    if x.ndim != 2 or x.dtype.kind not in "fiu" or not np.isfinite(x).all():
        raise ValueError("invalid feature matrix")
    keys = checked_q24(x) if name == "features_q24" else [tuple(row) for row in x.tolist()]
    numeric = x.astype(np.float64) / ((1 << 24) if name == "features_q24" else 1)
    result = {"schema": "hepta.representation-sufficiency.features.v1", "input": file_identity(path),
              "feature_field": name, "exact_key_equality_no_binning": True,
              "collision": collision_floor(keys, y, classes),
              "numeric_linear": numeric_linear_residual(numeric, y, classes),
              "complete_observable_state_verified": False, "data_role": "exploratory diagnostic",
              "production_adoption": False, "useful_work_reward": False}
    if name == "features_q24" and len(x) <= 4096 and x.shape[1] <= 12:
        result["exact_linear"] = exact_linear_floor(x, y, classes)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--book", type=Path)
    source.add_argument("--npz", type=Path)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--classes", type=int, default=256)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = natural_text_report(args.book, args.repo) if args.book else npz_report(args.npz, args.classes)
    result["runtime"] = {"python": platform.python_version(), "numpy": np.__version__}
    result["diagnostic_sources"] = [file_identity(Path(__file__).with_name(name))
                                    for name in ("sufficiency.py", "run_diagnostics.py")]
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "schema": result["schema"]}))


if __name__ == "__main__":
    main()
