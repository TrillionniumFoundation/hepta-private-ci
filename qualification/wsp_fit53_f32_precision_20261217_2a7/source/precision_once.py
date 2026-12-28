"""One frozen four-arm target-storage precision qualification on design33."""
import argparse
import datetime
from fractions import Fraction as F
import os
from pathlib import Path
import time
import traceback
import numpy as np
from tensor_io import canonical, sha, read_json, write_json, physical_template, from_safetensors, active_profile
from original import load_context
from fixed_value_core import prepare_law, evaluate, verify_baseline

ARMS = ("parent_fp64", "parent_f32", "reference_f32", "v2_f32")
LAWS = ("independent", "learned")

def npz(path):
    with np.load(path, allow_pickle=False) as stream:
        return {k: stream[k].copy() for k in stream.files}

def verify_manifest(root, filename):
    manifest = read_json(root / filename)
    for item in manifest["files"]:
        path = Path(item["path"])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("relative confined input required")
        raw = (root / path).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("frozen byte identity mismatch: " + item["path"])

def choices(q, masks):
    if q.shape != masks.shape or q.dtype != np.float64 or not np.isfinite(q).all():
        raise ValueError("invalid full original Actor score array")
    legal = np.where(masks, q, -np.inf)
    actions = legal.argmax(axis=1)
    top = legal.max(axis=1)
    tied = masks & (q == top[:, None])
    count = tied.sum(axis=1)
    sorted_q = np.sort(legal, axis=1)
    margin = sorted_q[:, -1] - sorted_q[:, -2]
    return actions, tied, count, margin

def difference(q, other, masks):
    action, tied, count, margin = choices(q, masks)
    old_action, old_tied, old_count, old_margin = choices(other, masks)
    changed = action != old_action
    return {"changed_actions": int(changed.sum()),
        "changed_action_at_old_exact_tie": int(np.count_nonzero(changed & (old_count > 1))),
        "changed_action_with_old_unique_max": int(np.count_nonzero(changed & (old_count == 1))),
        "old_exact_max_tie_states": int(np.count_nonzero(old_count > 1)),
        "new_exact_max_tie_states": int(np.count_nonzero(count > 1)),
        "maximum_tie_set_changed_states": int(np.count_nonzero(np.any(tied != old_tied, axis=1))),
        "score_bit_mismatches": int(np.count_nonzero(q.view(np.uint64) != other.view(np.uint64))),
        "maximum_absolute_q_change": float(np.max(np.abs(q-other))),
        "minimum_old_positive_legal_margin": None if not np.any((old_margin > 0) & np.isfinite(old_margin)) else float(np.min(old_margin[(old_margin > 0) & np.isfinite(old_margin)])),
        "minimum_new_positive_legal_margin": None if not np.any((margin > 0) & np.isfinite(margin)) else float(np.min(margin[(margin > 0) & np.isfinite(margin)]))}

def value_delta(values, baseline, root):
    delta = [v - b for v, b in zip(values, baseline)]
    return {"negative_states": sum(d < 0 for d in delta),
        "positive_states": sum(d > 0 for d in delta),
        "equal_states": sum(d == 0 for d in delta),
        "minimum_delta_exact": str(min(delta)),
        "maximum_delta_exact": str(max(delta)),
        "root_delta_exact": str(delta[root]), "root_delta": float(delta[root])}

