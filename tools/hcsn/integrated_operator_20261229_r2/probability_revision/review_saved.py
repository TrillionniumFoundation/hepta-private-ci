"""Audit saved evidence and corruption controls without fitting or rerunning models."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(report, *, check_sources=True):
    checks = []

    def require(condition, label):
        if not condition:
            raise AssertionError(label)
        checks.append(label)

    def metric(row, expected_count, label, alpha=None):
        require(row["target_bytes"] == expected_count, label+" coverage")
        for name in ("nll_nats_per_byte", "bits_per_byte", "accuracy", "multiclass_brier", "confidence_ece_15_bins"):
            require(math.isfinite(row[name]) and row[name] >= 0, label+" finite "+name)
        require(row["accuracy"] <= 1 and row["multiclass_brier"] <= 2+1e-12, label+" metric bounds")
        require(abs(row["bits_per_byte"]-row["nll_nats_per_byte"]/math.log(2)) <= 1e-12, label+" bits conversion")
        bins = row["confidence_bins"]
        require(len(bins) == 15 and sum(v["count"] for v in bins) == expected_count, label+" calibration coverage")
        ece = sum(v["count"]*abs(v["accuracy"]-v["mean_confidence"]) for v in bins)/expected_count
        accuracy = sum(v["count"]*v["accuracy"] for v in bins)/expected_count
        require(abs(ece-row["confidence_ece_15_bins"]) <= 1e-12, label+" calibration recomputation")
        require(abs(accuracy-row["accuracy"]) <= 1e-12, label+" accuracy recomputation")
        for i, value in enumerate(bins):
            require(value["count"] >= 0 and value["count"] == int(value["count"]), label+f" bin {i} integer")
            require(value["lower"] == i/15 and value["upper"] == (i+1)/15, label+f" bin {i} edges")
            if value["count"]:
                require(value["lower"]-1e-12 <= value["mean_confidence"] <= value["upper"]+1e-12,
                        label+f" bin {i} confidence")
                require(0 <= value["accuracy"] <= 1, label+f" bin {i} accuracy")
        if alpha is not None:
            require(row["minimum_probability"] >= alpha/256*(1-2e-12), label+" strict positive floor")
            require(row["maximum_probability_mass_error"] <= 1e-12, label+" probability mass")
            require(row["nll_nats_per_byte"] <= math.log(256/alpha)+1e-12, label+" finite NLL bound")
            for key in ("raw_probability_brier", "regularized_raw_objective", "mean_projection_correction_squared_l2"):
                require(math.isfinite(row[key]) and row[key] >= -1e-12, label+" raw metric "+key)
            require(row["regularized_raw_objective"] >= row["raw_probability_brier"]-1e-12, label+" nonnegative penalty")

    require(report["completed"] and report["scientific_training_started"] and report["source_unchanged_after"], "cloud completion")
    for qualification in ("qualification", "legacy_qualification_current"):
        require(report[qualification]["passed"] and all(v["passed"] for v in report[qualification]["checks"]), qualification+" original gates")
    if check_sources:
        for path, sha in report["source_sha256"].items():
            require(digest(ROOT/path) == sha, "source identity "+path)
    result = report["results"]
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    require(result["protocol"] == protocol, "frozen protocol identity")
    require(result["legacy_archive_sha256"] == protocol["legacy"]["archive_sha256"], "legacy archive identity")
    require(result["legacy_results_sha256"] == protocol["legacy"]["results_sha256"], "legacy report identity")
    legacy = json.loads((HERE.parent/"RESULTS.colab.json").read_text())["results"]
    require(result["train_pool"] == legacy["train_pool"], "frozen training pool identity")
    external = json.loads((HERE/"EXTERNAL_SOURCE.json").read_text())
    for name, value in result["external_source"].items():
        require(external[name] == value, "frozen external identity "+name)
    require(external["protocol_sha256"] == digest(HERE/"PROTOCOL.json") and external["frozen_before_fetch"], "external prospectively frozen")
    counts = dict(train=16384, validation=26149, test=23638, external=external["target_bytes"])
    require([row["seed"] for row in result["seeds"]] == protocol["legacy"]["seeds"], "two exact seeds")
    arms = set(protocol["method"]["direct_arms"]+protocol["method"]["bp_arms"]+protocol["method"]["analytic_edit_arms"])
    for seed in result["seeds"]:
        label = str(seed["seed"])
        require(seed["completed"] and len(seed["runs"]) == 6, label+" six completed endpoints")
        require({v["arm"] for v in seed["runs"]} == arms, label+" exact arms")
        grid = seed["direct_grid"]
        candidates = grid["candidates"]
        expected = [(r,a) for r in protocol["method"]["ridge_grid"] for a in protocol["method"]["smoothing_grid"]]
        require([(v["ridge"], v["alpha"]) for v in candidates] == expected, label+" full frozen grid")
        for i, value in enumerate(candidates):
            metric(value["validation"], counts["validation"], label+f" candidate {i}", value["alpha"])
            require(value["field_index"] == i//4, label+f" candidate field {i}")
        oracle = grid["amplitude_oracle"]
        require(oracle["full_retained_rank"] and oracle["centered_feature_rank"] == 32, label+" amplitude full rank")
        for split in ("train", "validation"):
            gate = oracle[split]
            require(gate["passed"] and gate["bound"] == 2e-10 and gate["max_raw_score_error"] <= gate["bound"], label+" amplitude oracle "+split)
        for row in seed["runs"]:
            arm = row["arm"]
            label_arm = label+" "+arm
            require(row["completed"] and row["seed"] == seed["seed"], label_arm+" completed")
            require(row["field_parameters"] == 8448 and row["backbone_trainable_parameters"] == 0, label_arm+" frozen backbone")
            for split, key in (("train","train_selected"),("validation","validation"),("test","test"),("external","external")):
                metric(row[key], counts[split], label_arm+" "+split, row["alpha"])
            selection = row["selection"]
            if arm.startswith("direct_") or arm.startswith("bp_"):
                criterion = "multiclass_brier" if "brier" in arm else "nll_nats_per_byte"
                index = min(range(len(candidates)), key=lambda i:candidates[i]["validation"][criterion])
                index_key = "candidate_index" if arm.startswith("direct_") else "matched_direct_candidate_index"
                require(selection[index_key] == index, label_arm+" train-validation-only selection")
                require((row["ridge"], row["alpha"]) == (candidates[index]["ridge"], candidates[index]["alpha"]), label_arm+" selected hyperparameters")
                if arm.startswith("direct_"):
                    require(row["validation"] == candidates[index]["validation"], label_arm+" direct validation identity")
                else:
                    history = selection["validation_history"]
                    require([v["step"] for v in history] == [0,50,100,150,200], label_arm+" checkpoint budget")
                    selected = min(history, key=lambda v:v["validation"][criterion])
                    require(selected["step"] == selection["selected_step"] and selected["validation"] == row["validation"], label_arm+" validation checkpoint")
                    require(selection["optimizer_target_exposures"] == 51200, label_arm+" exact update exposure")
                    grad = selection["first_update_gradient"]
                    require(grad["finite"] and grad["squared_l2"] > 0 and grad["oracle_passed"] and
                            grad["bound"] == 2e-12 and grad["independent_gradient_max_error"] <= 2e-12, label_arm+" independent objective gradient")
                    metric(row["train_after_200_updates"], counts["train"], label_arm+" final train", row["alpha"])
            else:
                edited = selection["candidates"]
                require([v["alpha"] for v in edited] == protocol["method"]["smoothing_grid"], label_arm+" edit alpha grid")
                index = min(range(len(edited)), key=lambda i:edited[i]["validation"]["nll_nats_per_byte"])
                require(selection["selected_index"] == index and row["alpha"] == edited[index]["alpha"], label_arm+" validation-only edit")
                require(selection["optimizer_target_exposures"] == 0, label_arm+" no optimizer")
                for i, candidate in enumerate(edited):
                    metric(candidate["validation"], counts["validation"], label_arm+f" candidate {i}", candidate["alpha"])
        require(len(seed["same_objective_comparison"]) == 2, label+" two paired objectives")
        for row in seed["same_objective_comparison"]:
            require(row["passed"] and row["bound"] == 1e-9 and row["direct_objective"] <= min(row["bp_selected_objective"],row["bp_final_objective"])+1e-9, label+" direct objective optimum "+row["endpoint"])
        require(len(seed["legacy_comparators"]) == 4, label+" four preserved legacy checkpoints")
        for row in seed["legacy_comparators"]:
            metric(row["test"], counts["test"], label+" legacy test "+row["arm"])
            metric(row["external"], counts["external"], label+" legacy external "+row["arm"])
            gate = row["legacy_test_reproduction"]
            require(row["completed"] and gate["passed"] and gate["bound"] == 5e-12 and max(gate["errors"].values()) <= 5e-12, label+" legacy reproduction "+row["arm"])
    for split in ("validation", "test", "external"):
        metric(result["same_pool_bigram"][split], counts[split], "bigram "+split)
    require(result["completed"], "science complete")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("review evidence may not be overwritten")
    report = json.loads(Path(args.results).read_text())
    checks = audit(report)
    negative = []
    for name in ("validation_selector", "probability_floor", "amplitude_gate", "external_identity"):
        corrupt = copy.deepcopy(report)
        seed = corrupt["results"]["seeds"][0]
        if name == "validation_selector":
            seed["runs"][0]["selection"]["candidate_index"] = -1
        elif name == "probability_floor":
            seed["runs"][0]["test"]["minimum_probability"] = 0.
        elif name == "amplitude_gate":
            seed["direct_grid"]["amplitude_oracle"]["validation"]["bound"] = 1.
        else:
            corrupt["results"]["external_source"]["raw_sha256"] = "0"*64
        try:
            audit(corrupt, check_sources=False)
        except AssertionError as exc:
            negative.append(dict(name=name, rejected=True, reason=str(exc)))
        else:
            raise AssertionError("corruption control accepted: "+name)
    result = dict(schema="hepta.probability-readout.saved-review.v1", passed=True,
        result_sha256=digest(args.results), reviewer_sha256=digest(__file__),
        check_count=len(checks), checks=checks, negative_controls=negative,
        scope="Saved-artifact consistency only; not new fitting, statistical confidence, or independent model inference.")
    output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("passed", "check_count", "negative_controls")}))


if __name__ == "__main__":
    main()
