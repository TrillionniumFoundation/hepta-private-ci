"""Recompute saved-result/source identities and metric algebra; never retrain."""
import copy
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(value):
    checked, failures = 0, []

    def need(condition, name):
        nonlocal checked
        checked += 1
        if not condition:
            failures.append(name)

    need(value["completed"] is True and value["scientific_training_started"] is True, "scientific completion")
    need(value["source_unchanged_after"] is True, "source unchanged after execution")
    for name, expected in value["source_sha256"].items():
        need(digest(ROOT/name) == expected, "source bytes: "+name)
    qualification = value["qualification"]
    need(qualification["passed"] is True and len(qualification["checks"]) == 13, "qualification count")
    need(len({item["name"] for item in qualification["checks"]}) == 13, "unique qualification cases")
    for item in qualification["checks"]:
        need(item["passed"] is True, "qualification: "+item["name"])
        if "max_abs" in item:
            need(math.isfinite(item["max_abs"]) and item["max_abs"] <= item["tolerance"], "qualification tolerance")
    for name, expected in qualification["own_sources"].items():
        need(digest(HERE/name) == expected, "qualified source: "+name)
    result = value["results"]
    need(result["protocol"] == json.loads((HERE/"PROTOCOL.json").read_text()), "frozen protocol")
    expected_runs = {(seed, name) for seed in (30301, 30302) for name in
        ("direct_projected", "bp_mse_head", "bp_ce_head", "bp_ce_all")}
    need(result["completed"] is True and len(result["runs"]) == 8, "eight completed arms")
    need({(v["seed"], v["arm"]) for v in result["runs"]} == expected_runs, "run identities")
    need(result["source"]["original_sha256"] == result["protocol"]["source"]["source_sha256"], "corpus identity")
    need(result["source"]["splits"] == {"train": list(range(1, 9)), "validation": [9, 10], "test": [11, 12]}, "chapter separation")
    need(result["train_pool"]["shape"] == [512, 32] and result["train_pool"]["target_slots"] == 16384, "shared pool")
    for name, expected in result["own_source_sha256"].items():
        need(digest(HERE/name) == expected, "executed science source: "+name)

    def metrics(item, count, context):
        need(item["target_bytes"] == count, context+" target coverage")
        need(abs(item["bits_per_byte"]-item["nll_nats_per_byte"]/math.log(2)) < 1e-12, context+" bits identity")
        need(0 <= item["accuracy"] <= 1 and 0 <= item["multiclass_brier"] <= 2, context+" metric ranges")
        need(item["centered_log_probability_mse"] >= -1e-12, context+" MSE nonnegative")
        bins = item["confidence_bins"]
        need(len(bins) == 15 and sum(row["count"] for row in bins) == count, context+" bin coverage")
        ece = sum(row["count"]*abs(row["accuracy"]-row["mean_confidence"]) for row in bins)/count
        accuracy = sum(row["count"]*row["accuracy"] for row in bins)/count
        need(abs(ece-item["confidence_ece_15_bins"]) < 1e-12, context+" ECE reconstruction")
        need(abs(accuracy-item["accuracy"]) < 1e-12, context+" accuracy reconstruction")
        for index, row in enumerate(bins):
            need(row["lower"] == index/15 and row["upper"] == (index+1)/15, context+" bin edges")
            need(row["count"] >= 0 and 0 <= row["accuracy"] <= 1, context+" bin range")
            if row["count"]:
                need(row["lower"]-1e-12 <= row["mean_confidence"] <= row["upper"]+1e-12, context+" confidence membership")

    shared = {row["seed"]: row["costs"] for row in result["shared_features"]}
    for run in result["runs"]:
        context = str(run["seed"])+"/"+run["arm"]
        need(run["completed"] is True and run["train_pool_target_slots"] == 16384, context+" completion/pool")
        metrics(run["test"], 23638, context+" test")
        metrics(run["train_selected"], 16384, context+" train")
        for item in run["validation_history"]:
            metrics(item["validation"], 26149, context+" validation "+str(item["step"]))
        cost, values = run["cost"], shared[run["seed"]]
        charge = (values["train_raw_seconds"]+values["normalization_seconds"]
                  if run["arm"] == "bp_ce_all" else sum(values.values()))
        need(abs(cost["common_feature_charge_seconds"]-charge) < 1e-12, context+" feature cost")
        need(abs(cost["stand_alone_seconds"]-cost["arm_execution_seconds"]-charge) < 1e-12, context+" cost sum")
        need(all(v >= 0 for v in cost["parts"].values()) and
             sum(cost["parts"].values()) <= cost["arm_execution_seconds"]+1e-9, context+" timed parts")
        if run["arm"] == "direct_projected":
            diagnostic = run["solver_diagnostics"]
            mse = diagnostic["centered_log_probability_frobenius_residual"]**2/(16384*256)
            need(abs(mse-run["train_selected"]["centered_log_probability_mse"]) < 1e-12, context+" residual/MSE identity")
            need((diagnostic["observations"], diagnostic["features"], diagnostic["outcomes"]) == (16384, 33, 256), context+" inverse shape")
            need(diagnostic["relative_cutoff"] == 1e-6, context+" inverse cutoff")
            need(run["optimizer_target_exposures"] == 0 and run["direct_observation_rows"] == 16384, context+" direct exposures")
        else:
            need([item["step"] for item in run["validation_history"]] == [0, 50, 100, 150, 200], context+" checkpoints")
            selected = min(run["validation_history"], key=lambda v: v["validation"]["nll_nats_per_byte"])["step"]
            need(run["selected_step"] == selected, context+" validation-only selection")
            need(run["optimizer_target_exposures"] == 51200, context+" optimizer exposures")
            groups = {"embedding.weight", "head.weight"} if run["arm"] == "bp_ce_all" else {"head.weight"}
            need(set(run["first_update_gradients"]) == groups, context+" gradient groups")
            for group in groups:
                gradient = run["first_update_gradients"][group]
                need(gradient["finite"] is True and gradient["squared_l2"] > 0, context+" actual gradient")
            metrics(run["train_after_200_updates"], 16384, context+" final train")
        change = run["selected_parameter_change_squared_l2"]["embedding.weight"]
        need(change > 0 if run["arm"] == "bp_ce_all" else change == 0, context+" backbone change contract")
    for split, count in (("validation", 26149), ("test", 23638)):
        metrics(result["same_pool_bigram"][split], count, "same-pool bigram "+split)
    return dict(checked=checked, failures=failures, passed=not failures)


