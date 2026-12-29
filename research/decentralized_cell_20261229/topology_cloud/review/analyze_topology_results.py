#!/usr/bin/env python3
"""Read-only post hoc analysis of the frozen topology results; never fits models."""

import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform

import matplotlib
import numpy as np

from topology_review_outputs import render_figures, write_report

CONTEXTS = ("factor_cues", "opaque_pair_cues")
SPLITS = ("seen", "unseen")
METHODS = ("composed_sparse", "observed_route", "best_fixed",
           "pooled_head", "dense_compatible", "actual_factor_oracle")
CONTROLS = METHODS[1:5]
FROZEN_SHA = "03cf5c75d4b2c3fd936f0ab7934cd9b0aa20afc54be03f05e9966fedcbf9e05a"
BOOTSTRAP_SEED = 20261229


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-15)


def expected_costs():
    # Independent arithmetic audit of the frozen 4x4, width 4/4/2 implementation.
    # All 48 selected pooled models are the 90-parameter interaction family.
    rows = dict(
        composed_sparse=(2, 102, 10, 0), observed_route=(2, 102, 11, 0),
        best_fixed=(2, 30, 4, 0), pooled_head=(1, 90, 36, 0),
        dense_compatible=(20, 344, 116, 8), actual_factor_oracle=(2, 30, 4, 0))
    return {name: dict(cell_calls=calls, affine_macs=mac, other_scalar_units=other,
                       scalar_units=mac + other, exp_count=exp,
                       declared_cost=0.0005 * (calls + (mac + other + exp) / 100))
            for name, (calls, mac, other, exp) in rows.items()}


def validate(root):
    result = json.loads((root / "run/results.json").read_text())
    review = json.loads((root / "CLOUD_REVIEW.json").read_text())
    require(digest(root / "frozen/topology_experiment.py") == FROZEN_SHA, "frozen source hash")
    require(result["source_sha256"] == FROZEN_SHA, "result/source identity")
    for name, pin in review["source_files"].items():
        require(digest(root / "frozen" / name) == pin["sha256"], "review source pin: " + name)
    require(digest(root / "topology-evidence.zip") == review["artifact"]["sha256"], "archive pin")
    args = result["arguments"]
    require({k: args[k] for k in ("seeds", "train", "selection", "qualification", "test")} ==
            dict(seeds=24, train=2048, selection=512, qualification=8192, test=2048), "frozen sizes")
    require(result["synthetic_only"] and result["new_external_teacher_requests"] == 0
            and result["claimed_independent_users"] == 0
            and result["adopted_in_production"] is False, "scope flags")
    seeds = list(range(29122026, 29122050))
    rows, details = result["rows"], result["details"]
    expected = set(itertools.product(seeds, CONTEXTS, SPLITS, METHODS))
    keyed = {(r["seed"], r["context"], r["split"], r["method"]): r for r in rows}
    require(len(rows) == 576 and len(keyed) == 576 and set(keyed) == expected, "complete 576-row grid")
    detail = {(d["seed"], d["context"]): d for d in details}
    require(len(details) == 48 and len(detail) == 48
            and set(detail) == set(itertools.product(seeds, CONTEXTS)), "complete 48-candidate grid")
    with (root / "run/metrics.csv").open() as handle:
        csv_rows = list(csv.DictReader(handle))
    require(len(csv_rows) == 576, "CSV row count")
    csv_keys = set()
    for row in csv_rows:
        key = (int(row["seed"]), row["context"], row["split"], row["method"])
        require(key not in csv_keys, "duplicate CSV key")
        csv_keys.add(key)
        actual = keyed[key]
        for column, value in actual.items():
            if value is None:
                require(row[column] == "", "CSV null")
            elif isinstance(value, (float, int)):
                require(close(row[column], value), "CSV numeric identity: " + column)
            else:
                require(row[column] == value, "CSV string identity")
    cost = expected_costs()
    for row in rows:
        require(math.isfinite(row["mse"]) and 0 <= row["mse"] <= 4, "bounded reporting MSE")
        require(close(row["net_loss"], row["mse"] / 4 + row["declared_cost"]), "net-loss formula")
        for field, value in cost[row["method"]].items():
            require(close(row[field], value), "operation/cost accounting: " + field)
        accuracy = row["route_accuracy"]
        require((row["method"] == "composed_sparse") == (accuracy is not None), "routing statistic scope")
        if accuracy is not None:
            require(0 <= accuracy <= 1 and close(accuracy * 2048, round(accuracy * 2048)),
                    "routing accuracy has reporting denominator 2048")
    threshold = math.log(48 / 0.05)
    accepted = {}
    for context in CONTEXTS:
        accepted[context] = 0
        for seed in seeds:
            value = detail[seed, context]
            require((value["observed_nodes"], value["observed_edges"], value["compatible_paths"]) ==
                    (8, 8, 16), "topology counts")
            require(len(value["new_paths"]) == 8, "unseen path count")
            require(value["pooled_family"] == "interaction" and value["pooled_parameters"] == 90,
                    "pooled family matches audited cost")
            require(value["cell_parameters"] == 120 and value["factor_router_parameters"] == 72
                    and value["observed_router_parameters"] == 72, "parameter counts")
            dec = value["decision"]
            require(dec["samples"] == 8192 and close(dec["alpha"], 0.05 / 48), "qualification budget")
            require(close(dec["bound"], 1 + max(c["declared_cost"] for c in cost.values())), "gain bound")
            require(set(dec["final_log_evidence"]) == set(CONTROLS)
                    and set(dec["mean_normalized_gains"]) == set(CONTROLS), "all controls retained")
            first = dec["first_all_crossing"]
            require((first is not None) == dec["accepted"], "decision/prefix identity")
            if first is not None:
                require(1 <= first <= 8192, "reported first prefix range")
            final_crossed = all(x >= threshold for x in dec["final_log_evidence"].values())
            require(not final_crossed or dec["accepted"], "final crossing implies accepted")
            require(0 <= value["qualification_seen_count"] <= 8192, "qualification stratum counts")
            accepted[context] += int(dec["accepted"])
    require(accepted == review["accepted_by_context"], "cloud review acceptance counts")
    for summary in result["summary"]:
        selected = [keyed[s, summary["context"], summary["split"], summary["method"]] for s in seeds]
        require(summary["seeds"] == 24, "summary denominator")
        for field, derived in [
            ("mean_mse", np.mean([r["mse"] for r in selected])),
            ("std_mse", np.std([r["mse"] for r in selected], ddof=1)),
            ("mean_net_loss", np.mean([r["net_loss"] for r in selected])),
            ("mean_calls", np.mean([r["cell_calls"] for r in selected]))]:
            require(close(summary[field], derived), "recomputed saved summary: " + field)
    # These controls are context-independent in the frozen construction.
    for seed in seeds:
        require(detail[seed, CONTEXTS[0]]["qualification_seen_count"] ==
                detail[seed, CONTEXTS[1]]["qualification_seen_count"], "paired mixture draws")
        for split in SPLITS:
            for method in ("actual_factor_oracle", "best_fixed"):
                require(keyed[seed, CONTEXTS[0], split, method]["mse"] ==
                        keyed[seed, CONTEXTS[1], split, method]["mse"], "paired world invariant")
    pins = {}
    for relative in ("run/results.json", "run/metrics.csv", "CLOUD_REVIEW.json",
                     "frozen/topology_experiment.py", "frozen/PROTOCOL.md", "topology-evidence.zip"):
        pins[relative] = digest(root / relative)
    checks = dict(candidates=48, reporting_rows=576, paired_worlds=24,
                  csv_json_consistent=True, saved_summaries_recomputed=True,
                  operation_counts_and_costs_recomputed=True, source_pins_match=True,
                  prefix_fields_consistent=True, full_prefix_paths_available=False,
                  frozen_commit=review["frozen_commit"], input_sha256=pins,
                  acceptance=accepted, log_threshold=threshold, threshold=960.0)
    return result, review, seeds, keyed, detail, cost, checks


