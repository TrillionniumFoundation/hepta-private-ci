"""Derive B-fitted label-map controls from already published confusion counts.

No checkpoint, activation, model, optimizer, or unopened split is read.
This is an exploratory diagnostic of an already-open historical evaluation.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from pathlib import Path


def checked_counts(record):
    matrix = record["confusion_true_rows_predicted_columns"]
    if len(matrix) != 7 or any(len(row) != 7 for row in matrix):
        raise ValueError("expected a 7 by 7 confusion matrix")
    if any(type(x) is not int or x < 0 for row in matrix for x in row):
        raise ValueError("nonnegative integer counts required")
    rows = [sum(row) for row in matrix]
    columns = [sum(row[j] for row in matrix) for j in range(7)]
    if rows != record["true_counts"] or columns != record["prediction_counts_valid"]:
        raise ValueError("confusion margins do not match published counts")
    if sum(matrix[j][j] for j in range(7)) != record["hits"]:
        raise ValueError("published identity hits do not match")
    return matrix


def hits(matrix, mapping):
    return sum(matrix[mapping[j]][j] for j in range(7))


def analyze(source):
    raw = source.read_bytes()
    original = json.loads(raw)["quality"]["original"]
    matrices = {name: checked_counts(original[name]) for name in ("B", "C", "F", "F_later")}
    train = matrices["B"]
    totals = [sum(row) for row in train]
    # max preserves the first (smallest) index when the score ties.
    majority = max(range(7), key=lambda label: totals[label])
    unconstrained = tuple(max(range(7), key=lambda label: train[label][j]) for j in range(7))
    best = -1
    permutation = None
    ties = 0
    for candidate in itertools.permutations(range(7)):
        value = hits(train, candidate)
        if value > best:
            best, permutation, ties = value, candidate, 1
        elif value == best:
            ties += 1
    mappings = {
        "identity": tuple(range(7)),
        "fixed_B_majority": (majority,) * 7,
        "B_best_bijection": permutation,
        "B_best_argmax_lookup": unconstrained,
    }
    scores = {}
    for split, matrix in matrices.items():
        n = sum(map(sum, matrix))
        scores[split] = {
            "n_valid_labels": n,
            "counts": {name: {"hits": hits(matrix, mapping), "accuracy": hits(matrix, mapping) / n}
                       for name, mapping in mappings.items()},
            "retrospective_argmax_only_oracle_upper_bound": {
                "hits": sum(max(matrix[label][j] for label in range(7)) for j in range(7)),
                "scope": "Uses this split's labels to bound fixed deterministic mappings of the original winner, or expected hits of randomized winner-only mappings; not each random realization, or a selected/deployable candidate",
            },
        }
    return {
        "schema": "hepta.wsp.r21.decoder-diagnostic.v1",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "source": "../r18_reproduction/reproduction_result.json",
        "scope": "Exploratory analysis of already-open historical confusion matrices; not a new independent holdout or weight edit",
        "selection": "B labeled counts only; lexicographic tie-break for permutations, smallest-label tie-break for column maps",
        "mapping_direction": "predicted class index to interpreted label index",
        "permutations_enumerated": 5040,
        "B_optimal_permutation_ties": ties,
        "mappings": {name: list(mapping) for name, mapping in mappings.items()},
        "scores": scores,
        "new_forward_passes": 0,
        "gradient_training_or_iterative_optimizer_used": False,
        "B_label_fitting_performed": True,
        "checkpoint_read_or_modified": False,
        "existing_frozen_protocol_changed": False,
        "production_eligible": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.source)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"mappings": result["mappings"], "scores": result["scores"],
                      "B_optimal_permutation_ties": result["B_optimal_permutation_ties"]}))
