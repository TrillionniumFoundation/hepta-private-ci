#!/usr/bin/env python3
"""Independent, read-only verification of frozen-digits run_01 artifacts.

No experiment module is imported, no generator is replayed, and no model is fit.
Only the output report is created. To review reconstructed large-file artifacts:
  python verify_frozen_digits_artifacts.py --run /path/to/run_01 --output review.json
The output must not already exist. Requires Python 3 and NumPy.
"""

import argparse
import ast
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import time
import zipfile

import numpy as np


SEEDS = (1103, 2207, 3301)
ROUTES = ("", "T", "TI", "I", "IT")
LAW = ("static_STOP", "static_T", "static_TI", "static_I", "static_IT",
       "risk_dynamic", "risk_deployed", "original_RN_dynamic", "original_RN_deployed")
ACTUAL = ("risk_dynamic", "risk_deployed", "original_RN_deployed", "eta_static")
CONTRASTS = ("risk_deployed_minus_eta_static", "risk_dynamic_minus_original_RN_dynamic",
             "risk_deployed_minus_original_RN_deployed")
STATIC_COST = np.array([5792, 8992, 13920, 10720, 13920], dtype=np.int64)
DYNAMIC_COST = STATIC_COST + np.array([200, 300, 300, 300, 300])
ETA, FEE = 2.0, 5e-6
ERRORS = {}
COUNTS = {}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text())


def check(condition, label):
    if not bool(condition):
        raise AssertionError(label)
    COUNTS[label.split(":")[0]] = COUNTS.get(label.split(":")[0], 0) + 1


def close(a, b, group, atol=1e-12):
    a, b = np.asarray(a), np.asarray(b)
    check(a.shape == b.shape, "shape:" + group)
    check(np.isfinite(a).all() and np.isfinite(b).all(), "finite:" + group)
    error = float(np.max(np.abs(a - b))) if a.size else 0.0
    ERRORS[group] = max(ERRORS.get(group, 0.0), error)
    check(error <= atol, "numeric:" + group + " error=" + str(error))


def exact(a, b, label):
    check(np.array_equal(np.asarray(a), np.asarray(b)), "exact:" + label)


def npz(source):
    with np.load(source, allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def zip_npz(archive, name):
    return npz(io.BytesIO(archive.read(name)))


def mean(values):
    values = np.ravel(values)
    return math.fsum(map(float, values)) / len(values)


def ce(moment):
    return -math.log(mean(moment)) / ETA


def check_manifest(run, base):
    manifest = load_json(run / "FILE_MANIFEST.json")
    for name, entry in manifest.items():
        data = (run / name).read_bytes()
        check(len(data) == entry["bytes"] and digest(data) == entry["sha256"], "file_identity:" + name)
    source = load_json(run / "SOURCE_MANIFEST.json")
    prereg = load_json(base / "frozen_digits_entropic/PRE_REGISTRATION.json")
    preflight = load_json(base / "theory_frozen_digits_review.json")
    check(source["source_files"] == prereg["source_files"], "source_preregistration")
    for name, expected in preflight["reviewed_source_sha256"].items():
        check(source["source_files"][name] == expected, "source_preflight:" + name)
    with zipfile.ZipFile(run / "SOURCE.zip") as z:
        check(set(z.namelist()) == set(source["source_files"]), "source_zip_members")
        for name, expected in source["source_files"].items():
            check(digest(z.read(name)) == expected, "source_zip_identity:" + name)
        module = ast.parse(z.read("experiment_io.py"))
        function = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "bootstrap_contrasts")
        names = next(n.value for n in function.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "names" for t in n.targets))
        check(ast.literal_eval(names) == CONTRASTS, "bootstrap_source_name_order")
    for name, key in (("SOURCE.zip", "source_zip_sha256"), ("RESTORED_INPUTS.zip", "restored_inputs_zip_sha256")):
        check(digest((run / name).read_bytes()) == source[key], "archive_identity:" + name)
    execution = load_json(run / "EXECUTION.json")
    check(execution["complete"] and execution["returncode"] == 0 and not execution["timed_out"], "execution_complete")
    check(execution["wall_seconds"] < execution["wall_limit_seconds"], "execution_bounded")
    check(execution["backend"] == "local CPU fallback, not Colab/Kaggle", "execution_backend")
    return source, manifest, execution


