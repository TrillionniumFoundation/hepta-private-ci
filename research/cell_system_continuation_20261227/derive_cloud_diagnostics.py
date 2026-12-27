"""Exact post-hoc coverage/selection decomposition; never a candidate selector."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ARMS = ("G0S0", "G1S0", "G0S1", "G1S1")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cloud-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.cloud_dir
    sources = {}
    def read(task, filename):
        path = root / task / "extracted" / "runs" / (task + "_external") / filename
        data = path.read_bytes()
        sources[task + "/" + filename] = hashlib.sha256(data).hexdigest()
        return json.loads(data)
    t1 = read("t1", "scores.json")
    policies = read("t2", "policies.json")
    losses = read("t2", "candidate_C_losses_rational.json")
    comparisons = read("t2", "paired_comparisons.json")
    diagnostics = {"schema": "hepta.cell.coverage-selection-diagnostics.v1",
        "scope": "Exposed-C post-hoc diagnosis only; oracle minima are never used for fitting or selection.",
        "candidate_family_expanded": False, "sources": sources, "T1": {}, "T2": {}}
    diagnostics["T1"]["totals_without_timings"] = {
        arm: {key: value for key, value in row.items() if not key.endswith("_seconds")}
        for arm, row in t1["totals"].items()}
    diagnostics["T1"]["paired_net_differences"] = t1["paired_net_differences"]
    chosen, never = t1["totals"]["G0S0"], t1["totals"]["never"]
    correct_gain = chosen["correct"] - never["correct"]
    extra_reads = chosen["reads"] - never["reads"]
    if extra_reads <= 0:
        raise ValueError("Expected positive extra-read count for this frozen diagnostic")
    diagnostics["T1"]["chosen_vs_never_break_even_read_price"] = {
        "correct_gain": correct_gain, "extra_reads": extra_reads,
        "exclusive_price_upper_bound_before_other_costs": str(Fraction(16 * correct_gain, extra_reads)),
        "original_price": 1, "training_and_compute_included_in_bound": False}
    for cohort, data in policies.items():
        rows = []
        summaries = []
        for start in range(2):
            for arm in ARMS:
                selection_total = coverage_total = Fraction(0)
                for name, starts in sorted(data.items()):
                    policy = starts[start]
                    values = {int(key): Fraction(value) for key, value in losses[cohort][name][start].items()}
                    key = "original_shortlist" if arm.startswith("G0") else "coverage_shortlist"
                    shortlist = [-1, *policy["diagnostic"][key]]
                    chosen_index = policy["choices"][arm]
                    if chosen_index not in shortlist or not set(shortlist).issubset(values):
                        raise ValueError("Invalid chosen candidate or shortlist")
                    full_best = min(values.values())
                    shortlist_best = min(values[index] for index in shortlist)
                    selection = values[chosen_index] - shortlist_best
                    coverage = shortlist_best - full_best
                    if selection < 0 or coverage < 0 or selection + coverage != values[chosen_index] - full_best:
                        raise ValueError("Exact decomposition failed")
                    selection_total += selection
                    coverage_total += coverage
                    rows.append({"source": name, "start": start, "arm": arm,
                        "chosen": chosen_index, "selection_loss": str(selection),
                        "coverage_loss": str(coverage), "total_gap": str(selection + coverage)})
                selection_mean, coverage_mean = selection_total / len(data), coverage_total / len(data)
                gate = comparisons[cohort][arm + "_vs_G0S0"][start]
                summaries.append({"start": start, "arm": arm,
                    "selection_mean": str(selection_mean), "selection_mean_float": float(selection_mean),
                    "coverage_mean": str(coverage_mean), "coverage_mean_float": float(coverage_mean),
                    "comparison_to_G0S0": gate})
        diagnostics["T2"][cohort] = {"source_count": len(data), "rows": rows, "summary": summaries}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as output:
        output.write(json.dumps(diagnostics, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"output": str(args.out), "identities_checked": sum(len(v["rows"]) for v in diagnostics["T2"].values()),
                      "t1_price_bound": diagnostics["T1"]["chosen_vs_never_break_even_read_price"]}, indent=2))

if __name__ == "__main__":
    main()