def main():
    raw = (HERE/"RESULTS.colab.json").read_bytes()
    report = json.loads(raw)
    review = audit(report)
    collect = json.loads((HERE/"receipts/COLLECT.json").read_text())["response"]["response"]["result"]
    assert hashlib.sha256(raw).hexdigest() == collect["artifact_manifest"]["RESULTS.json"]["sha256"]
    attestation = json.loads((HERE/"receipts/hepta-input-attestation.json").read_text())
    resources = json.loads((HERE/"receipts/hepta-process-resources.json").read_text())
    assert attestation["all_file_bytes_verified_before_child"] is True
    assert attestation["all_file_bytes_unchanged_after_child"] is True
    before = dict(attestation, all_file_bytes_unchanged_after_child=None)
    assert hashlib.sha256(json.dumps(before, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == report["input_attestation_sha256"]
    assert len(resources["affinity"]) == 1 and resources["cgroup_enforced"] is False
    assert collect["receipts"]["release"]["phase"] == "released"
    archive = json.loads((HERE/"receipts/PRIVATE_ARCHIVE_INTEGRITY.json").read_text())
    assert archive["all_passed"] is True and len(archive["checkpoints"]) == 8
    assert archive["archive_sha256"] == collect["artifact_manifest"]["PRIVATE_RESULTS.zip"]["sha256"]
    controls = []
    for name, mutate in (
        ("incorrect_bits", lambda v: v["results"]["runs"][0]["test"].__setitem__("bits_per_byte", 1.)),
        ("incorrect_ece", lambda v: v["results"]["runs"][0]["test"].__setitem__("confidence_ece_15_bins", 0.)),
        ("incorrect_selected_checkpoint", lambda v: v["results"]["runs"][1].__setitem__("selected_step", -1))):
        corrupted = copy.deepcopy(report)
        mutate(corrupted)
        rejection = audit(corrupted)
        assert not rejection["passed"]
        controls.append(dict(name=name, rejected=True, failures=rejection["failures"]))
    review.update(schema="hepta.integrated.saved-results-review.v1", negative_controls=controls,
        result_sha256=hashlib.sha256(raw).hexdigest(), input_attestation_before_after_verified=True,
        eight_private_checkpoint_hashes_verified=True, runtime_released=True,
        timing_scope="Reported stand_alone_seconds charges common features but excludes initial model construction, interpreter startup and cloud infrastructure. Whole science and driver times are separate. Fixed order/two seeds do not establish stable speed.",
        scope="Saved-result/source/identity verification only; no training or test re-evaluation.")
    destination = HERE/"SAVED_RESULT_REVIEW.json"
    if destination.exists():
        raise FileExistsError("review evidence must not be overwritten")
    destination.write_text(json.dumps(review, indent=2)+"\n")
    print(json.dumps(review, indent=2))
    if not review["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