def check_inputs(run, source):
    z = zipfile.ZipFile(run / "RESTORED_INPUTS.zip")
    receipt_bytes = z.read("RESTORE_RECEIPT.json")
    check(digest(receipt_bytes) == source["restore_receipt_sha256"], "restore_receipt_identity")
    receipt = json.loads(receipt_bytes)
    check(receipt["archive_sha256"] == source["original_archive_sha256"], "original_archive_binding")
    check(set(z.namelist()) == set(receipt["members"]) | {"RESTORE_RECEIPT.json"}, "restored_member_set")
    for name, expected in receipt["members"].items():
        data = z.read(name)
        check(len(data) == expected["bytes"] and digest(data) == expected["sha256"], "restored_member_identity:" + name)
    train = zip_npz(z, "old_bundle/data/train.npz")
    validation = zip_npz(z, "old_bundle/data/validation_inputs.npz")
    test = zip_npz(z, "old_bundle/data/test_inputs.npz")
    target = zip_npz(z, "old_bundle/data/test_targets.npz")
    exact(test["id"], target["id"], "test_target_ids")
    confirmation = zip_npz(z, "confirmation_inputs.npz")
    check((len(train["id"]), len(validation["id"]), len(test["id"]), len(confirmation["label"]))
          == (1078, 359, 360, 3823), "dataset_sizes")
    sets = [set(x["id"].tolist()) for x in (train, validation, test)]
    check(all(not sets[i] & sets[j] for i in range(3) for j in range(i)), "train_val_test_disjoint")
    check(len(set.union(*sets)) == 1797, "original_data_union")
    seal = load_json(run / "SELECTION_SEAL.json")
    exact(seal["original_train_ids"], train["id"], "seal_train_order")
    exact(seal["original_validation_ids"], validation["id"], "seal_validation_order")
    child, root = set(seal["child_ids"]), set(seal["root_ids"])
    check(len(child) == len(root) == 539 and not child & root and child | root == sets[0], "critic_split")
    check(seal["test_arrays_loaded"] is False and seal["confirmation_arrays_loaded"] is False, "seal_self_reported_order")
    datasets = {"historical_test360": {"id": test["id"], "target": target["target"], "label": target["label"], "code": 1},
                "historical_confirmation3823": {"id": confirmation["official_tra_row_id"],
                    "target": confirmation["clean_target"], "label": confirmation["label"], "code": 2}}
    for name, data in datasets.items():
        check(len(np.unique(data["id"])) == len(data["id"]), "dataset_unique_ids:" + name)
    return z, receipt, seal, datasets


