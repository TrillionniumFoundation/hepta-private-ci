"""Descriptive post-hoc analysis of one already published frozen WSP result.

No model loading, new forward, gradient, candidate construction or selection.
This is not a new holdout experiment or a parameter-class impossibility proof.
"""
from fractions import Fraction
from hashlib import sha256
import argparse
import json
from pathlib import Path
import time

RESULT_PIN = {"bytes": 88387, "sha256": "2a00eb1251482135351e671ed418447beaa1fdc5047ae294a719d72a14be3b5d"}
FIXTURE_PIN = {"bytes": 1743, "sha256": "7111d7138eb062d58a000fc5d49e778d171d60a6c0f28f6c8e272c732e5cbc77"}
UPSTREAM_PIN = {"bytes": 17586, "sha256": "de56e3ced33252b6f2f05cb67ccdc75515f418f5b883ec1d30e642d082ea716c"}
METHODS = ("tp0_tau_0.9", "tp0_tau_0.5", "tp0plus", "same_support_bp", "tp0plus_reverse", "tp0plus_random")

def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def read(path, expected):
    raw = path.read_bytes()
    if pin(raw) != expected:
        raise ValueError("frozen source identity differs: " + str(path))
    return raw

def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "display": float(value)}

def main(args):
    began = time.perf_counter()
    source = json.loads(read(args.results, RESULT_PIN))
    fixture = json.loads(read(args.fixture, FIXTURE_PIN))
    read(args.upstream, UPSTREAM_PIN)
    if source["status"] != "completed" or source["tasks_evaluated"] != 6:
        raise ValueError("original run is not the frozen completed six-task result")
    rows = source["records"]
    if [row["id"] for row in rows] != [row["id"] for row in fixture["tasks"]]:
        raise ValueError("original task axis differs")
    details, totals = [], {}
    for row in rows:
        base = Fraction(row["base_test"]["target_margin"])
        entry = {"id": row["id"], "original_margin": fraction_record(base), "methods": {}}
        for method in METHODS:
            item = row["candidates"][method]
            margin = Fraction(item["test"]["target_margin"])
            if not item["rollback_exact"] or not item["full_checkpoint_unchanged_outside_support"]:
                raise ValueError("original rollback or support check failed")
            entry["methods"][method] = {"margin": fraction_record(margin),
                "difference_from_original": fraction_record(margin - base),
                "margin_strictly_improved": margin > base, "margin_strictly_positive": margin > 0,
                "target_top1": item["test"]["target_top1"], "selected_L2": item["stats"]["L2"]}
            if method in METHODS[:2]:
                entry["methods"][method].update(no_window=item["info"]["no_window"],
                    grid_points=len(item["info"]["grid_margins"]),
                    maximum_queried_margin=max(item["info"]["grid_margins"]),
                    all_queried_margins_negative=all(x < 0 for x in item["info"]["grid_margins"]))
        info = row["candidates"]["tp0plus"]["info"]
        entry["reader_diagnostic"] = {
            "tau": info["tau"], "positive_min": info["pos_score_min"],
            "reported_hard_negative_max": info["neg_score_hard_max"],
            "negative_fraction_above_tau": info["neg_above_tau"],
            "construction_positive_count": 1 + len(fixture["train_prefixes"]),
            "construction_negative_count": len(fixture["dev_preservation"]),
            "recorded_f64_positive_min_above_tau": info["pos_score_min"] > info["tau"],
            "recorded_f64_negative_max_below_tau": info["neg_score_hard_max"] < info["tau"],
            "before_parameter_f32_cast": True, "independent_test_reader_measurement": False,
            "no_window": info["no_window"], "grid_count": len(info["grid_pos_share"]),
            "all_grid_one_nat_positive_shares_zero": all(x == 0 for x in info["grid_pos_share"])}
        details.append(entry)
    for method in METHODS:
        selected = [row["methods"][method] for row in details]
        deltas = [Fraction(int(row["difference_from_original"]["numerator"]),
                           int(row["difference_from_original"]["denominator"])) for row in selected]
        totals[method] = {"tasks": len(selected),
            "strict_margin_improvements": sum(row["margin_strictly_improved"] for row in selected),
            "strictly_positive_margins": sum(row["margin_strictly_positive"] for row in selected),
            "target_top1": sum(row["target_top1"] for row in selected),
            "mean_margin_change": fraction_record(sum(deltas, Fraction(0)) / len(deltas)),
            "minimum_L2": min(row["selected_L2"] for row in selected),
            "maximum_L2": max(row["selected_L2"] for row in selected)}
    output = {"schema": "hepta.pythia.saved-result-diagnosis.v1", "status": "completed",
        "analysis_type": "posthoc descriptive reread of an existing frozen result",
        "source_publication": "f622f20194c13ee831f7376ad4ae4e8c430f9033",
        "input_result": RESULT_PIN, "input_fixture": FIXTURE_PIN, "upstream_baselines": UPSTREAM_PIN,
        "script": pin(Path(__file__).read_bytes()), "new_model_calls": 0, "new_backward_calls": 0,
        "new_candidate_or_selection": False, "new_holdout": False,
        "parameter_class_unreachability_proved": False,
        "reader_diagnostics_are_construction_f64_scores_before_parameter_cast": True,
        "reader_scores_do_not_prove_float32_edited_gate_or_new_data_separation": True,
        "target_metrics_are_the_already_recorded_full_model_outputs": True,
        "totals": totals, "tasks": details, "seconds_before_serialization": time.perf_counter() - began}
    raw = (json.dumps(output, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"status": output["status"], "output": pin(raw), "totals": totals,
                      "new_model_calls": 0}, sort_keys=True))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("results", "fixture", "upstream", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    main(parser.parse_args())
