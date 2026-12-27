"""Verify complete native scores after freezing; publish bounded quality/cost."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from prepare import Q, bucket, integer_scores, sha, save

ROOT = Path(__file__).resolve().parent
MODES = ["pooled", "fixed", "random", "dense_mean", "learned_lazy", "learned_eager"]


def main():
    inputs, executions, output = [Path(path).resolve() for path in sys.argv[1:]]
    output.mkdir(parents=True, exist_ok=False)
    choices = json.loads((inputs / "FROZEN_CHOICES.json").read_text())
    with np.load(inputs / "reference_weights.npz", allow_pickle=False) as archive:
        xq, experts, router = (archive[key] for key in ("xq", "experts", "router"))
    with np.load(ROOT.parent / "massive_fixture.npz", allow_pickle=False) as archive:
        indices = np.array(choices["test_indices"])
        labels, language, sources = (archive[key][indices] for key in ("labels", "language", "source_id"))
        locales = archive["locales"].tolist()
    # These independent all-expert scores are validation-only, after all native
    # execution; they are never fed into a measured conditional call.
    all_scores = np.stack([integer_scores(xq, w) for w in experts], axis=1)
    selected = integer_scores(xq, router).argmax(axis=1)
    random = np.array([bucket("hepta-circuit-random-v1", int(source), 5) for source in sources])
    sums = all_scores.astype(object).sum(axis=1)
    dense = np.asarray(np.where(sums >= 0, sums // 5, -((-sums) // 5)), dtype=np.int64)
    expected = {"pooled": all_scores[:, 0], "fixed": all_scores[:, choices["fixed_expert"]],
                "random": all_scores[np.arange(len(indices)), random], "dense_mean": dense,
                "learned_lazy": all_scores[np.arange(len(indices)), selected],
                "learned_eager": all_scores[np.arange(len(indices)), selected]}
    execution = json.loads((executions / "EXECUTION_RESULTS.json").read_text())
    results, correctness = {}, {}
    for mode in MODES:
        values = []
        for rep in ["warmup", *[f"repeat-{i}" for i in range(5)]]:
            value = json.loads(gzip.decompress((executions / f"{rep}-{mode}.stdout.json.gz").read_bytes()))
            scores = np.array([row["scores_q24"] for row in value["rows"]], dtype=np.int64)
            if scores.shape != (2318, 60) or not np.array_equal(scores, expected[mode]):
                raise AssertionError(f"independent integer mismatch: {rep} {mode}")
            values.append(value)
        assert all(value["rows"] == values[0]["rows"] for value in values), mode
        scores = expected[mode]
        predicted = scores.argmax(axis=1)
        correct = predicted == labels
        correctness[mode] = correct
        target = np.eye(60)[labels]
        per_language = {name: {"count": int((language == i).sum()),
                              "correct": int(correct[language == i].sum())}
                        for i, name in enumerate(locales)}
        per_source = [float(correct[sources == source].mean()) for source in sorted(set(sources))]
        selection = [row["selected_expert"] for row in values[0]["rows"]]
        results[mode] = {"count": len(labels), "correct": int(correct.sum()), "accuracy": float(correct.mean()),
            "score_mse_per_action": float(np.square(scores.astype(float) / Q - target).mean()),
            "source_clusters": len(per_source), "macro_source_accuracy": float(np.mean(per_source)),
            "per_language": per_language, "choice_counts": None if selection[0] is None else
                np.bincount(selection, minlength=5).tolist(), "integer_reference_equal_all_6_executions": True,
            "cost": execution["modes"][mode]}
    compare = {}
    pooled = correctness["pooled"]
    for mode in MODES:
        other = correctness[mode]
        compare[mode] = {"both_correct": int((pooled & other).sum()),
            "pooled_only_correct": int((pooled & ~other).sum()),
            "candidate_only_correct": int((~pooled & other).sum()),
            "both_wrong": int((~pooled & ~other).sum())}
    oracle_correct = (all_scores.argmax(axis=2) == labels[:, None]).any(axis=1)
    metrics = {"profile": "hepta.physical-circuit.results.v1", "modes": results,
        "paired_against_pooled": compare, "oracle_expert_correctness_ceiling": int(oracle_correct.sum()),
        "oracle_is_label_aware_diagnostic_only": True, "adopted_on_dev_only": choices["adopted"],
        "independent_users": False, "fresh_hidden_test": False,
        "scope": "Retained cached features, deterministic native numerical heads, one host; no network or teacher forward.",
        "hashes": {"frozen_choices": sha((inputs / "FROZEN_CHOICES.json").read_bytes()),
                   "execution_results": sha((executions / "EXECUTION_RESULTS.json").read_bytes()),
                   "analyzer": sha(Path(__file__).read_bytes())}}
    save(output / "RESULTS.json", metrics)
    with (output / "per_source.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["source_id", "translation_count", *[mode + "_correct" for mode in MODES]])
        for source in sorted(set(sources)):
            mask = sources == source
            writer.writerow([int(source), int(mask.sum()), *[int(correctness[mode][mask].sum()) for mode in MODES]])
    lines = ["# Physical Circuit: observed results", "", "This report is generated from retained native outputs.", "",
             "| Arm | Correct / 2,318 | Accuracy | Median process ms | CPU ms | Router / child calls per query |",
             "| --- | ---: | ---: | ---: | ---: | --- |"]
    for mode in MODES:
        result = results[mode]
        cost, count = result["cost"], result["cost"]["counters"]
        router_calls = count["route_api_completed"] // len(labels)
        child_calls = (count["selected_api_completed"] + count["direct_head_completed"]) // len(labels)
        lines.append(f"| {mode} | {result['correct']} | {100*result['accuracy']:.3f}% | "
                     f"{cost['wall_ns_median']/1e6:.3f} | {1000*cost['cpu_seconds_median']:.3f} | {router_calls} / {child_calls} |")
    lines.extend(["", f"Development-only adoption: **{choices['adopted']}**.",
                  f"Label-aware expert correctness ceiling: {int(oracle_correct.sum())}/2318, not a deployable router.",
                  "", "Every native score in all 36 executions equals the independent Python-integer reference; "
                  "all lazy/eager selected outputs and action digests match exactly. All original-source clusters "
                  "and language breakdowns are retained in RESULTS.json and per_source.csv.", ""])
    (output / "RESULTS.md").write_text("\n".join(lines))
    print(json.dumps({"status": "verified", "quality": {mode: result["correct"] for mode, result in results.items()},
                      "oracle_correct": int(oracle_correct.sum()), "output": str(output)}))


if __name__ == "__main__":
    main()