def check_selection(run, archive, seal):
    for name, key in (("selected_policies.json", "selected_policies_sha256"),
                      ("validation_menu.json", "validation_menu_sha256"),
                      ("all_candidate_coefficients.npz", "candidate_coefficients_sha256"),
                      ("SOURCE_MANIFEST.json", "source_manifest_sha256")):
        check(digest((run / name).read_bytes()) == seal[key], "selection_seal_identity:" + name)
    selected = load_json(run / "selected_policies.json")
    menu = load_json(run / "validation_menu.json")
    old = json.loads(archive.read("v2_selection/policies.json"))
    coefficients = npz(run / "all_candidate_coefficients.npz")
    check(len(coefficients) == 162, "candidate_array_count")
    report = {}
    for seed in SEEDS:
        key = str(seed)
        s, m = selected[key], menu[key]
        expected_sha = digest(archive.read("old_bundle/run/training/seed_" + key + "/joint.npz"))
        check(s["checkpoint_sha256"] == old[key]["checkpoint_sha256"] == expected_sha, "checkpoint_binding:" + key)
        check(s["original_RN_policy"] == old[key]["policies"]["100"], "old_policy_binding:" + key)
        check(s["original_RN_deployed_dynamic"] == old[key]["fallback_dynamic"], "old_deployment_boolean:" + key)
        check(s["original_RN_static_route"] == old[key]["static_route"], "old_static_route:" + key)
        candidates = m["candidates"]
        check(len(candidates) == 9, "candidate_count:" + key)
        for index, (ridge, margin) in enumerate((r, a) for r in (1e-4, .01, 1.) for a in (0., .005, .02)):
            candidate = candidates[index]
            check((candidate["index"], candidate["ridge"], candidate["margin"]) == (index, ridge, margin), "candidate_order:" + key)
            for head, width in (("root", 2), ("after_t", 1), ("after_i", 1)):
                for coefficient, shape in (("weight", (10, 100, width)), ("bias", (10, width))):
                    value = coefficients[f"seed{seed}_candidate{index}_{head}_{coefficient}"]
                    check(value.shape == shape and value.dtype == np.float64 and np.isfinite(value).all(), "candidate_shape_finite:" + key)
        index = max(range(9), key=lambda i: candidates[i]["validation"]["global_ce"])
        route = max(ROUTES, key=lambda r: m["static_routes"][r]["global_ce"])
        deployed = candidates[index]["validation"]["global_ce"] > m["static_routes"][route]["global_ce"] + 1e-12
        check(index == m["selected_candidate_index"] == s["selected_candidate_index"], "validation_argmax:" + key)
        check(route == m["eta_static_route"] == s["eta_static_route"], "validation_static_argmax:" + key)
        check(deployed == m["risk_deployed_dynamic"] == s["risk_deployed_dynamic"], "validation_deployment_rule:" + key)
        policy = s["policy"]
        check(policy["width"] == 100 and policy["eta"] == ETA, "selected_policy_profile:" + key)
        check(policy["ridge"] == candidates[index]["ridge"] and policy["margin"] == candidates[index]["margin"], "selected_hyperparameters:" + key)
        for head in ("root", "after_t", "after_i"):
            for coefficient in ("weight", "bias"):
                exact(policy[head][coefficient], coefficients[f"seed{seed}_candidate{index}_{head}_{coefficient}"], "selected_coefficients:" + key)
        report[key] = {"candidate_index": index, "ridge": policy["ridge"], "margin": policy["margin"],
                       "eta_static_route": route, "risk_deployed_dynamic": deployed,
                       "original_RN_deployed_dynamic": s["original_RN_deployed_dynamic"]}
    return selected, report


def verify_law(data, identifiers, summary, selection):
    n = len(identifiers)
    exact(data["id"], identifiers, "law_id_order")
    for key in ("moment", "conditional_ce", "utility", "quality", "macs"):
        check(data[key].shape == (9, n) and data[key].dtype == np.float64 and np.isfinite(data[key]).all(), "law_array:" + key)
    mass = data["route_mass"]
    check(mass.shape == (9, n, 5) and np.isfinite(mass).all(), "law_mass_shape")
    check(np.min(mass) >= 0 and np.max(mass) <= 1 + 1e-12, "law_mass_bounds")
    close(mass.sum(-1), np.ones((9, n)), "law_mass_sum")
    check(np.min(data["moment"]) > 0, "law_moment_positive")
    close(-np.log(data["moment"]) / ETA, data["conditional_ce"], "law_moment_ce")
    close(data["quality"] - FEE * data["macs"], data["utility"], "law_utility_fee")
    check(np.all(data["conditional_ce"] <= data["utility"] + 1e-12), "conditional_Jensen")
    dynamic = [False] * 5 + [True, selection["risk_deployed_dynamic"], True, selection["original_RN_deployed_dynamic"]]
    metrics = {}
    for i, name in enumerate(LAW):
        close(mass[i] @ (DYNAMIC_COST if dynamic[i] else STATIC_COST), data["macs"][i], "law_route_MAC", atol=1e-8)
        if i < 5:
            close(mass[i, :, i], np.ones(n), "static_route_mass")
        c, m = ce(data["moment"][i]), summary[name]
        check(c <= mean(data["conditional_ce"][i]) + 1e-12, "global_Jensen")
        metrics[name] = {"global_ce": c, "mean_conditional_ce": mean(data["conditional_ce"][i]),
                         "mean_net_utility": mean(data["utility"][i]), "mean_quality": mean(data["quality"][i]),
                         "mean_macs": mean(data["macs"][i])}
        for field, value in metrics[name].items():
            close(value, m[field], "law_summary_" + field, atol=1e-8 if field == "mean_macs" else 1e-12)
        for j, route in enumerate(ROUTES):
            close(mean(mass[i, :, j]), m["route_mass"][route], "law_summary_route_mass")
    deployed = 5 if selection["risk_deployed_dynamic"] else ROUTES.index(selection["eta_static_route"])
    old = 7 if selection["original_RN_deployed_dynamic"] else ROUTES.index(selection["original_RN_static_route"])
    for key in data.keys() - {"id"}:
        exact(data[key][6], data[key][deployed], "law_deployed_alias:" + key)
        exact(data[key][8], data[key][old], "law_old_alias:" + key)
    return metrics


