"""Train/validation-only fitting, fixed candidate selection, and pre-evaluation seal."""

import gc
import json
import time

import numpy as np

import canonical_generator as canonical
from experiment_io import SEEDS
from experiment_io import prepare_policy
from experiment_io import sha256
from experiment_io import summary_metrics
from experiment_io import write_json
from moment_critic import fit_candidates
from qualification import qualify_rows


def subset(data, ids):
    position = {int(identity): index for index, identity in enumerate(data["id"])}
    if len(position) != len(data["id"]):
        raise ValueError("Duplicate training identity")
    indices = np.asarray([position[int(identity)] for identity in ids])
    return {name: value[indices] for name, value in data.items()}


def fit_and_select(model, helper, weights_by_seed, inputs, output, train, validation):
    split = json.loads((inputs / "v2_selection/training_split.json").read_text())
    if sha256(inputs / "old_bundle/data/train.npz") != split["train_sha256"]:
        raise ValueError("Original training split binding changed")
    child_ids, root_ids = set(split["child_ids"]), set(split["root_ids"])
    if len(child_ids) != 539 or len(root_ids) != 539 or child_ids & root_ids or child_ids | root_ids != set(train["id"].tolist()):
        raise ValueError("Training halves are not the original disjoint partition")
    if len(train["id"]) != 1078 or len(validation["id"]) != 359 or set(train["id"]) & set(validation["id"]):
        raise ValueError("Training/validation population changed")
    child, root = subset(train, split["child_ids"]), subset(train, split["root_ids"])
    old = json.loads((inputs / "v2_selection/policies.json").read_text())
    selections, qualification, menu, all_coefficients = {}, {}, {}, {}
    for seed in SEEDS:
        started = time.monotonic()
        weights = weights_by_seed[seed]
        qualification[str(seed)] = {"all_static": qualify_rows(model, weights, train)}
        child_tree = canonical.build_tree(model, weights, child["x"])
        root_tree = canonical.build_tree(model, weights, root["x"])
        candidates = fit_candidates(helper, child_tree, model.quality(child_tree, child["target"], child["label"]),
                                    root_tree, model.quality(root_tree, root["target"], root["label"]))
        del child_tree, root_tree
        gc.collect()
        tree = canonical.build_tree(model, weights, validation["x"])
        rewards = model.quality(tree, validation["target"], validation["label"])
        candidate_scores = [summary_metrics(canonical.score(tree, rewards, policy=policy)) for policy in candidates]
        best = int(np.argmax([score["global_ce"] for score in candidate_scores]))
        fixed_scores = [summary_metrics(canonical.score(tree, rewards, route=route)) for route in canonical.ROUTES]
        fixed = int(np.argmax([score["global_ce"] for score in fixed_scores]))
        policy = candidates[best]
        old_record = old[str(seed)]
        checkpoint = inputs / "old_bundle/run/training" / ("seed_" + str(seed)) / "joint.npz"
        if sha256(checkpoint) != old_record["checkpoint_sha256"]:
            raise ValueError("Original controller/checkpoint binding changed")
        original = prepare_policy(old_record["policies"]["100"])
        selections[str(seed)] = {"checkpoint_sha256": sha256(checkpoint), "policy": policy,
                                 "selected_candidate_index": best, "eta_static_route": canonical.ROUTES[fixed],
                                 "risk_deployed_dynamic": candidate_scores[best]["global_ce"] > fixed_scores[fixed]["global_ce"] + 1e-12,
                                 "original_RN_policy": original,
                                 "original_RN_deployed_dynamic": bool(old_record["fallback_dynamic"]),
                                 "original_RN_static_route": old_record["static_route"]}
        qualification[str(seed)]["selected_risk_policy"] = qualify_rows(model, weights, train, policy)
        qualification[str(seed)]["original_RN_policy"] = qualify_rows(model, weights, train, original)
        menu[str(seed)] = {"candidates": [{"index": i, "ridge": p["ridge"], "margin": p["margin"],
                                            "validation": candidate_scores[i]} for i, p in enumerate(candidates)],
                           "static_routes": {route: fixed_scores[i] for i, route in enumerate(canonical.ROUTES)},
                           "selected_candidate_index": best, "eta_static_route": canonical.ROUTES[fixed],
                           "risk_deployed_dynamic": selections[str(seed)]["risk_deployed_dynamic"],
                           "wall_seconds": time.monotonic() - started}
        for index, candidate in enumerate(candidates):
            for state in ("root", "after_t", "after_i"):
                for kind in ("weight", "bias"):
                    all_coefficients[f"seed{seed}_candidate{index}_{state}_{kind}"] = candidate[state][kind]
        write_json(output / "qualification.json", qualification)
        write_json(output / "validation_menu.json", menu)
        print("selected", seed, "candidate", best, "eta_static", canonical.ROUTES[fixed],
              "deploy_dynamic", selections[str(seed)]["risk_deployed_dynamic"], flush=True)
        del tree, rewards, candidates
        gc.collect()
    write_json(output / "selected_policies.json", selections)
    np.savez_compressed(output / "all_candidate_coefficients.npz", **all_coefficients)
    write_json(output / "SELECTION_SEAL.json", {
        "status": "Frozen before this run loads either historical evaluation population",
        "test_arrays_loaded": False, "confirmation_arrays_loaded": False,
        "selected_policies_sha256": sha256(output / "selected_policies.json"),
        "validation_menu_sha256": sha256(output / "validation_menu.json"),
        "candidate_coefficients_sha256": sha256(output / "all_candidate_coefficients.npz"),
        "source_manifest_sha256": sha256(output / "SOURCE_MANIFEST.json"),
        "original_train_ids": train["id"].tolist(), "original_validation_ids": validation["id"].tolist(),
        "child_ids": split["child_ids"], "root_ids": split["root_ids"]})
    return selections, qualification