def describe(values, draws):
    values = np.asarray(values, dtype=float)
    means = values[draws].mean(axis=1)
    lower, upper = np.quantile(means, [0.025, 0.975])
    return dict(n_worlds=len(values), mean=float(values.mean()),
                sd=float(values.std(ddof=1)), median=float(np.median(values)),
                minimum=float(values.min()), maximum=float(values.max()),
                descriptive_bootstrap_95=[float(lower), float(upper)],
                positive_worlds=int((values > 0).sum()),
                negative_worlds=int((values < 0).sum()), zero_worlds=int((values == 0).sum()))


def analyze(root, bootstrap):
    result, review, seeds, rows, details, costs, checks = validate(root)
    # Resample entire world indices jointly across contexts/methods/splits.
    draws = np.random.default_rng(BOOTSTRAP_SEED).integers(24, size=(bootstrap, 24))
    summaries, paired, contexts = [], [], []
    for context in CONTEXTS:
        for split in SPLITS:
            for method in METHODS:
                entries = [rows[s, context, split, method] for s in seeds]
                row = dict(context=context, split=split, method=method,
                           mse=describe([x["mse"] for x in entries], draws),
                           net_loss=describe([x["net_loss"] for x in entries], draws))
                if method == "composed_sparse":
                    row["route_accuracy"] = describe([x["route_accuracy"] for x in entries], draws)
                summaries.append(row)
            for method in METHODS[1:]:
                differences = {metric: [rows[s, context, split, method][metric] -
                                        rows[s, context, split, "composed_sparse"][metric] for s in seeds]
                               for metric in ("mse", "net_loss")}
                paired.append(dict(context=context, split=split, comparator=method,
                                   definition="comparator minus composed_sparse; positive favors sparse",
                                   **{key: describe(val, draws) for key, val in differences.items()}))
    for split in SPLITS:
        for method in METHODS:
            contexts.append(dict(split=split, method=method,
                                 definition="opaque minus factor in the same world",
                                 **{metric: describe([rows[s, CONTEXTS[1], split, method][metric] -
                                                      rows[s, CONTEXTS[0], split, method][metric]
                                                      for s in seeds], draws)
                                    for metric in ("mse", "net_loss")}))
    ledger, accepted_cases = [], []
    for seed in seeds:
        for context in CONTEXTS:
            d = details[seed, context]
            decision = d["decision"]
            entry = dict(seed=seed, context=context, decision=decision,
                         qualification_seen_count=d["qualification_seen_count"],
                         reporting={split: rows[seed, context, split, "composed_sparse"]
                                    for split in SPLITS},
                         final_weakest_control=min(CONTROLS, key=decision["final_log_evidence"].get))
            ledger.append(entry)
            if context == "opaque_pair_cues" and decision["accepted"]:
                controls = []
                for control in CONTROLS:
                    cost_delta = costs[control]["declared_cost"] - costs["composed_sparse"]["declared_cost"]
                    normalized_gain = decision["mean_normalized_gains"][control]
                    net_gain = normalized_gain * decision["bound"]
                    controls.append(dict(
                        control=control, qualification_mean_normalized_gain=normalized_gain,
                        qualification_mean_net_gain=net_gain,
                        qualification_mean_mse_difference=4 * (net_gain - cost_delta),
                        declared_cost_difference=cost_delta,
                        qualification_final_log_e=decision["final_log_evidence"][control],
                        reporting_mse_differences={split: rows[seed, context, split, control]["mse"] -
                                                  rows[seed, context, split, "composed_sparse"]["mse"]
                                                  for split in SPLITS},
                        reporting_net_differences={split: rows[seed, context, split, control]["net_loss"] -
                                                  rows[seed, context, split, "composed_sparse"]["net_loss"]
                                                  for split in SPLITS},
                        reporting_equal_mixture_net_difference=sum(
                            rows[seed, context, split, control]["net_loss"] -
                            rows[seed, context, split, "composed_sparse"]["net_loss"]
                            for split in SPLITS) / 2))
                accepted_cases.append(dict(seed=seed, first_all_crossing=decision["first_all_crossing"],
                                           qualification_seen_count=d["qualification_seen_count"],
                                           unseen_sparse=rows[seed, context, "unseen", "composed_sparse"],
                                           controls=controls))
    return dict(
        schema="hepta.topology-posthoc-review.v1", date="2026-12-29",
        validation=checks, costs=costs, summaries=summaries,
        paired_method_differences=paired, paired_context_differences=contexts,
        all_candidate_decisions=ledger, accepted_opaque_cases=accepted_cases,
        statistical_scope=dict(unit="24 paired synthetic worlds, not rows or individual examples",
                               bootstrap_replicates=bootstrap, bootstrap_seed=BOOTSTRAP_SEED,
                               interval="pointwise percentile 95% world bootstrap; descriptive, post hoc",
                               multiplicity_adjusted=False, no_p_values=True,
                               qualification_alpha_changed=False, original_campaign_alpha=0.05,
                               adoption_changed=False, experimental_models_refit=False),
        original_run=dict(arguments=result["arguments"], elapsed_seconds=result["elapsed_seconds"],
                          reported_cloud_charge=review["reported_cloud_charge"],
                          charge_evidence=review["charge_evidence"], provider=review["provider"],
                          unit_tests=review["unit_tests"], release=review["release"]),
        limitations=["No per-example reporting losses or full qualification e-process paths retained here.",
                     "Intervals resample world summaries and do not separately estimate within-world sampling error.",
                     "Cell calls are algorithmic evaluations, not measured kernels, RPCs, wall time or energy.",
                     "Aggregate qualification gain cannot recover separate qualification-stratum gains.",
                     "All rejections and both contexts remain in this post hoc review."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bootstrap", type=int, default=20000)
    args = parser.parse_args()
    root, output = args.input.resolve(), args.output.resolve()
    require(args.bootstrap >= 1000, "bootstrap replicate count")
    require(output != root and all(path != output and path not in output.parents
                                    for path in (root / "run", root / "frozen")), "protect frozen inputs")
    output.mkdir(parents=True, exist_ok=True)
    result = analyze(root, args.bootstrap)
    result["analysis_environment"] = dict(python=platform.python_version(), numpy=np.__version__,
                                          matplotlib=matplotlib.__version__)
    result["analysis_source_sha256"] = {
        p.name: digest(p) for p in [Path(__file__), Path(__file__).with_name("topology_review_outputs.py")]}
    (output / "topology_analysis.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    render_figures(result, root, output)
    write_report(result, output)
    names = ["topology_analysis.json", "TOPOLOGY_RESULTS_ZH.md"] + [
        f"{name}.{extension}" for name in ("topology_unseen_mse", "topology_calls_cost", "topology_paired_differences")
        for extension in ("svg", "png")]
    manifest = {name: dict(sha256=digest(output / name), bytes=(output / name).stat().st_size)
                for name in names}
    (output / "ANALYSIS_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(dict(output=str(output), validation=result["validation"],
                          artifacts=manifest), ensure_ascii=False))


if __name__ == "__main__":
    main()