def scientific(root, protocol, out):
    started = time.monotonic()
    frozen_profile = read_json(root / "NUMERIC_PROFILE_FROZEN.json")
    if active_profile() != frozen_profile:
        raise ValueError("numerical profile changed")
    write_json(out / "NUMERIC_PROFILE_ACTUAL.json", frozen_profile)
    artifact_manifest = read_json(root / "artifacts/ARTIFACT_MANIFEST.json")
    parent = read_json(root / "inputs/models/parent_fp64.json.gz")
    physics_hash = sha(canonical(physical_template(parent)))
    if physics_hash != artifact_manifest["physical_template_sha256"]:
        raise ValueError("physical template mismatch")
    models = {"parent_fp64": parent}
    for item in artifact_manifest["arms"]:
        models[item["arm"]] = from_safetensors(parent, root/item["path"], item["sha256"])
    if set(models) != set(ARMS):
        raise ValueError("exact four-arm design required")
    cost = {"new_worlds": 0, "new_seed_draws": 0, "actor_calls": 0,
        "optimizer_calls": 0, "neural_backprop_calls": 0, "fresh_holdout_reads": 0}
    pins0 = read_json(root / "inputs/original_sources/ORIGINAL_SOURCE_PINS.json")
    pins = {k: {"bytes": v["bytes"], "sha256": v["sha256"]} for k,v in pins0.items()}
    _, Actor, *_ = load_context(np, root / "inputs/original_sources", pins, cost)
    actors = {name: Actor(model) for name,model in models.items()}
    for actor in actors.values():
        if any(value.dtype != np.float64 for value in actor.network.values()):
            raise ValueError("original Actor must execute all four tensors as FP64")
    order = read_json(root / "inputs/DESIGN_ORDER.json")["inputs"]
    if len(order) != 33:
        raise ValueError("design world count")
    saved_parent = npz(root / "inputs/parent_full_forward.npz")
    output_worlds = out / "worlds.private"
    output_worlds.mkdir(exist_ok=False)
    all_rows, offset = [], 0
    for item in order:
        if time.monotonic()-started > protocol["scientific_wall_seconds"]:
            raise TimeoutError("frozen scientific wall cap")
        if item["phase"] not in ("old", "train", "validation"):
            raise ValueError("only original exposed design phases")
        prefix = "%s_%02d" % (item["phase"], item["index"])
        world_path = root / ("inputs/worlds/"+prefix+".json.gz")
        if sha(world_path.read_bytes()) != item["sha256"]:
            raise ValueError("original world hash")
        world = read_json(world_path)
        n, masks = len(world["states"]), np.asarray(world["masks"], dtype=bool)
        ref_forward = npz(root / ("inputs/reference/"+prefix+".npz"))
        v2_forward = npz(root / ("inputs/v2/"+prefix+".npz"))
        ref_values = read_json(root / ("inputs/reference/"+prefix+".values.json.gz"))
        v2_values = read_json(root / ("inputs/v2/"+prefix+".values.json.gz"))
        baselines_q = {"parent_fp64": saved_parent["parent_q"][offset:offset+n],
            "reference_fp64": ref_forward["candidate_q"], "v2_fp64": v2_forward["q"]}
        if not np.array_equal(baselines_q["parent_fp64"].view(np.uint64), ref_forward["parent_q"].view(np.uint64)):
            raise ValueError("two retained original parent forward caches disagree")
        base_actions = {name: choices(q, masks)[0].tolist() for name,q in baselines_q.items()}
        if (base_actions["parent_fp64"] != ref_forward["parent_actions"].tolist()
                or base_actions["reference_fp64"] != ref_forward["candidate_actions"].tolist()
                or base_actions["v2_fp64"] != v2_forward["actions"].tolist()):
            raise ValueError("retained action is not first legal argmax")
        actual_q, actual_actions, actual_saved = {}, {}, {}
        for arm in ARMS:
            rows = []
            for state in world["states"]:
                rows.append(actors[arm].predict(world["public"], state))
                cost["actor_calls"] += 1
                if cost["actor_calls"] > protocol["actor_call_cap"]:
                    raise ValueError("Actor budget")
            q = np.asarray([row["q"] for row in rows], dtype=np.float64)
            action, tied, ties, margins = choices(q, masks)
            actual_q[arm], actual_actions[arm] = q, action.tolist()
            actual_saved[arm+"_q"] = q
            actual_saved[arm+"_actions"] = action
            actual_saved[arm+"_max_ties"] = tied
            actual_saved[arm+"_legal_margin"] = margins
            actual_saved[arm+"_belief"] = np.asarray([row["belief"] for row in rows])
            actual_saved[arm+"_logit"] = np.asarray([row["logit"] for row in rows])
            if arm == "parent_fp64":
                fixed_mass = np.asarray([row["mass"] for row in rows])
                fixed_bank = np.asarray([row["bank"] for row in rows])
                actual_saved["mass"] = fixed_mass
                actual_saved["bank"] = fixed_bank
            elif (not np.array_equal(fixed_mass, np.asarray([row["mass"] for row in rows]))
                    or not np.array_equal(fixed_bank, np.asarray([row["bank"] for row in rows]))):
                raise ValueError("physical representation changed across network-only arms")
        with (output_worlds / (prefix+".npz")).open("xb") as stream:
            np.savez_compressed(stream, **actual_saved)
        comparison = {}
        pairs = (("parent_fp64", "cached_parent_fp64"),
                 ("parent_f32", "parent_fp64"),
                 ("reference_f32", "reference_fp64"),
                 ("v2_f32", "v2_fp64"),
                 ("reference_f32", "parent_f32"),
                 ("v2_f32", "parent_f32"),
                 ("v2_f32", "reference_f32"),
                 ("reference_f32", "parent_fp64"),
                 ("v2_f32", "parent_fp64"))
        compare_q = dict(baselines_q, **actual_q)
        compare_q["cached_parent_fp64"] = baselines_q["parent_fp64"]
        for arm, baseline in pairs:
            comparison[arm+"__vs__"+baseline] = {"scores": difference(actual_q[arm], compare_q[baseline], masks), "laws": {}}
        values_saved = {}
        for name in LAWS:
            law = prepare_law(world["raw_laws"][name], world["states"], world["masks"], cost)
            base_v = {"parent_fp64": list(map(F,ref_values[name]["parent_values"])),
                "reference_fp64": list(map(F,ref_values[name]["candidate_values"])),
                "v2_fp64": list(map(F,v2_values[name]["candidate"]))}
            if (base_v["parent_fp64"] != list(map(F,v2_values[name]["parent"]))
                    or base_v["reference_fp64"] != list(map(F,v2_values[name]["reference"]))):
                raise ValueError("retained exact baseline caches disagree")
            for baseline, values in base_v.items():
                verify_baseline(law, base_actions[baseline], values, cost)
            actual_v = {arm: evaluate(law, actual_actions[arm], cost, protocol["value_pass_cap"],
                                     protocol["value_state_update_cap"]) for arm in ARMS}
            compare_v = dict(base_v, **actual_v)
            compare_v["cached_parent_fp64"] = base_v["parent_fp64"]
            for arm, baseline in pairs:
                comparison[arm+"__vs__"+baseline]["laws"][name] = value_delta(actual_v[arm], compare_v[baseline], world["root"])
            values_saved[name] = {arm: list(map(str, values)) for arm,values in actual_v.items()}
        write_json(output_worlds / (prefix+".values.json.gz"), values_saved)
        summary = {"phase": item["phase"], "index": item["index"], "states": n,
            "root": world["root"], "world_sha256": item["sha256"], "comparisons": comparison}
        write_json(output_worlds / (prefix+".summary.json"), summary)
        all_rows.append(summary)
        offset += n
    if (offset != 13452 or cost["actor_calls"] != 53808
            or cost["fresh_value_passes"] != 264 or cost["fresh_value_updates"] != 107616):
        raise ValueError("full four-arm original Actor/value budgets not exhausted")
    if active_profile() != frozen_profile:
        raise ValueError("numeric profile changed during original Actor evaluation")
    aggregate = {}
    for key in all_rows[0]["comparisons"]:
        rows = [row["comparisons"][key] for row in all_rows]
        counts = ("changed_actions", "changed_action_at_old_exact_tie", "changed_action_with_old_unique_max",
            "old_exact_max_tie_states", "new_exact_max_tie_states", "maximum_tie_set_changed_states", "score_bit_mismatches")
        scores = {k: sum(row["scores"][k] for row in rows) for k in counts}
        scores["maximum_absolute_q_change"] = max(row["scores"]["maximum_absolute_q_change"] for row in rows)
        laws = {}
        for name in LAWS:
            parts = [row["laws"][name] for row in rows]
            roots = [F(part["root_delta_exact"]) for part in parts]
            laws[name] = {"negative_states": sum(part["negative_states"] for part in parts),
                "positive_states": sum(part["positive_states"] for part in parts),
                "negative_roots": sum(v < 0 for v in roots), "positive_roots": sum(v > 0 for v in roots),
                "equal_roots": sum(v == 0 for v in roots), "mean_root_delta_exact": str(sum(roots,F(0))/33),
                "mean_root_delta": float(sum(roots,F(0))/33),
                "minimum_state_delta_exact": str(min(F(part["minimum_delta_exact"]) for part in parts))}
        aggregate[key] = {"scores": scores, "laws": laws}
    return {"status": "completed", "cost": cost, "aggregate": aggregate,
        "worlds": all_rows, "physics_unchanged_across_all_arms": True,
        "all_four_network_tensors_consumed_per_f32_arm": True,
        "parent_f64_replay_bit_identical_to_cache": aggregate["parent_fp64__vs__cached_parent_fp64"]["scores"]["score_bit_mismatches"] == 0,
        "scope": "Previously exposed design33; F32 storage with original FP64 arithmetic; no statistical generalization or production claim"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    raw = (root / "PROTOCOL_FROZEN.json").read_bytes()
    if sha(raw) != args.protocol_sha256:
        raise ValueError("protocol digest")
    protocol = read_json(root / "PROTOCOL_FROZEN.json")
    if str(root) != protocol["fixed_root"]:
        raise ValueError("one fixed root")
    for filename, key in (("SOURCE_MANIFEST.json", "source_manifest_sha256"),
            ("INPUT_MANIFEST.json", "input_manifest_sha256"),
            ("NUMERIC_PROFILE_FROZEN.json", "numeric_profile_sha256")):
        if sha((root/filename).read_bytes()) != protocol[key]:
            raise ValueError("manifest digest")
    verify_manifest(root, "SOURCE_MANIFEST.json")
    verify_manifest(root, "INPUT_MANIFEST.json")
    with (root / "SCIENTIFIC_CLAIM.json").open("x") as stream:
        stream.write(canonical({"protocol_sha256": args.protocol_sha256,
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}).decode()+"\n")
        stream.flush()
        os.fsync(stream.fileno())
    out = root / "output"
    out.mkdir(exist_ok=False)
    started = time.monotonic()
    try:
        result = scientific(root, protocol, out)
        verify_manifest(root, "SOURCE_MANIFEST.json")
        verify_manifest(root, "INPUT_MANIFEST.json")
        result["frozen_inputs_and_sources_unchanged_after_execution"] = True
    except BaseException as exc:
        result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
    result.update({"protocol_sha256": args.protocol_sha256, "wall_seconds": time.monotonic()-started})
    write_json(out / "RESULT.json", result)
    print({"status": result["status"], "wall_seconds": result["wall_seconds"],
           "result_sha256": sha((out/"RESULT.json").read_bytes())}, flush=True)

if __name__ == "__main__":
    main()
