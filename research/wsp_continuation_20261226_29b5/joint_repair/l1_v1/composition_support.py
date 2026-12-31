"""Frozen Q46+B17 composition, dynamic full-Actor TRAIN traversal, exact factorial PMFs.

Only E6 and the composed Actor are newly executed. Archived single-head PMFs
supply the other two factorial arms. Unexpected actions/reachability/regressions
are evidence fields, never acceptance assertions.
"""
import argparse
import copy
import gzip
import hashlib
import importlib.util
import io
import json
import math
import os
import struct
import sys
import time
import zipfile
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

PARENT_PIN = (172222, "da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d")
Q_CANONICAL = "25c15fc292d18aab50332286574c713157e26e0dee68c063867dcb602c7531e5"
B_CANONICAL = "1ef8203fbad345b451456f75d5ba6f984df6901daf23a0972a3d2cd18e5b443f"
COMBO_CANONICAL = "b77c1767c8951ff1edd32b931e05a0cbb767f5f5ddceba424f83e7c71cbf5e32"
HELPER_PINS = {
    "verify_actor_and_pmf.py": (9289, "aaa7ab1b03a5df282e1d4f0fc6a491f66ed4478c6658924808873d52a01fd60e"),
    "shared147_recovery_v2.py": (9735, "1540ac874ab6f81d1300e6ae6accfd2a8330fad7ea28d8eb77a7cefccd35384b"),
}
LOADER_PIN = (5197, "cf63b42e25752d5d23bd11b76bb8edae6704aa0999a99d161c05918c04bc35bc")
GRAPH_PIN = (9924, "029b68cf4d50e3ed54f8d3512c74eb23d124eeba90a643e1f8ecc9dbcb2fbde3")
ARCHIVE_PIN = (1080062, "c8a335587e30959f6bd02e75f6bc98d91c7a28500131e03c27b82fd65fed2c65")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require_pin(raw, expected, name):
    need((len(raw), hashlib.sha256(raw).hexdigest()) == expected, "pinned " + name)


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def save(path, obj):
    data = canonical(obj)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return pin(data)


def packed_save(path, obj):
    raw = gzip.compress(canonical(obj), mtime=0)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return pin(raw)


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def f64hex(value):
    return struct.pack("<d", float(value)).hex()


def flat_head(artifact):
    network = artifact["network"]
    return [value for row in network["w2"] for value in row] + network["b2"]


def norm2(left, right):
    return sum(((F(a)-F(b))**2 for a, b in zip(flat_head(left), flat_head(right))), F())


def changed_words(left, right):
    return sum(f64hex(a) != f64hex(b) for a, b in zip(flat_head(left), flat_head(right)))


def decode_pmf(rows):
    result = {}
    for row in rows:
        key = (F(row["reward"]), row["calls"])
        need(type(key[1]) is int and 1 <= key[1] <= 7 and key not in result, "unique joint PMF outcome")
        mass = F(row["mass"])
        need(mass > 0, "positive joint PMF atom")
        result[key] = mass
    need(sum(result.values(), F()) == 1, "unit joint PMF")
    return result


def exact_dict(values):
    return {key: str(value) for key, value in values.items()}


def display_dict(values):
    return {key: float(value) for key, value in values.items()}


def signed_interaction(p0, pq, pb, pc):
    keys = set(p0) | set(pq) | set(pb) | set(pc)
    out = {key: pc.get(key, F())-pq.get(key, F())-pb.get(key, F())+p0.get(key, F())
           for key in keys}
    return {key: value for key, value in out.items() if value}


def improvement(before, after):
    return {"mean": after["mean"]-before["mean"], "risk_reduction": before["risk"]-after["risk"],
            "calls_reduction": before["calls"]-after["calls"], "J": after["J"]-before["J"]}