def verify_actual(data, inputs, summary, selection):
    n = len(inputs["id"])
    exact(data["id"], inputs["id"], "actual_id_order")
    extra = {"image": (64,), "trace_token": (2,), "trace_action": (2,), "trace_spent_before": (2,),
             "trace_controller_macs": (2,), "trace_scores": (2, 2), "trace_score_count": (2,)}
    for key, value in data.items():
        if key != "id":
            check(value.shape == (4, n) + extra.get(key, ()) and np.isfinite(value).all(), "actual_array:" + key)
    check(data["image"].dtype == np.float32 and ((data["image"] >= 0) & (data["image"] <= 1)).all(), "actual_pixel_profile")
    check(((data["token"] >= 0) & (data["token"] < 10)).all(), "actual_token_bounds")
    check(((data["route"] >= 0) & (data["route"] < 5)).all(), "actual_route_bounds")
    target = inputs["target"].astype(np.float64)
    weights = 1 + 3 * target
    mse = np.sum(weights[None] * (data["image"].astype(np.float64) - target[None]) ** 2, axis=-1) / weights.sum(-1)[None]
    quality = (data["token"] == inputs["label"][None]) * (1 - mse)
    close(quality, data["quality"], "actual_pixel_quality")
    close(quality - FEE * data["macs"], data["utility"], "actual_utility_fee")
    dynamic = (True, selection["risk_deployed_dynamic"], selection["original_RN_deployed_dynamic"], False)
    root_actions = np.array([0, 1, 1, 2, 2])
    child_actions = np.array([-1, 0, 2, 0, 1])
    for i, name in enumerate(ACTUAL):
        route = data["route"][i]
        nonempty = route != 0
        exact(data["macs"][i], (DYNAMIC_COST if dynamic[i] else STATIC_COST)[route], "actual_route_MAC")
        exact(data["forced_stop"][i], np.isin(route, (2, 4)), "actual_forced_stop_meaning")
        exact(data["trace_length"][i], 1 + nonempty.astype(int), "actual_trace_length")
        exact(data["trace_action"][i, :, 0], root_actions[route], "actual_root_action")
        exact(data["trace_action"][i, :, 1], child_actions[route], "actual_child_action")
        exact(data["trace_spent_before"][i, :, 0], np.full(n, 5792), "actual_root_spent")
        before_child = (5792 + (200 if dynamic[i] else 0) + np.where(np.isin(route, (1, 2)), 3200, 4928)) * nonempty
        exact(data["trace_spent_before"][i, :, 1], before_child, "actual_child_spent")
        controller = np.column_stack((np.full(n, 200 if dynamic[i] else 0), nonempty * (100 if dynamic[i] else 0)))
        exact(data["trace_controller_macs"][i], controller, "actual_controller_fee")
        exact(data["trace_score_count"][i], controller // 100, "actual_score_count")
        exact(data["trace_token"][i, ~nonempty, 1], np.full(np.sum(~nonempty), -1), "actual_missing_trace_token")
        close(data["trace_scores"][i, ~nonempty, 1], np.zeros((np.sum(~nonempty), 2)), "actual_missing_trace_scores")
        close(data["trace_scores"][i, nonempty, 1, 1], np.zeros(np.sum(nonempty)), "actual_unused_child_score")
        initial_unchanged = np.isin(route, (0, 3))
        exact(data["token"][i, initial_unchanged], data["trace_token"][i, initial_unchanged, 0], "actual_nontext_token")
        first_text = np.isin(route, (1, 2))
        exact(data["token"][i, first_text], data["trace_token"][i, first_text, 1], "actual_posttext_token")
        first_image = np.isin(route, (3, 4))
        exact(data["trace_token"][i, first_image, 0], data["trace_token"][i, first_image, 1], "actual_postimage_token")
        if dynamic[i]:
            policy = selection["original_RN_policy"] if i == 2 else selection["policy"]
            scores = data["trace_scores"][i, :, 0]
            chosen = np.argmax(scores, axis=-1)
            action = np.where(scores[np.arange(n), chosen] > policy["margin"], chosen + 1, 0)
            exact(action, data["trace_action"][i, :, 0], "actual_root_score_decision")
            continuation = data["trace_scores"][i, :, 1, 0] > policy["margin"]
            action = np.where(continuation, np.where(first_text, 2, 1), 0)
            exact(action[nonempty], data["trace_action"][i, nonempty, 1], "actual_child_score_decision")
        else:
            close(data["trace_scores"][i], np.zeros((n, 2, 2)), "static_scores_absent")
            fixed = selection["original_RN_static_route"] if i == 2 else selection["eta_static_route"]
            exact(route, np.full(n, ROUTES.index(fixed)), "actual_static_schedule")
        for field, value in (("mean_quality", mean(quality[i])), ("mean_utility", mean(data["utility"][i])),
                             ("mean_macs", mean(data["macs"][i]))):
            close(value, summary[name][field], "actual_summary_" + field)
    for i in range(1, 4):
        exact(data["trace_token"][0, :, 0], data["trace_token"][i, :, 0], "actual_paired_initial_token")
    alias = 0 if selection["risk_deployed_dynamic"] else 3
    for key in data.keys() - {"id"}:
        exact(data[key][1], data[key][alias], "actual_deployment_alias:" + key)
    check(int(data["macs"].max()) <= 18000, "actual_hard_budget")
    return int(data["token"].size), int(data["macs"].sum()), int(data["macs"].max())


def verify_bootstrap(run, name, data, selections, moments, recorded):
    """Recompute through row multiplicity dot products, not indexed-row means."""
    n, code = len(data["id"]), data["code"]
    static = [ROUTES.index(selections[str(seed)]["eta_static_route"]) for seed in SEEDS]
    pairs = ((6, static), (5, [7] * 3), (6, [8] * 3))
    exact_ce = np.array([[ce(moment) for moment in seed] for seed in moments])
    rng = np.random.default_rng(np.random.SeedSequence([2026122604, code]))
    values = np.empty((1000, 3))
    flat = moments.reshape(27, n)
    for draw in range(1000):
        frequencies = np.bincount(rng.integers(n, size=n), minlength=n)
        sampled_ce = -np.log((flat @ frequencies / n).reshape(3, 9)) / ETA
        for column, (left, right) in enumerate(pairs):
            values[draw, column] = mean(sampled_ce[:, left] - sampled_ce[np.arange(3), right])
    saved = npz(run / (name + "_bootstrap.npz"))["paired_row_contrasts"]
    close(values, saved, "bootstrap_all_draws_columns", atol=5e-13)
    report = {}
    for column, (label, (left, right)) in enumerate(zip(CONTRASTS, pairs)):
        per_seed = exact_ce[:, left] - exact_ce[np.arange(3), right]
        ci = np.quantile(values[:, column], [.025, .975])
        entry = recorded[label]
        close(per_seed, entry["per_fixed_seed"], "contrast_per_seed")
        close(mean(per_seed), entry["mean_fixed_seed_contrast"], "contrast_mean")
        close(ci, entry["paired_row_bootstrap_percentile95"], "contrast_percentiles", atol=5e-13)
        report[label] = {"per_fixed_seed": per_seed.tolist(), "mean_fixed_seed_contrast": mean(per_seed),
                         "paired_row_bootstrap_percentile95": ci.tolist()}
    return report


def main():
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=base / "frozen_digits_entropic/run_01")
    parser.add_argument("--output", type=Path, default=base / "theory_frozen_digits_result_review.json")
    args = parser.parse_args()
    check(not args.output.exists(), "output_must_be_new")
    started = time.perf_counter()
    source, file_manifest, execution = check_manifest(args.run, base)
    archive, receipt, seal, datasets = check_inputs(args.run, source)
    selections, selection_report = check_selection(args.run, archive, seal)
    axes = load_json(args.run / "ARRAY_AXES.json")
    check(tuple(axes["law"]["strategies"]) == LAW and tuple(axes["law"]["routes"]) == ROUTES, "law_axis_metadata")
    check(tuple(axes["actual"]["strategies"]) == ACTUAL and tuple(axes["actual"]["routes"]) == ROUTES, "actual_axis_metadata")
    check(tuple(axes["bootstrap"]["contrast_order"]) == CONTRASTS, "bootstrap_axis_metadata")
    summary = load_json(args.run / "SUMMARY.json")
    check(summary["complete"] and summary["eta"] == ETA and summary["generator_updated"] is False, "summary_scope")
    total_count, total_macs, maximum_macs = 0, 0, 0
    results = {}
    for name, data in datasets.items():
        report = load_json(args.run / (name + "_summary.json"))
        check(report["historical_reanalysis"] and report["rows"] == len(data["id"]), "historical_scope:" + name)
        moments, metrics = [], {}
        count, macs, max_macs = 0, 0, 0
        for seed in SEEDS:
            seed_report = report["seeds"][str(seed)]
            law = npz(args.run / f"{name}_seed{seed}_law.npz")
            metrics[str(seed)] = verify_law(law, data["id"], seed_report["exact"], selections[str(seed)])
            moments.append(law["moment"])
            actual = npz(args.run / f"{name}_seed{seed}_actual.npz")
            c, m, maximum = verify_actual(actual, data, seed_report["actual"], selections[str(seed)])
            check(c == seed_report["actual_rollout_count"] and m == seed_report["actual_rollout_model_macs"], "seed_execution_totals")
            count, macs, max_macs = count + c, macs + m, max(max_macs, maximum)
        contrasts = verify_bootstrap(args.run, name, data, selections, np.stack(moments), report["contrasts"])
        check(report["contrasts"] == summary["test" if data["code"] == 1 else "confirmation"], "top_level_contrasts")
        check((count, macs, max_macs) == (report["actual_rollouts"], report["actual_rollout_model_macs"], report["maximum_actual_path_macs"]), "dataset_execution_totals")
        tradeoff = {}
        for metric in ("global_ce", "mean_quality", "mean_net_utility", "mean_macs"):
            tradeoff[metric] = {strategy: mean([metrics[str(seed)][strategy][metric] for seed in SEEDS])
                               for strategy in ("static_T", "risk_deployed", "original_RN_deployed")}
        results[name] = {"rows": len(data["id"]), "actual_count": count, "actual_MACs": macs,
                         "maximum_actual_path_MACs": max_macs, "contrasts": contrasts,
                         "fixed_seed_means": tradeoff}
        total_count, total_macs, maximum_macs = total_count + count, total_macs + macs, max(maximum_macs, max_macs)
    qualification = load_json(args.run / "qualification.json")
    forced, qmacs, maxdiff, static_forced = 0, 0, 0., 0
    for seed, groups in qualification.items():
        check(set(groups) == {"all_static", "original_RN_policy", "selected_risk_policy"}, "qualification_groups:" + seed)
        for group, value in groups.items():
            exact([r["original_train_id"] for r in value["rows"]], [0, 874, 1796], "qualification_predeclared_rows")
            for row in value["rows"]:
                check(row["pixel_and_sampling_pmf_equality"] == "bitwise exact", "qualification_equality_receipt")
                check(row["max_moment_absolute_difference"] < 1e-12, "qualification_moment_receipt")
                forced += row["forced_rollouts"]
                qmacs += row["executed_model_macs"]
                maxdiff = max(maxdiff, row["max_moment_absolute_difference"])
                if group == "all_static":
                    check(row["forced_rollouts"] == 320, "static_qualification_leaf_count")
                    static_forced += row["forced_rollouts"]
    check((forced, qmacs, maxdiff) == (summary["qualification_forced_rollouts"], summary["qualification_executed_model_macs"], summary["qualification_max_moment_difference"]), "qualification_totals")
    check(total_count == summary["actual_rollouts"] == 50196, "all_actual_count")
    check(total_macs == summary["actual_rollout_model_macs"], "all_actual_MACs")
    report = {"schema": "hepta.ndu.frozen-digits-independent-artifact-review.v1", "verdict": "PASS",
              "checker_sha256": digest(Path(__file__).read_bytes()),
              "preflight_review_sha256": digest((base / "theory_frozen_digits_review.json").read_bytes()),
              "run_file_manifest_sha256": digest((args.run / "FILE_MANIFEST.json").read_bytes()),
              "source_manifest_sha256": digest((args.run / "SOURCE_MANIFEST.json").read_bytes()),
              "source_hashes_match_preregistration_and_preflight": True,
              "verified_output_files": len(file_manifest), "verified_restored_members": len(receipt["members"]),
              "selection": selection_report, "results": results,
              "actual_rollouts": total_count, "actual_MACs": total_macs, "maximum_path_MACs": maximum_macs,
              "qualification_receipts": {"forced_rollouts": forced, "static_forced_rollouts": static_forced,
                  "model_MACs": qmacs, "max_moment_absolute_difference": maxdiff,
                  "scope": "Receipts/source reviewed; no independent generator rerun. Three fixed train rows per checkpoint, not universal equality proof."},
              "bootstrap": {"independent_draws_recomputed": 2000, "row_coupling": "same row multiplicities for every seed and strategy",
                  "contrast_order": list(CONTRASTS), "order_metadata_matches_source_and_NPZ": True,
                  "secondary_columns_identical_this_run": "All risk and RN deployments are dynamic; source order distinguishes the identical secondary columns.",
                  "sort_keys_effect": "JSON object key order changes; NPZ column order and ARRAY_AXES list do not."},
              "absolute_error_maxima": ERRORS, "check_counts": COUNTS,
              "limitations": [
                  "The verifier reads saved laws and outputs. It does not independently regenerate every law moment from every model leaf.",
                  "Selected coefficients match the saved candidate arrays; trace actions match recorded scores. Scores are not recomputed from latent features here.",
                  "Source/seal identity and reviewed program order support within-run train/validation separation, not proof of absence of earlier unrecorded exploration.",
                  "The output execution function receives no targets. The encompassing offline process has already computed target-dependent law rewards.",
                  "Historical image-row bootstrap is descriptive; it does not establish fresh-holdout, writer-cluster, retraining, or population uncertainty.",
                  "Child/root train halves separate critic fitting; the frozen generator was trained on both halves.",
                  "Digit-token plus 64-pixel frozen-generator control; no raw-language/audio/video training or global-optimality result.",
                  "New risk heads lose to the original RN dynamic controller on both historical populations; this negative result is retained."],
              "issues_found": [], "execution_receipt": execution,
              "verifier_runtime": {"wall_seconds": time.perf_counter() - started, "python": platform.python_version(), "numpy": np.__version__}}
    archive.close()
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"verdict": report["verdict"], "output": args.output.name,
                      "checker_sha256": report["checker_sha256"], "actual_rollouts": total_count,
                      "bootstrap_max_abs_error": ERRORS["bootstrap_all_draws_columns"],
                      "results": {k: v["contrasts"] for k, v in results.items()}}, indent=2))


if __name__ == "__main__":
    main()
