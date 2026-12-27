"""Recompute descriptive statistics from frozen historical Hepta results.

This runs offline with the Python standard library. It does not evaluate a
model/native kernel, construct missing row-level outcomes, or run a fresh trial.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics


HERE = Path(__file__).resolve().parent
INPUT_NAMES = {
    "lineage_E_scores.json",
    "lineage_F_scores.json",
    "lineage_capacity.json",
    "lineage_reach.json",
    "seven_live_score.json",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_sources(inputs, manifest):
    records = read(manifest)
    if len(records) != len(INPUT_NAMES) or {row["name"] for row in records} != INPUT_NAMES:
        raise ValueError("Manifest must contain exactly the five required inputs")
    for row in records:
        data = (inputs / row["name"]).read_bytes()
        git_blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if git_blob != row["git_blob"]:
            raise ValueError(f"Git blob mismatch: {row['name']}")
        if hashlib.sha256(data).hexdigest() != row["sha256"] or len(data) != row["bytes"]:
            raise ValueError(f"SHA-256 or byte count mismatch: {row['name']}")
    return len(records)


def describe_comparison(rows):
    names = sorted(rows[0]["delta"])
    if len(rows) != 2 or names != sorted(rows[1]["delta"]):
        raise ValueError("Expected paired sources from two shared starts")
    starts = []
    for i, row in enumerate(rows):
        values = list(row["delta"].values())
        mean = statistics.mean(values)
        wins = sum(value < 0 for value in values)
        ties = sum(value == 0 for value in values)
        worst = max(values)
        if not math.isclose(mean, row["mean"], rel_tol=1e-12, abs_tol=1e-15):
            raise ValueError("Stored mean disagrees with source pairs")
        if wins != row["wins"] or ties != row["ties"]:
            raise ValueError("Stored count disagrees with source pairs")
        passed = mean < 0 and wins >= 4 and worst <= 0.01
        if passed != row["passed"]:
            raise ValueError("Stored pass/fail disagrees with original rule")
        starts.append(dict(start=i, mean=mean, median=statistics.median(values),
                           wins=wins, ties=ties, losses=len(values)-wins-ties,
                           worst=worst, passed=passed))
    paired = {name: statistics.mean(row["delta"][name] for row in rows) for name in names}
    leave_one_out = {
        omitted: statistics.mean(value for name, value in paired.items() if name != omitted)
        for omitted in names
    }
    return dict(starts=starts, source_mean_over_two_correlated_starts=paired,
                pooled_source_mean=statistics.mean(paired.values()),
                pooled_source_median=statistics.median(paired.values()),
                leave_one_source_out_means=leave_one_out)


def calculate(inputs):
    comparisons = {}
    for cohort in ("E", "F"):
        for name, rows in read(inputs / f"lineage_{cohort}_scores.json")["tests"].items():
            comparisons[f"{cohort}/{name}"] = describe_comparison(rows)

    decomposition = []
    for cohort, batch in read(inputs / "lineage_capacity.json").items():
        for i, start in enumerate(batch["starts"]):
            selected = start["as_selected"]["average"]
            same = start["same_slots"]["average"]
            union = start["union"]["average"]
            if selected < same or same < union:
                raise ValueError("Nested future oracle losses out of order")
            decomposition.append(dict(
                cohort=cohort, start=i, selected_loss=selected,
                same_shortlist_sourcewise_future_oracle=same,
                union_sourcewise_future_oracle=union,
                selection_gap=selected-same, candidate_set_gap=same-union,
                total_oracle_gap=selected-union,
                selection_fraction=(selected-same)/(selected-union),
            ))

    paths = read(inputs / "lineage_reach.json")["protocol_paths"]
    if len(paths) != 25 or len({tuple(row[:2]) for row in paths}) != 25:
        raise ValueError("Expected 25 distinct two-generation paths")
    for child, grandchild, *_ in paths:
        if child.bit_count() > 1 or (child ^ grandchild).bit_count() > 1:
            raise ValueError("Path exceeds original one-bit mutation protocol")
    reach = dict(
        paths=len(paths),
        paths_with_four_signature_differences_in_both_starts_both_cohorts=sum(
            min(row[2:]) >= 4 for row in paths),
        maximum_common_source_difference_upper_bound=max(min(row[2:]) for row in paths),
        scope="recomputed directly from saved 25-row reachability artifact; not rerun native kernel or raw action generation",
    )

    live = read(inputs / "seven_live_score.json")["scores"]
    totals = {}
    for arm in ("chosen", "parent", "never", "always"):
        totals[arm] = {key: sum(dataset[arm][key] for dataset in live.values())
                       for key in ("correct", "reads", "bytes", "net")}
        if totals[arm]["net"] != 16*totals[arm]["correct"] - totals[arm]["reads"]:
            raise ValueError("Live price accounting mismatch")
    return dict(scope="retrospective diagnostics of already exposed results, not fresh confirmation",
                comparisons=comparisons, oracle_decomposition=decomposition,
                reachability_artifact_check=reach, seven_live_totals=totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=HERE / "inputs",
                        help="Directory containing the five frozen JSON inputs")
    parser.add_argument("--manifest", type=Path, default=HERE / "sources.json",
                        help="Source identity manifest")
    parser.add_argument("--output", type=Path, default=HERE / "results.json",
                        help="Output file, or existing result to verify with --check")
    parser.add_argument("--check", action="store_true",
                        help="Compare with the existing output without rewriting it")
    args = parser.parse_args()
    verified = verify_sources(args.inputs, args.manifest)
    result = calculate(args.inputs)
    if args.check:
        if result != read(args.output):
            raise ValueError("Recomputed result differs from the stored result")
    else:
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    totals = result["seven_live_totals"]
    print(json.dumps(dict(
        mode="check" if args.check else "write",
        frozen_inputs_verified=verified,
        paired_comparisons=len(result["comparisons"]),
        two_generation_paths=result["reachability_artifact_check"]["paths"],
        maximum_common_source_difference_upper_bound=result["reachability_artifact_check"]["maximum_common_source_difference_upper_bound"],
        chosen_minus_never_original_net=totals["chosen"]["net"]-totals["never"]["net"],
        result_matches_stored=True,
    ), indent=2))


if __name__ == "__main__":
    main()
