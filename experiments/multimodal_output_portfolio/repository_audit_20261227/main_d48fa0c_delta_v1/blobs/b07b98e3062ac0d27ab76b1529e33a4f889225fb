"""One fixed-B17, 147-coordinate Q repair; full-Actor scores and dynamic PMFs.

The single minimum-L1 LP is only a proposal. The combined stored L2 squared
budget remains one. Reference policy PMFs are saved before the LP is solved.
No holdout, adaptive budget increase, or old terminal-score constraint reuse.
"""
import argparse
import copy
import gzip
import hashlib
import importlib.util
import json
import math
import os
import struct
import sys
import time
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

TARGET = "0000:physical:324"
TARGET_ACTION = 4
TARGET_MARGIN = F(1, 1 << 20)
RESERVE = F(1, 1 << 24)
SUPPORT_SHA = "ff3c4ae8d16b3292ce050f06a830b61e9ddf7fd46a9e9bae95da447761b1fdc0"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "protocol", "outdir"):
        ap.add_argument("--"+name, type=Path, required=True)
    a = ap.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    a.outdir.mkdir(parents=True, exist_ok=False)
    support_path = Path(__file__).with_name("composition_support.py")
    if hashlib.sha256(support_path.read_bytes()).hexdigest() != SUPPORT_SHA:
        raise ValueError("frozen composition support")
    c = module("frozen_composition_support", support_path)
    need, pin, canonical = c.need, c.pin, c.canonical
    request_raw, protocol_raw = a.request.read_bytes(), a.protocol.read_bytes()
    request, protocol = json.loads(request_raw), json.loads(protocol_raw)
    need(pin(Path(__file__).read_bytes()) == protocol["source"], "frozen joint source")
    need(pin(Path(__file__).with_name("run_joint_with_cost.py").read_bytes()) == protocol["cost_wrapper"],
         "frozen full-process wrapper")
    inputs = {}
    def read(role, path):
        path = Path(path)
        raw = path.read_bytes()
        inputs[role] = {"path": str(path), **pin(raw)}
        return raw
    parent_raw, belief_raw = read("parent", request["parent"]), read("B17", request["B17"])
    qraw = read("Q46_reference_model", request["Q46"])
    archive_raw = read("archive", request["archive"])
    c.require_pin(parent_raw, c.PARENT_PIN, "parent")
    c.require_pin(archive_raw, c.ARCHIVE_PIN, "archive")
    need(hashlib.sha256(gzip.decompress(belief_raw)).hexdigest() == c.B_CANONICAL, "fixed actual B17")
    need(hashlib.sha256(gzip.decompress(qraw)).hexdigest() == c.Q_CANONICAL, "old Q46 reference binding")
    parent_obj, belief_obj = map(json.loads, (gzip.decompress(parent_raw), gzip.decompress(belief_raw)))
    need(c.changed_words(parent_obj, belief_obj) == 17, "B17 seventeen stored words")
    belief_norm2 = c.norm2(parent_obj, belief_obj)
    need(belief_norm2 == F("227641390168990508240978374438237/1298074214633706907132624082305024"),
         "fixed exact Belief delta")
    need(canonical(parent_obj["network"]["w2"][:3]) == canonical(belief_obj["network"]["w2"][:3])
         and canonical(parent_obj["network"]["b2"][:3]) == canonical(belief_obj["network"]["b2"][:3]),
         "B17 retains original Q")
    for key in parent_obj:
        if key != "network":
            need(canonical(parent_obj[key]) == canonical(belief_obj[key]), "fixed physical artifact field")
    for key in ("w1", "b1"):
        need(canonical(parent_obj["network"][key]) == canonical(belief_obj["network"][key]), "fixed encoder")
    qreport = json.loads(read("Q46_prior_report", request["Q46_report"]))
    breport = json.loads(read("B17_prior_report", request["B17_report"]))
    qr = read("Q46_prior_PMF", request["Q46_pmf"])
    br = read("B17_prior_PMF", request["B17_pmf"])
    bchanges = json.loads(read("B17_prior_changes", request["B17_changes"]))
    need(qreport["original_checkpoint"] == pin(parent_raw) and qreport["candidate_checkpoint"] == pin(qraw)
         and qreport["full_PMF_file"] == pin(qr), "old Q46 reference identities")
    need(breport["parent_checkpoint"] == pin(parent_raw) and breport["candidate_checkpoint"] == pin(belief_raw)
         and breport["TRAIN_PMF"] == pin(br), "old B17 reference identities")
    shared, source_root = Path(request["shared_tools"]), Path(request["source_root"])
    for filename, ident in c.HELPER_PINS.items():
        c.require_pin(read("helper/"+filename, shared/filename), ident, filename)
    c.require_pin(read("actor_loader", source_root/"actor_loader.py"), c.LOADER_PIN, "Actor loader")
    c.require_pin(read("source_graph", source_root/"reference/source_graph.py"), c.GRAPH_PIN, "full graph")
    for filename in ("legacy_task.py", "joint_task.py", "joint_deploy.py", "graph.py"):
        read("original_source/"+filename, source_root/"reference"/filename)
    freeze = {"schema": "hepta.wsp.fixed-b17-joint-repair-freeze.v1",
              "frozen_unix_ns": time.time_ns(), "source": pin(Path(__file__).read_bytes()),
              "request": pin(request_raw), "protocol": pin(protocol_raw), "inputs": inputs.copy(),
              "B17_delta_norm_squared": str(belief_norm2), "total_stored_L2_squared_budget": "1",
              "remaining_Q_squared_budget": str(1-belief_norm2), "target": TARGET, "target_action": 4,
              "new_holdout_reads": 0, "production_adoption": False}
    freeze_pin = c.save(a.outdir/"FROZEN_BINDING.private.json", freeze)
    c.save(a.outdir/"PROTOCOL.public.json", protocol)

    import io
    import zipfile
    import numpy as np
    import scipy
    from scipy.optimize import linprog
    sys.path.insert(0, str(shared))
    v = module("joint_original_pmf", shared/"verify_actor_and_pmf.py")
    bank, _, _ = v.m.load(Path(request["archive"]))
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        names = [name for name in z.namelist() if name.endswith("reference/ORIGINAL_INPUT_INDEX.private.json")]
        need(len(names) == 1, "one original index")
        index = json.loads(z.read(names[0]))
    counts = Counter()
    loader = module("joint_original_Actor", source_root/"actor_loader.py")
    sources = {name: (source_root/"reference"/name).read_bytes() for name in loader.PINS}
    Policy, legal, argmax, source_receipt = loader.load(np, sources, counts)
    belief_policy = Policy(belief_obj)
    gm = module("joint_original_graph", source_root/"reference/source_graph.py")
    qrefs = {r["world"]: r for r in json.loads(gzip.decompress(qr))}
    brefs = {r["world"]: r for r in json.loads(gzip.decompress(br))}
    worlds = {}
    scores, belief_actions, actual_rows = {}, {}, []
    original_b_changes = {row["feature_ref"]: row["candidate"] for row in bchanges}
    scope_mismatches = []
    for number in range(128):
        world = f"{number:04d}"
        wp = Path(request["train_root"])/"worlds"/(world+".json.gz")
        npz = Path(request["train_root"])/"worlds"/(world+".npz")
        wr, nr = read("TRAIN/"+world+"/world", wp), read("TRAIN/"+world+"/actions", npz)
        need(pin(wr) == index["train_members"]["phases/train/worlds/"+world+".json.gz"], "world pin")
        need(pin(nr) == index["train_members"]["phases/train/worlds/"+world+".npz"], "action pin")
        obj = gm.strict_json(gzip.decompress(wr))
        saved_actions = gm.read_actions(nr, len(obj["states"]), counts)
        graph = gm.parse_world(obj, saved_actions, counts)
        dyn = c.DynamicActions("B17", belief_policy, obj["public"], obj["states"], obj["masks"], legal, argmax, counts)
        for key in sorted(k for k in bank if k.startswith(world+":")):
            i = int(key.split(":")[-1])
            prediction, chosen = dyn.prediction(i, "constraint")
            score = tuple(F(float(value)) for value in prediction["q"])
            need(score[:4] == bank[key]["scores"][:4], "unchanged complete-Actor Q score words")
            expected_b = original_b_changes.get(key, bank[key]["original"])
            if chosen != expected_b:
                scope_mismatches.append({"feature_ref": key, "expected_B17_action": expected_b, "actual": chosen})
            scores[key], belief_actions[key] = score, chosen
            actual_rows.append({"feature_ref": key, "actual_B17_q6_f64le_hex": [c.f64hex(x) for x in prediction["q"]],
                                "actual_B17_action": chosen, "mask": obj["masks"][i],
                                "actual_B17_logit_f64le_hex": c.f64hex(prediction["logit"]),
                                "actual_B17_belief_f64le_hex": c.f64hex(prediction["belief"]),
                                "hidden49_f64le_hex": "".join(c.f64hex(float(h)) for h in bank[key]["h"]),
                                "hidden_source": "pinned original feature bank; encoder and physical fields unchanged"})
        worlds[world] = (obj, graph, dyn)
    need(len(scores) == 1386, "all 1386 actual B17 constraint scores")
    scores_pin = c.packed_save(a.outdir/"ACTUAL_B17_CONSTRAINT_ROWS.private.json.gz", actual_rows)
    desired = dict(belief_actions)
    desired[TARGET] = TARGET_ACTION
    need(belief_actions[TARGET] == 3 and TARGET_ACTION in bank[TARGET]["legal"], "fixed desired stop transition")
    # Compute the complete intended policy distribution BEFORE proposing weights.
    reference_saved, reference_interaction = [], []
    pooled = {name: defaultdict(F) for name in ("E6", "Q46", "B17", "reference")}
    reference_new_states = []
    reference_reached = {}
    for number in range(128):
        world = f"{number:04d}"
        obj, graph, dyn = worlds[world]
        class ReferenceActions:
            def __getitem__(self, i):
                return 4 if f"{world}:physical:{i}" == TARGET else dyn[i]
        pmf, reached = v.forward(graph, ReferenceActions(), counts)
        reference_reached[world] = reached
        baseline_indices = {int(k.split(":")[-1]) for k in bank if k.startswith(world+":")}
        reference_new_states += [f"{world}:physical:{i}" for i in sorted(reached-baseline_indices)]
        parent = c.decode_pmf(brefs[world]["parent"])
        need(parent == c.decode_pmf(qrefs[world]["parent"]), "same archived E6 PMF")
        qonly, bonly = c.decode_pmf(qrefs[world]["candidate"]), c.decode_pmf(brefs[world]["candidate"])
        arms = {"E6": parent, "Q46": qonly, "B17": bonly, "reference": pmf}
        for name, joint in arms.items():
            for key, mass in joint.items():
                pooled[name][key] += mass/128
        interaction = c.signed_interaction(parent, qonly, bonly, pmf)
        reference_interaction.append({"world": world, "signed_joint_interaction": v.encode(interaction)})
        reference_saved.append({"world": world, "reference": v.encode(pmf), "reference_reached": len(reached)})
    reference_metrics = {name: v.metrics(dict(pmf)) for name, pmf in pooled.items()}
    ref_factorial = {key: reference_metrics["reference"][key]-reference_metrics["Q46"][key]
                     -reference_metrics["B17"][key]+reference_metrics["E6"][key]
                     for key in ("mean", "risk", "calls", "J")}
    ref_exact = {"metrics": {name: c.exact_dict(value) for name, value in reference_metrics.items()},
                 "reference_improvement_vs_E6": c.exact_dict(c.improvement(reference_metrics["E6"], reference_metrics["reference"])),
                 "reference_improvement_vs_B17": c.exact_dict(c.improvement(reference_metrics["B17"], reference_metrics["reference"])),
                 "factorial_raw_metric_interaction": c.exact_dict(ref_factorial),
                 "all_128_joint_factorial_interactions_zero": not any(x["signed_joint_interaction"] for x in reference_interaction),
                 "reference_new_states": reference_new_states}
    reference_pin = c.packed_save(a.outdir/"REFERENCE_TRAIN_PMF.private.json.gz", reference_saved)
    ref_exact_pin = c.save(a.outdir/"REFERENCE_EXACT_METRICS.private.json", ref_exact)
    c.packed_save(a.outdir/"REFERENCE_FACTORIAL.private.json.gz", reference_interaction)
    reference_frozen_ns = time.time_ns()
    c.save(a.outdir/"REFERENCE_FROZEN.public.json", {
        "schema": "hepta.wsp.joint-repair-reference-before-LP.v1", "frozen_unix_ns": reference_frozen_ns,
        "PMF": reference_pin, "exact_metrics": ref_exact_pin, "constraint_scores": scores_pin,
        "full_Actor_calls_at_freeze": counts["complete_Actor_calls"], "complete_PMFs_at_freeze": counts["complete_world_PMFs"]})

    dim = 147
    matrix, rhs, meta, fixed_obstructions = [], [], [], []
    for key in sorted(bank):
        target, item, score = desired[key], bank[key], scores[key]
        h = np.asarray([float(value) for value in item["h"]])
        for other in item["legal"]:
            if other == target:
                continue
            gap = score[target]-score[other]
            strict = other < target
            if target not in (1,2,3) and other not in (1,2,3):
                if not (gap > 0 if strict else gap >= 0):
                    fixed_obstructions.append({"feature_ref": key, "target": target, "competitor": other, "gap": str(gap)})
                continue
            margin = TARGET_MARGIN if key == TARGET else min(gap/1024, RESERVE) if gap > 0 else F()
            row = np.zeros(2*dim)
            if other in (1,2,3):
                row[(other-1)*49:other*49] += h
            if target in (1,2,3):
                row[(target-1)*49:target*49] -= h
            matrix.append(row)
            rhs.append(float(gap-margin))
            meta.append({"feature_ref": key, "target": target, "competitor": other,
                         "actual_B17_gap": str(gap), "required_margin": str(margin), "strict_argmax": strict})
    for j in range(dim):
        for sign in (-1,1):
            row = np.zeros(2*dim)
            row[j], row[dim+j] = sign, -1
            matrix.append(row)
            rhs.append(0.)
    c.packed_save(a.outdir/"ACTUAL_CONSTRAINTS_META.private.json.gz", meta)
    lp_case = {"LP_calls": 0, "minimum_L1_proposal_only": True, "numeric_infeasibility_is_not_exact_proof": True,
               "fixed_terminal_obstructions": fixed_obstructions, "source_scope_mismatches": scope_mismatches,
               "dimension": 147, "LP_variables": 294, "LP_rows": len(matrix),
               "actual_B17_terminal_scores_used": True, "old_terminal_scores_reused": False}
    candidate_obj = None
    proposed_norm = None
    affine_violations = []
    stored_qnorm = None
    lp_started_ns = time.time_ns()
    if not fixed_obstructions and not scope_mismatches:
        objective = np.r_[np.zeros(dim), np.ones(dim)]
        begin = time.process_time()
        lp = linprog(objective, A_ub=np.asarray(matrix), b_ub=np.asarray(rhs),
                     bounds=[(None,None)]*dim+[(0,None)]*dim, method="highs",
                     options={"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9})
        lp_case.update({"LP_calls": 1, "LP_status": int(lp.status), "LP_message": lp.message,
                        "LP_CPU_seconds": time.process_time()-begin})
        if lp.success:
            old = np.asarray([parent_obj["network"]["w2"][i]+[parent_obj["network"]["b2"][i]] for i in range(3)])
            stored = np.asarray(old+lp.x[:147].reshape(3,49), dtype="<f8")
            delta = [[F(float(stored[i,j]))-F(float(old[i,j])) for j in range(49)] for i in range(3)]
            stored_qnorm = sum((x*x for row in delta for x in row), F())
            proposed_norm = belief_norm2+stored_qnorm
            candidate_obj = copy.deepcopy(belief_obj)
            for i in range(3):
                candidate_obj["network"]["w2"][i] = stored[i,:48].tolist()
                candidate_obj["network"]["b2"][i] = float(stored[i,48])
            need(c.norm2(parent_obj, candidate_obj) == proposed_norm, "stored combined norm identity")
            for key, item in bank.items():
                adjusted = list(scores[key])
                for i in range(3):
                    adjusted[i+1] += sum((d*h for d,h in zip(delta[i], item["h"])), F())
                chosen = min(item["legal"], key=lambda j:(-adjusted[j],j))
                if chosen != desired[key]:
                    affine_violations.append({"feature_ref": key, "expected": desired[key], "actual": chosen})
            lp_case.update({"stored_Q_L1": str(sum((abs(x) for row in delta for x in row),F())),
                            "stored_Q_L2_squared": str(stored_qnorm), "stored_total_L2_squared": str(proposed_norm),
                            "stored_total_L2_display": math.sqrt(float(proposed_norm)),
                            "within_original_total_budget": proposed_norm <= 1,
                            "changed_Q_F64_words": sum(x != 0 for row in delta for x in row),
                            "changed_total_F64_words": c.changed_words(parent_obj, candidate_obj),
                            "exact_affine_action_violations": len(affine_violations)})
            proposal = {"LP_solution_F64": lp.x.tolist(), "actual_Q_3x49_F64le_hex": stored.tobytes().hex(),
                        "stored_exact_Q_deltas": [[str(x) for x in row] for row in delta],
                        "exact_affine_action_violations": affine_violations}
            c.save(a.outdir/"PROPOSAL.private.json", proposal)
            candidate_pin = c.packed_save(a.outdir/"CANDIDATE.private.json.gz", candidate_obj)
            lp_case["candidate_checkpoint"] = candidate_pin
            lp_case["candidate_canonical_json_sha256"] = hashlib.sha256(canonical(candidate_obj)).hexdigest()
    c.save(a.outdir/"LP_RESULT.public.json", lp_case)

    validation = {"performed": False, "reason": "no admitted stored proposal"}
    candidate_pooled = defaultdict(F)
    actual_candidate_saved, actual_changes, violations, all_rows = [], [], [], []
    new_candidate_states = []
    world_pmf_mismatches = []
    if candidate_obj is not None and proposed_norm <= 1:
        candidate_policy = Policy(candidate_obj)
        for number in range(128):
            world = f"{number:04d}"
            obj, graph, bdyn = worlds[world]
            dyn = c.DynamicActions("joint_candidate", candidate_policy, obj["public"], obj["states"], obj["masks"],
                                   legal, argmax, counts)
            baseline_keys = sorted(key for key in bank if key.startswith(world+":"))
            # Full Actor validation of every intended preserved row, not just its on-policy subset.
            for key in baseline_keys:
                i = int(key.split(":")[-1])
                prediction, chosen = dyn.prediction(i, "constraint_validation")
                bpred, ba = bdyn.prediction(i, "diagnostic")
                need(c.f64hex(prediction["belief"]) == c.f64hex(bpred["belief"])
                     and prediction["q"][4:] == bpred["q"][4:]
                     and prediction["mass"] == bpred["mass"] and prediction["bank"] == bpred["bank"],
                     "fixed actual B17 belief and physical prediction")
                if chosen != desired[key]:
                    violations.append({"feature_ref": key, "expected": desired[key], "actual": chosen})
                if chosen != ba:
                    actual_changes.append({"feature_ref": key, "B17": ba, "candidate": chosen,
                                           "tick": obj["states"][i]["tick"]})
            pmf, reached = v.forward(graph, dyn, counts)
            reference_pmf = c.decode_pmf(reference_saved[number]["reference"])
            if pmf != reference_pmf:
                world_pmf_mismatches.append(world)
            basis = {int(key.split(":")[-1]) for key in baseline_keys}
            new_candidate_states += [f"{world}:physical:{i}" for i in sorted(reached-basis)]
            for i in sorted(set(dyn.cache)|reached):
                prediction, chosen = dyn.prediction(i, "diagnostic")
                key = f"{world}:physical:{i}"
                all_rows.append({"feature_ref": key, "actual_action": chosen, "desired_action": desired.get(key),
                                 "actual_reached": i in reached,
                                 "actual_q6_f64le_hex": [c.f64hex(x) for x in prediction["q"]]})
            for key, mass in pmf.items():
                candidate_pooled[key] += mass/128
            actual_candidate_saved.append({"world": world, "candidate": v.encode(pmf),
                                           "candidate_reached": len(reached),
                                           "reference_reached": len(reference_reached[world]),
                                           "new_candidate_states": sorted(reached-basis)})
        actual_metrics = v.metrics(dict(candidate_pooled))
        actual_gains = c.improvement(reference_metrics["E6"], actual_metrics)
        realized = not (violations or world_pmf_mismatches or new_candidate_states)
        validation = {"performed": True, "actual_policy_realizes_reference": realized,
                      "actual_action_violations": violations, "new_candidate_states": new_candidate_states,
                      "world_PMF_mismatches_vs_reference": world_pmf_mismatches,
                      "actual_changes_vs_B17": actual_changes,
                      "candidate_metrics": c.exact_dict(actual_metrics),
                      "candidate_improvements_vs_E6": c.exact_dict(actual_gains),
                      "candidate_improvements_vs_B17": c.exact_dict(c.improvement(reference_metrics["B17"], actual_metrics)),
                      "candidate_improvements_display": c.display_dict(actual_gains),
                      "TRAIN_four_metric_condition_passed": all(x >= 0 for x in actual_gains.values()) and actual_gains["J"] > 0}
        validation["candidate_PMF"] = c.packed_save(a.outdir/"ACTUAL_CANDIDATE_TRAIN_PMF.private.json.gz", actual_candidate_saved)
        validation["actual_rows"] = c.packed_save(a.outdir/"ACTUAL_CANDIDATE_ROWS.private.json.gz", all_rows)
        c.save(a.outdir/"VALIDATION.private.json", validation)
    for entry in inputs.values():
        need(pin(Path(entry["path"]).read_bytes()) == {k: entry[k] for k in ("bytes","sha256")}, "input unchanged")
    c.save(a.outdir/"INPUT_IDENTITIES.private.json", inputs)
    result = {
        "schema": "hepta.wsp.fixed-b17-joint-Q-repair.v1", "execution_completed": True,
        "source": protocol["source"], "frozen_binding": freeze_pin, "source_receipt": source_receipt,
        "reference_frozen_unix_ns": reference_frozen_ns, "LP_started_unix_ns": lp_started_ns,
        "reference_frozen_before_LP": reference_frozen_ns <= lp_started_ns,
        "counts": dict(counts), "actual_constraint_rows": len(actual_rows),
        "constraint_source": "1386 fresh original full NumpyPolicy B17 predictions; pinned encoder hidden features",
        "target": TARGET, "target_action": TARGET_ACTION, "fixed_B17_word_changes": 17,
        "fixed_B17_squared_norm": str(belief_norm2), "total_squared_norm_budget": "1",
        "LP": lp_case, "actual_validation_performed": validation["performed"],
        "actual_policy_realizes_reference": validation.get("actual_policy_realizes_reference", False),
        "actual_action_violation_count": len(validation.get("actual_action_violations",[])),
        "actual_changes_vs_B17": validation.get("actual_changes_vs_B17",[]),
        "new_candidate_states": validation.get("new_candidate_states",[]),
        "world_PMF_mismatches_vs_reference": validation.get("world_PMF_mismatches_vs_reference",[]),
        "reference_improvement_vs_E6_display": c.display_dict(c.improvement(reference_metrics["E6"],reference_metrics["reference"])),
        "reference_improvement_vs_B17_display": c.display_dict(c.improvement(reference_metrics["B17"],reference_metrics["reference"])),
        "reference_joint_PMF_factorial_zero_all_worlds": ref_exact["all_128_joint_factorial_interactions_zero"],
        "reference_factorial_metric_interaction": c.exact_dict(ref_factorial),
        "actual_improvement_vs_E6_display": validation.get("candidate_improvements_display"),
        "TRAIN_four_metric_condition_passed": validation.get("TRAIN_four_metric_condition_passed", False),
        "no_stored_budget_increase": True, "inputs_unchanged": True,
        "new_holdout_reads": 0, "new_worlds": 0, "new_training_steps": 0, "new_HIA_calls": 0,
        "population_quality_proven": False, "production_adoption": False,
        "scope": "one fixed minimum-L1 Q proposal under stored total L2 budget; finite original TRAIN learned-law evidence only",
        "numpy": np.__version__, "scipy": scipy.__version__, "python": sys.version,
        "internal_CPU_seconds": time.process_time()-cpu, "wall_seconds": time.perf_counter()-start,
    }
    c.save(a.outdir/"RESULT.public.json", result)
    print(json.dumps({"execution_completed": True, "LP_status": lp_case.get("LP_status"),
                      "within_budget": lp_case.get("within_original_total_budget"),
                      "actual_validation": validation["performed"],
                      "realized": result["actual_policy_realizes_reference"], "counts": dict(counts),
                      "candidate_improvement": result["actual_improvement_vs_E6_display"],
                      "reference_improvement": result["reference_improvement_vs_E6_display"]}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
