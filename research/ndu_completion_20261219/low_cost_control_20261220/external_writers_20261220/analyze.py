"""Descriptive full-cohort and class summaries of fixed per-input score arrays."""
import argparse
from pathlib import Path

import numpy as np

from contract import (SEEDS, ARMS, completed, read_npz, write_npz, write_json,
                      require, finish, sha)
from frozen_generator import ROUTES


def group_summary(values, mask, policies):
    count = int(np.count_nonzero(mask))
    result = dict(sample_count=count, policies={}, paired_vs_static_T={}, classifier_reference={})
    if not count:
        return result
    for name in policies:
        result["policies"][name] = {key.split("::", 1)[1]: float(value[mask].mean())
            for key, value in values.items() if key.startswith(name + "::")}
        if name == "static_T":
            continue
        paired = {}
        for metric in ("utility", "G", "macs"):
            delta = values[name + "::" + metric][mask] - values["static_T::" + metric][mask]
            paired[metric] = dict(mean=float(delta.mean()), positive=int(np.sum(delta > 0)),
                negative=int(np.sum(delta < 0)), zero=int(np.sum(delta == 0)),
                positive_at_1e_12=int(np.sum(delta > 1e-12)),
                negative_at_1e_12=int(np.sum(delta < -1e-12)),
                zero_at_1e_12=int(np.sum(np.abs(delta) <= 1e-12)))
        result["paired_vs_static_T"][name] = paired
    result["classifier_reference"] = {key.split("::", 1)[1]: float(value[mask].mean())
        for key, value in values.items() if key.startswith("reference::")}
    return result


def analyze(args):
    source, out = Path(args.scores), Path(args.output)
    manifest = completed(source, "hepta.external-writers.scores.v1")
    scope = manifest["scope"]
    require(scope in ("exact_320_leaf_expectation", "actual_single_path"), "Unknown scoring scope")
    policies = [arm + "_greedy" for arm in ARMS]
    policies += (["static_" + (route or "STOP") for route in ROUTES]
                 if scope == "exact_320_leaf_expectation" else ["static_T"])
    by_seed = {str(seed): read_npz(source / f"{seed}.npz") for seed in SEEDS}
    first = by_seed[str(SEEDS[0])]
    n, metric_keys = len(first["id"]), set(first) - {"id", "label"}
    require(n == manifest["retained_rows"] and n > 0, "Incomplete score cohort")
    expected_choices = {**{arm: arm + "_greedy" for arm in ARMS}, "static": "static_T"}
    for seed, values in by_seed.items():
        require(manifest["selected"][seed] == expected_choices
                and set(values) - {"id", "label"} == metric_keys
                and np.array_equal(values["id"], first["id"])
                and np.array_equal(values["label"], first["label"]), "Unpaired score identities")
        require({key.split("::", 1)[0] for key in metric_keys} == set(policies) | {"reference"},
                "Missing or unexpected reported policy")
        require(all(value.shape == (n,) and np.isfinite(value).all()
                    for key, value in values.items() if key in metric_keys), "Invalid per-input metric")
    averaged = dict(id=first["id"], label=first["label"])
    averaged.update({key: np.mean(np.stack([by_seed[str(seed)][key] for seed in SEEDS]), axis=0)
                     for key in metric_keys})
    all_rows = np.ones(n, dtype=bool)
    summary = dict(scope=scope, retained_rows=n, seed_count=3, seeds={},
        aggregate=group_summary(averaged, all_rows, policies), by_label_class={},
        bootstrap_performed=False, writer_ids_available=False,
        interpretation="Descriptive retained external partition; paired input counts are not writer-population intervals",
        aggregation="Equal mean of 3 frozen model seeds at each input, then input mean; class diagnostics are conditional means")
    for seed, values in by_seed.items():
        summary["seeds"][seed] = dict(overall=group_summary(values, all_rows, policies),
            by_label_class={str(label): group_summary(values, values["label"] == label, policies)
                            for label in range(10)})
    summary["by_label_class"] = {str(label): group_summary(
        averaged, averaged["label"] == label, policies) for label in range(10)}
    differences = {name + "::" + metric: averaged[name + "::" + metric] - averaged["static_T::" + metric]
                   for name in policies if name != "static_T" for metric in ("utility", "G", "macs")}
    out.mkdir(parents=True, exist_ok=False)
    write_npz(out / "per_input_model_mean.npz", **averaged)
    write_npz(out / "paired_input_differences.npz", id=first["id"], label=first["label"], **differences)
    write_json(out / "summary.json", summary)
    finish(out, dict(schema="hepta.external-writers.analysis.v1", scope=scope,
        scores_manifest_sha256=sha(source / "manifest.json"), bootstrap_performed=False,
        primary_comparator="static_T", input_count=n, no_external_selection=True))
    print(summary["aggregate"]["paired_vs_static_T"]["confidence_greedy"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scores", "output"):
        parser.add_argument("--" + name, required=True)
    analyze(parser.parse_args())