class DynamicActions:
    """Obtain full original Actor outputs only when a positive-flow state is visited."""
    def __init__(self, role, policy, public, states, masks, legal, argmax, counts):
        self.role, self.policy, self.public = role, policy, public
        self.states, self.masks = states, masks
        self.legal, self.argmax, self.counts = legal, argmax, counts
        self.cache = {}

    def prediction(self, index, phase="flow"):
        if index not in self.cache:
            state, mask = self.states[index], self.masks[index]
            need(list(self.legal(self.public, state)) == mask, "original legal-mask equality")
            prediction = self.policy.predict(self.public, state)
            need(len(prediction["q"]) == 6 and all(math.isfinite(float(x)) for x in prediction["q"]),
                 "full finite Actor output")
            action = self.argmax(prediction, mask)
            need(mask[action], "actual legal Actor action")
            self.cache[index] = (prediction, action)
            self.counts["complete_Actor_calls"] += 1
            self.counts[self.role + "_complete_Actor_calls"] += 1
            self.counts[self.role + "_" + phase + "_Actor_calls"] += 1
        return self.cache[index]

    def __getitem__(self, index):
        return self.prediction(index)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    args.outdir.mkdir(parents=True, exist_ok=False)
    request_raw, protocol_raw = args.request.read_bytes(), args.protocol.read_bytes()
    request, protocol = json.loads(request_raw), json.loads(protocol_raw)
    source_raw = Path(__file__).read_bytes()
    need(pin(source_raw) == protocol["evaluator_source"], "frozen evaluator")
    need(pin(Path(__file__).with_name("run_composition_with_cost.py").read_bytes()) == protocol["cost_wrapper_source"],
         "frozen cost wrapper")
    inputs = {}
    def read(role, path):
        path = Path(path)
        raw = path.read_bytes()
        inputs[role] = {"path": str(path), **pin(raw)}
        return raw

    original = read("parent", request["parent"])
    qraw = read("Q46", request["Q46"])
    braw = read("B17", request["B17"])
    archive_raw = read("archive", request["archive"])
    require_pin(original, PARENT_PIN, "parent checkpoint")
    require_pin(archive_raw, ARCHIVE_PIN, "original support archive")
    qjson, bjson = gzip.decompress(qraw), gzip.decompress(braw)
    need(hashlib.sha256(qjson).hexdigest() == Q_CANONICAL, "Q46 canonical JSON")
    need(hashlib.sha256(bjson).hexdigest() == B_CANONICAL, "B17 canonical JSON")
    parent_obj, q_obj, b_obj = map(json.loads, (gzip.decompress(original), qjson, bjson))
    for label, obj in (("Q46", q_obj), ("B17", b_obj)):
        need(set(obj) == set(parent_obj) and set(obj["network"]) == set(parent_obj["network"]), "artifact schema")
        need(canonical({k: obj[k] for k in obj if k != "network"})
             == canonical({k: parent_obj[k] for k in parent_obj if k != "network"}), label+" protected physical fields")
        for key in ("w1", "b1"):
            need(canonical(obj["network"][key]) == canonical(parent_obj["network"][key]), label+" encoder unchanged")
    need(canonical(q_obj["network"]["w2"][3]) == canonical(parent_obj["network"]["w2"][3])
         and f64hex(q_obj["network"]["b2"][3]) == f64hex(parent_obj["network"]["b2"][3]), "Q46 belief row unchanged")
    need(canonical(b_obj["network"]["w2"][:3]) == canonical(parent_obj["network"]["w2"][:3])
         and canonical(b_obj["network"]["b2"][:3]) == canonical(parent_obj["network"]["b2"][:3]), "B17 Q rows unchanged")
    combo_obj = copy.deepcopy(parent_obj)
    combo_obj["network"]["w2"][:3] = copy.deepcopy(q_obj["network"]["w2"][:3])
    combo_obj["network"]["b2"][:3] = copy.deepcopy(q_obj["network"]["b2"][:3])
    combo_obj["network"]["w2"][3] = copy.deepcopy(b_obj["network"]["w2"][3])
    combo_obj["network"]["b2"][3] = b_obj["network"]["b2"][3]
    combo_json = canonical(combo_obj)
    need(hashlib.sha256(combo_json).hexdigest() == COMBO_CANONICAL, "predeclared composed artifact")
    norms = {name: norm2(parent_obj, obj) for name, obj in (("Q46", q_obj), ("B17", b_obj), ("composed", combo_obj))}
    changes_words = {name: changed_words(parent_obj, obj) for name, obj in (("Q46", q_obj), ("B17", b_obj), ("composed", combo_obj))}
    need(changes_words == {"Q46": 46, "B17": 17, "composed": 63}, "stored F64 word counts")
    need(norms["composed"] == norms["Q46"]+norms["B17"] and norms["composed"] < 1,
         "orthogonal row blocks within radius")
    candidate_pin = packed_save(args.outdir / "CANDIDATE.private.json.gz", combo_obj)

    qreport = json.loads(read("Q46_prior_report", request["Q46_report"]))
    breport = json.loads(read("B17_prior_report", request["B17_report"]))
    qpmf_raw = read("Q46_prior_PMF", request["Q46_pmf"])
    bpmf_raw = read("B17_prior_PMF", request["B17_pmf"])
    bchanges = json.loads(read("B17_prior_changes", request["B17_changes"]))
    need(qreport["original_checkpoint"] == pin(original) and qreport["candidate_checkpoint"] == pin(qraw),
         "prior Q46 exact model binding")
    need(breport["parent_checkpoint"] == pin(original) and breport["candidate_checkpoint"] == pin(braw),
         "prior B17 exact model binding")
    need(qreport["full_PMF_file"] == pin(qpmf_raw) and breport["TRAIN_PMF"] == pin(bpmf_raw),
         "prior PMF binding")
    reference_changes = {"Q46": qreport["changes"], "B17": bchanges}
    expected_map = {}
    expected_conflicts = []
    for arm, rows in reference_changes.items():
        for row in rows:
            key = row["feature_ref"]
            value = {"parent": row["parent"], "candidate": row["candidate"]}
            if key in expected_map and expected_map[key] != value:
                expected_conflicts.append({"feature_ref": key, "prior": expected_map[key], "other": value})
            expected_map[key] = value

    shared = Path(request["shared_tools"])
    source_root = Path(request["source_root"])
    for filename, digest in HELPER_PINS.items():
        require_pin(read("helper/"+filename, shared/filename), digest, filename)
    require_pin(read("actor_loader", source_root/"actor_loader.py"), LOADER_PIN, "original Actor loader")
    require_pin(read("source_graph", source_root/"reference/source_graph.py"), GRAPH_PIN, "full legal source graph")
    for filename in ("legacy_task.py", "joint_task.py", "joint_deploy.py", "graph.py"):
        read("original_source/"+filename, source_root/"reference"/filename)
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
        names = [name for name in archive.namelist() if name.endswith("reference/ORIGINAL_INPUT_INDEX.private.json")]
        need(len(names) == 1, "one original TRAIN input index")
        index_raw = archive.read(names[0])
        index = json.loads(index_raw)
    freeze = {"schema": "hepta.wsp.q46-b17-composition-freeze.v1",
              "frozen_unix_ns": time.time_ns(), "request": pin(request_raw), "protocol": pin(protocol_raw),
              "evaluator_source": pin(source_raw), "inputs": inputs.copy(),
              "candidate_checkpoint": candidate_pin, "candidate_canonical_json_sha256": COMBO_CANONICAL,
              "changed_F64_words": changes_words, "stored_delta_norm_squared": exact_dict(norms),
              "expected_changes_from_prior_reports": expected_map, "expected_change_conflicts": expected_conflicts,
              "TRAIN_index": pin(index_raw), "new_holdout_reads": 0, "production_adoption": False}
    freeze_pin = save(args.outdir/"FROZEN_BINDING.private.json", freeze)
    save(args.outdir/"PROTOCOL.public.json", protocol)
    save(args.outdir/"ORIGINAL_TRAIN_INDEX.private.json", index)

    # All candidate bytes, source, reference evidence and protocol are now frozen.
    evaluation_started_ns = time.time_ns()
    import numpy as np
    sys.path.insert(0, str(shared))
    verifier = module("composition_pinned_verifier", shared/"verify_actor_and_pmf.py")
    bank, _, _ = verifier.m.load(Path(request["archive"]))
    counts = Counter()
    loader = module("composition_original_loader", source_root/"actor_loader.py")
    raw_sources = {name: (source_root/"reference"/name).read_bytes() for name in loader.PINS}
    Policy, legal, argmax, source_receipt = loader.load(np, raw_sources, counts)
    parent_policy, combo_policy = Policy(parent_obj), Policy(combo_obj)
    graphmod = module("composition_original_graph", source_root/"reference/source_graph.py")
    qrefs = {row["world"]: row for row in json.loads(gzip.decompress(qpmf_raw))}
    brefs = {row["world"]: row for row in json.loads(gzip.decompress(bpmf_raw))}
    need(set(qrefs) == set(brefs) == {f"{i:04d}" for i in range(128)}, "complete prior world coverage")
    pooled = {arm: defaultdict(F) for arm in ("E6", "Q46", "B17", "composed")}
    saved, interactions, action_changes, new_states, removed_states = [], [], [], [], []
    profile_mismatches, physical_mismatches, reference_parent_mismatches = [], [], []
    state_rows = []
    for number in range(128):
        world = f"{number:04d}"
        wp = Path(request["train_root"])/"worlds"/(world+".json.gz")
        ap = Path(request["train_root"])/"worlds"/(world+".npz")
        world_raw, action_raw = read("TRAIN/"+world+"/world", wp), read("TRAIN/"+world+"/actions", ap)
        need(pin(world_raw) == index["train_members"]["phases/train/worlds/"+world+".json.gz"], "original world pin")
        need(pin(action_raw) == index["train_members"]["phases/train/worlds/"+world+".npz"], "original action pin")
        obj = graphmod.strict_json(gzip.decompress(world_raw))
        original_actions = graphmod.read_actions(action_raw, len(obj["states"]), counts)
        graph = graphmod.parse_world(obj, original_actions, counts)
        dynamic = {role: DynamicActions(role, policy, obj["public"], obj["states"], obj["masks"],
                                       legal, argmax, counts)
                   for role, policy in (("E6", parent_policy), ("composed", combo_policy))}
        pmf0, reached0 = verifier.forward(graph, dynamic["E6"], counts)
        pmfc, reachedc = verifier.forward(graph, dynamic["composed"], counts)
        # No action is copied from a saved parent table into the candidate traversal.
        # No candidate-subset assumption is used to decide what to evaluate.
        need(set(dynamic["E6"].cache) == reached0 and set(dynamic["composed"].cache) == reachedc,
             "all actual positive-flow states evaluated by their complete Actor")
        for i in sorted(reached0 | reachedc):
            key = f"{world}:physical:{i}"
            yp, a0 = dynamic["E6"].prediction(i, "diagnostic")
            yc, ac = dynamic["composed"].prediction(i, "diagnostic")
            errors = []
            if a0 != original_actions[i]:
                errors.append("parent_action_vs_original_table")
            if key in bank:
                if a0 != bank[key]["original"]:
                    errors.append("parent_action_vs_support_bank")
                if tuple(F(float(x)) for x in yp["q"]) != bank[key]["scores"]:
                    errors.append("parent_score_words_vs_support_bank")
            elif i in reached0:
                errors.append("parent_flow_state_missing_from_original_bank")
            if errors:
                profile_mismatches.append({"feature_ref": key, "errors": errors})
            if yp["mass"] != yc["mass"] or yp["bank"] != yc["bank"]:
                physical_mismatches.append(key)
            row = {"feature_ref": key, "tick": obj["states"][i]["tick"],
                   "parent": a0, "candidate": ac, "parent_reached": i in reached0,
                   "candidate_reached": i in reachedc, "in_original_support_bank": key in bank,
                   "parent_q_words_f64le_hex": [f64hex(x) for x in yp["q"]],
                   "candidate_q_words_f64le_hex": [f64hex(x) for x in yc["q"]],
                   "parent_belief_f64le_hex": f64hex(yp["belief"]),
                   "candidate_belief_f64le_hex": f64hex(yc["belief"])}
            state_rows.append(row)
            if a0 != ac:
                action_changes.append(row)
        new_states += [f"{world}:physical:{i}" for i in sorted(reachedc-reached0)]
        removed_states += [f"{world}:physical:{i}" for i in sorted(reached0-reachedc)]
        qprior, bprior = decode_pmf(qrefs[world]["candidate"]), decode_pmf(brefs[world]["candidate"])
        for name, ref in (("Q46", qrefs[world]), ("B17", brefs[world])):
            if decode_pmf(ref["parent"]) != pmf0:
                reference_parent_mismatches.append({"world": world, "reference": name})
        arms = {"E6": pmf0, "Q46": qprior, "B17": bprior, "composed": pmfc}
        metrics = {arm: verifier.metrics(pmf) for arm, pmf in arms.items()}
        d = signed_interaction(pmf0, qprior, bprior, pmfc)
        interaction_metrics = {key: metrics["composed"][key]-metrics["Q46"][key]
                               -metrics["B17"][key]+metrics["E6"][key]
                               for key in ("mean", "risk", "calls", "J")}
        gains = improvement(metrics["E6"], metrics["composed"])
        interactions.append({"world": world, "signed_joint_PMF_interaction": verifier.encode(d),
                             "half_L1_signed_interaction": str(sum(map(abs, d.values()), F())/2),
                             "metric_interaction": exact_dict(interaction_metrics),
                             "composed_improvement_vs_E6": exact_dict(gains),
                             "any_composed_metric_regression": any(value < 0 for value in gains.values())})
        saved.append({"world": world, "parent": verifier.encode(pmf0), "candidate": verifier.encode(pmfc),
                      "parent_reached": len(reached0), "candidate_reached": len(reachedc),
                      "new_candidate_states": sorted(reachedc-reached0),
                      "removed_parent_states": sorted(reached0-reachedc)})
        for arm, pmf in arms.items():
            for key, mass in pmf.items():
                pooled[arm][key] += mass/128
        counts["worlds_completed"] += 1

    metrics = {arm: verifier.metrics(dict(pmf)) for arm, pmf in pooled.items()}
    gains = {arm: improvement(metrics["E6"], metrics[arm]) for arm in ("Q46", "B17", "composed")}
    gains_vs_single = {arm: improvement(metrics[arm], metrics["composed"]) for arm in ("Q46", "B17")}
    factorial = {key: metrics["composed"][key]-metrics["Q46"][key]-metrics["B17"][key]+metrics["E6"][key]
                 for key in ("mean", "risk", "calls", "J")}
    pooled_interaction = signed_interaction(pooled["E6"], pooled["Q46"], pooled["B17"], pooled["composed"])
    observed_map = {row["feature_ref"]: {"parent": row["parent"], "candidate": row["candidate"]}
                    for row in action_changes}
    unexpected = {key: value for key, value in observed_map.items() if expected_map.get(key) != value}
    missing = {key: value for key, value in expected_map.items() if observed_map.get(key) != value}
    for entry in inputs.values():
        need(pin(Path(entry["path"]).read_bytes()) == {key: entry[key] for key in ("bytes", "sha256")},
             "input changed during evaluation")
    need(pin(Path(__file__).read_bytes()) == protocol["evaluator_source"], "evaluator unchanged")
    need(pin((args.outdir/"CANDIDATE.private.json.gz").read_bytes()) == candidate_pin, "candidate unchanged")
    pmf_pin = packed_save(args.outdir/"TRAIN_PMF.private.json.gz", saved)
    rows_pin = packed_save(args.outdir/"STATE_OUTPUTS.private.json.gz", state_rows)
    interaction_pin = packed_save(args.outdir/"FACTORIAL_INTERACTION.private.json.gz", interactions)
    changes_pin = save(args.outdir/"ACTION_CHANGES.private.json", action_changes)
    exact = {"metrics": {arm: exact_dict(value) for arm, value in metrics.items()},
             "improvements_vs_E6": {arm: exact_dict(value) for arm, value in gains.items()},
             "composed_improvements_vs_single": {arm: exact_dict(value) for arm, value in gains_vs_single.items()},
             "factorial_metric_interaction": exact_dict(factorial),
             "pooled_signed_PMF_interaction": verifier.encode(pooled_interaction),
             "pooled_half_L1_signed_interaction": str(sum(map(abs, pooled_interaction.values()), F())/2),
             "stored_delta_norm_squared": exact_dict(norms)}
    exact_pin = save(args.outdir/"EXACT_METRICS.private.json", exact)
    input_pin = save(args.outdir/"INPUT_IDENTITIES.private.json", inputs)
    valid = not (profile_mismatches or physical_mismatches or reference_parent_mismatches)
    result = {
        "schema": "hepta.wsp.q46-b17-composed-full-actor-train.v1", "execution_completed": True,
        "source_and_reference_validation_passed": valid,
        "source": pin(source_raw), "frozen_binding": freeze_pin,
        "frozen_unix_ns": freeze["frozen_unix_ns"], "evaluation_started_unix_ns": evaluation_started_ns,
        "candidate_checkpoint": candidate_pin, "candidate_canonical_json_sha256": COMBO_CANONICAL,
        "parent_checkpoint": pin(original), "Q46_checkpoint": pin(qraw), "B17_checkpoint": pin(braw),
        "changed_F64_words": changes_words, "stored_delta_L2_squared": exact_dict(norms),
        "stored_delta_L2_display": {name: math.sqrt(float(value)) for name, value in norms.items()},
        "encoder_and_physical_fields_unchanged": True, "source_receipt": source_receipt,
        "counts": dict(counts), "actual_action_changes": [
            {key: row[key] for key in ("feature_ref", "tick", "parent", "candidate", "parent_reached", "candidate_reached")}
            for row in action_changes],
        "expected_change_conflicts": expected_conflicts, "unexpected_action_changes": unexpected,
        "missing_or_different_expected_changes": missing, "new_candidate_states": new_states,
        "removed_parent_states": removed_states, "candidate_support_subset_was_assumed": False,
        "parent_profile_mismatches": profile_mismatches, "physical_prediction_mismatches": physical_mismatches,
        "prior_reference_parent_PMF_mismatches": reference_parent_mismatches,
        "metrics_display": {arm: display_dict(value) for arm, value in metrics.items()},
        "improvements_display": {arm: display_dict(value) for arm, value in gains.items()},
        "composed_improvements_vs_single_display": {arm: display_dict(value) for arm, value in gains_vs_single.items()},
        "factorial_metric_interaction": exact_dict(factorial),
        "worlds_with_nonzero_joint_PMF_interaction": [row["world"] for row in interactions if row["signed_joint_PMF_interaction"]],
        "worlds_with_any_composed_metric_regression": [row["world"] for row in interactions if row["any_composed_metric_regression"]],
        "pooled_joint_PMF_interaction_exactly_zero": not pooled_interaction,
        "TRAIN_PMF": pmf_pin, "state_outputs": rows_pin, "factorial_interaction": interaction_pin,
        "action_changes_file": changes_pin, "exact_metrics": exact_pin, "input_identities": input_pin,
        "new_full_model_arms": ["E6", "composed"], "archived_only_arms": ["Q46", "B17"],
        "new_holdout_reads": 0, "new_worlds": 0, "new_training_steps": 0, "new_HIA_calls": 0,
        "production_adoption": False, "population_quality_proven": False,
        "scope": "exact finite original 128 TRAIN learned-law distributions; prior selected candidates, no independent holdout",
        "numeric_profile": {"python": sys.version, "numpy": np.__version__},
        "internal_CPU_seconds": time.process_time()-cpu, "wall_seconds": time.perf_counter()-start,
    }
    save(args.outdir/"RESULT.public.json", result)
    print(json.dumps({"execution_completed": True, "validation_passed": valid, "counts": dict(counts),
                      "changed_action_states": len(action_changes), "new_candidate_states": len(new_states),
                      "improvements": result["improvements_display"]["composed"],
                      "factorial_metric_interaction": exact_dict(factorial)}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
