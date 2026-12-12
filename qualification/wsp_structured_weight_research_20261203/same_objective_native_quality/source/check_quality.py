"""All fixed proposals: native ISA, complete source49 and exact policy values.

No candidate, iteration or graph is selected after seeing its quality. Native
value acceptance is separate from the stricter original compiled-family test.
The latter never turns a sufficient-family failure into global infeasibility.
"""
from fractions import Fraction as F
import copy
import importlib.util
import json
from pathlib import Path
import struct
import sys


def load_module(name, path, pin, H):
    raw = path.read_bytes()
    H.need({"bytes": len(raw), "sha256": H.sha(raw)} == pin, "fixed checker module")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare_world(path, expected, H, R, S, work):
    request = H.parse((path / "REQUEST.private.json").read_bytes())
    parent_raw = (path.parent / "ORIGINAL.MODEL.json").read_bytes()
    H.need(request["anchor"] == {"sha256": H.sha(parent_raw), "bytes_hex": parent_raw.hex()}, "complete original anchor")
    gate = request["gate"]
    H.need(gate["minimum_gain_word"] == "0000000000000000" and gate["require_all_states_nondecreasing"] is True,
           "original strict root and all-state gate")
    graph = H.parse((path / "GRAPH.json").read_bytes())
    n = len(graph["states"])
    H.need(n == expected["states"] and len(gate["state_ids"]) == n, "complete original graph extent")
    hidden_raw = (path / "ORIGINAL_H.f64le").read_bytes()
    hidden = list(struct.iter_unpack("<49Q", hidden_raw))
    logits = list(struct.iter_unpack("<4Q", (path / "ORIGINAL_KEEP_logits.f64le").read_bytes()))
    scores = list(struct.iter_unpack("<6Q", (path / "ORIGINAL_KEEP_scores.f64le").read_bytes()))
    saved_actions = list(struct.unpack("<" + "q" * n, (path / "ORIGINAL_KEEP_actions.i64le").read_bytes()))
    H.need(len(hidden) == len(logits) == len(scores) == n, "complete retained source49 evidence")
    parent = H.parse(parent_raw)
    original = H.head(parent)
    legal = S.masks(graph)
    policy, terminal, trace = S.readout(original, hidden, logits, scores, legal, R, H, work, True)
    H.need(policy == saved_actions, "complete independently rebuilt original policy")
    before = H.exact_dp(graph, policy, work)
    goal, advantages, bound = S.derive_goal(graph, policy, terminal, before, gate["state_ids"], H, work)
    H.need(goal["available"] is True and bound > 0, "same original available strict sufficient family")
    return {"original_request": request, "parent_raw": parent_raw, "parent": parent, "original": original,
            "gate": gate, "graph": graph, "hidden_raw": hidden_raw, "hidden": hidden,
            "logits": logits, "scores": scores, "legal": legal, "policy": policy,
            "before": before, "parent_trace": trace, "parent_values_trace": H.value_trace(before, gate["state_ids"]),
            "goal": goal, "advantages": advantages, "root_bound": bound}


def check_point(root, output, material, item, d, protocol, H, R, S, work):
    tag = item["tag"]
    request_raw = (output / "requests" / (tag + ".json")).read_bytes()
    H.need({"bytes": len(request_raw), "sha256": H.sha(request_raw)} == item["request"], "complete captured native request")
    request = H.parse(request_raw)
    parent_raw = material["parent_raw"]
    anchor = {"sha256": H.sha(parent_raw), "bytes_hex": parent_raw.hex()}
    program = [{"target": "readout", "rect": [0, 3, 0, 49],
                "operation": {"opcode": "add", "alpha_word": "3ff0000000000000", "delta_words": d["point_words"]}}]
    H.need(request == {"operation": "transact_neuron_charge244", "parent": anchor, "anchor": anchor,
                       "program": program, "gate": material["gate"]}, "one immutable predeclared point and original gate")
    report_raw = (output / "logs" / (tag + ".stdout")).read_bytes()
    report = H.verify_raw_payload(report_raw)
    H.need(report["request_sha256"] == H.sha(request_raw)
           and report["named_source_binding_sha256"] == protocol["native_source_binding_sha256"]
           and report["named_source_binding_is_complete_execution_closure"] is False,
           "actual native request/source binding")
    H.need(report["schema"] == "hepta.weight.native-transaction.v1"
           and report["family"] == "hepta_neuron_f64_charge_column_and_head"
           and report["session_parent_sha256"] == report["anchor_checkpoint_sha256"] == H.sha(parent_raw),
           "complete actual parent, anchor and transaction family")
    for flag in ("production_eligible", "source_modified", "durable_receipt", "live_pointer_changed", "interruption_recovery_verified"):
        H.need(report[flag] is False, "native scope: " + flag)
    H.need(report["gradient_steps"] == 0 and report["optimizer_steps"] == 0,
           "transaction has no hidden optimization; external first-order costs remain separate")
    candidate, original, proposed = H.apply_one_add(material["parent"], program, R, work)
    H.need([R.word_hex(w) for w in proposed[:147]] == d["independent_RN_stored_Q147_words"]
           and original == material["original"], "actual-program RN storage agrees with prior complete exact diagnostics")
    H.need(report["instructions"] == [{"index": 0, "opcode": "ADD", "target": "readout",
                                      "changed_words": sum(a != b for a, b in zip(original, proposed)),
                                      "changed_numeric": sum(H.exact(a) != H.exact(b) for a, b in zip(original, proposed))}],
           "exact single ISA and changed-word accounting")
    norm = sum(((H.exact(b) - H.exact(a)) ** 2 for a, b in zip(original, proposed)), F(0))
    radius = sum((H.exact(w) ** 2 for w in original[:147]), F(0)) / 4
    within = norm <= radius
    H.need(within == d["original_R0_pass"]
           and norm == H.unscalar(d["stored_delta_squared_norm"])
           and radius == H.unscalar(d["original_R0_squared"]), "exact original radius identity")
    budget = report["candidate_budget"]
    H.need(H.unscalar(budget["head_anchor_squared_distance"]) == norm
           and H.unscalar(budget["head_budget_squared"]) == radius
           and H.unscalar(budget["structure_anchor_squared_distance"]) == 0
           and H.unscalar(budget["combined_anchor_squared_distance"]) == norm
           and H.unscalar(report["candidate_parent_squared_distance"]) == norm
           and report["anchor_budget_pass"] == budget["head_budget_pass"] == within
           and budget["structure_budget_pass"] is True, "native whole-budget equality")
    H.need(report["noneditable_complete_model_semantics_preserved"] is True, "all protected parameters preserved")
    final_raw = bytes.fromhex(report["final_checkpoint_hex"])
    H.need(H.sha(final_raw) == report["final_sha256"], "full retained final bytes")
    gate = report["gate"]
    # Every current fixed point passed R0, but this preserves an explicit budget
    # refusal branch if an independently bound future fixed set does not.
    if not within:
        H.need(gate is None and report["error"] == "candidate exceeds an exact full-family anchor budget"
               and report["accepted"] is False and final_raw == parent_raw
               and report["rollback_words_verified"] is True
               and report["rollback_complete_source_bytes_verified"] is True,
               "exact budget refusal preserves complete parent")
        return {"tag": tag, "budget_pass": False, "full_value_gate_exercised": False,
                "native_value_accepted": False, "strict_family_accept": False,
                "complete_rollback_verified": True}
    H.need(report["error"] is None and type(gate) is dict, "registered value gate fully executed")
    n = len(material["policy"])
    H.need(gate["kind"] == "f64_native_full_hidden_exact_ndu"
           and gate["parent_hidden_f64_le_sha256"] == gate["candidate_hidden_f64_le_sha256"] == H.sha(material["hidden_raw"])
           and gate["candidate_hidden_reused_from_current_parent"] is True,
           "new complete native H49 equals retained original words")
    H.need(gate["hidden_forwards"] == n and gate["head_forwards"] == 2 * n
           and gate["exact_policy_evaluations"] == 2, "actual native full work counts")
    H.need(gate["candidate_charge_column_is_canonical_zero"] is False
           and gate["candidate_conditional_x3_invariance"] is False, "original charge state representation")
    for key in ("graph_sha256", "feature_sha256", "state_order_sha256", "feature_binding_sha256"):
        H.need(gate[key] == material["gate"][key], "original evidence identity: " + key)
    for key in ("feature_origin_verified_here", "physics_feature_construction_verified_here", "independent_holdout_verified"):
        H.need(gate[key] is False, "no unsupported actual data claim: " + key)
    for key in ("hidden_forward_verified_here", "full_network_forward_verified_here", "candidate_actions_from_native_candidate_model"):
        H.need(gate[key] is True, "actual model forward obligation: " + key)
    H.need(gate["parent_actions"] == material["policy"]
           and gate["parent_logit_score_trace_sha256"] == material["parent_trace"]
           and gate["parent_exact_values_trace_sha256"] == material["parent_values_trace"],
           "all independently reconstructed baseline actions, scores and exact values")
    policy, terminals, trace = S.readout(proposed, material["hidden"], material["logits"], material["scores"],
                                        material["legal"], R, H, work, False)
    H.need(policy == gate["candidate_actions"] and trace == gate["candidate_logit_score_trace_sha256"],
           "complete independently reconstructed candidate source49 actions and logits")
    after = H.exact_dp(material["graph"], policy, work)
    ids = material["gate"]["state_ids"]
    H.need(H.value_trace(after, ids) == gate["candidate_exact_values_trace_sha256"], "all candidate exact values")
    before = material["before"]
    gains = [q - p for p, q in zip(before, after)]
    root_index = material["graph"]["initial"]
    negative = [i for i, value in enumerate(gains) if value < 0]
    positive = sum(value > 0 for value in gains)
    equal = sum(value == 0 for value in gains)
    H.need([item["state_index"] for item in gate["negative_states"]] == negative
           and gate["positive_states"] == positive and gate["equal_states"] == equal, "complete all-state value-floor classification")
    for entry in gate["negative_states"]:
        i = entry["state_index"]
        H.need(entry["state_id"] == ids[i] and H.unscalar({k: entry[k] for k in ("coefficient_hex", "exponent")}) == gains[i],
               "exact negative state witness")
    for key, value in (("parent_root_value", before[root_index]), ("candidate_root_value", after[root_index]), ("root_gain", gains[root_index])):
        H.need(H.unscalar(gate[key]) == value, "exact root value: " + key)
    expected = gains[root_index] > 0 and not negative
    H.need(gate["strict_root_gain"] == (gains[root_index] > 0)
           and gate["all_states_nondecreasing"] == (not negative)
           and gate["require_all_states_nondecreasing"] is True
           and gate["accepted"] == report["accepted"] == expected, "unchanged exact native value decision")
    family = material["goal"]
    outside = [i for i, action in enumerate(policy)
               if not family["safe_masks"][i] & (1 << action)
               or (family["required_actions"][i] is not None and family["required_actions"][i] != action)]
    P_pass = d["polytopes"]["P"]["stored_primal_feasible"]
    if P_pass:
        H.need(not outside and gains[root_index] >= material["root_bound"] and expected,
               "original P-feasible candidate must fulfill source49 strict-family/value implication")
    if expected:
        H.need(H.typed(H.parse(final_raw)) == H.typed(candidate)
               and report["final_sha256"] == report["candidate_sha256"]
               and report["outcome"] == "accepted_on_supplied_evidence"
               and report["rollback_words_verified"] is None and report["rollback_complete_source_bytes_verified"] is None,
               "accepted complete candidate, protected tree and all actual storage words")
    else:
        H.need(final_raw == parent_raw and report["final_sha256"] == H.sha(parent_raw)
               and report["outcome"] == "rejected_and_restored"
               and report["rollback_words_verified"] is True
               and report["rollback_complete_source_bytes_verified"] is True,
               "complete-byte actual rejection rollback")
    profile = report["numeric_profile"]
    H.need(profile == protocol["numeric_profile"], "same qualified F64 arithmetic profile")
    values = {"parent": [H.scalar(x) for x in before], "candidate": [H.scalar(x) for x in after]}
    value_path = output / "checked_values" / (tag + ".json")
    value_path.parent.mkdir(exist_ok=True)
    raw_values = H.canonical(values) + b"\n"
    with value_path.open("xb") as f:
        f.write(raw_values)
        f.flush()
        import os
        os.fsync(f.fileno())
    H.need(value_path.read_bytes() == raw_values, "complete independent value-vector retention")
    return {"tag": tag, "world": d["world"], "algorithm": d["algorithm"], "step": d["step"],
            "budget_pass": True, "original_P_pass": P_pass,
            "native_value_accepted": expected, "strict_family_accept": P_pass and expected and not outside,
            "native_does_not_claim_it_checked_external_P": True,
            "strict_family_membership_violations": outside,
            "full_value_gate_exercised": True,
            "root_gain": H.scalar(gains[root_index]), "root_gain_display": float(gains[root_index]),
            "positive_states": positive, "equal_states": equal, "negative_states": negative,
            "action_changes": sum(a != b for a, b in zip(material["policy"], policy)),
            "original_family_root_lower_bound": H.scalar(material["root_bound"]),
            "candidate_sha256": report["candidate_sha256"], "final_sha256": report["final_sha256"],
            "complete_rollback_verified": not expected,
            "independent_candidate_serialized_SHA_claimed_if_rejected": False,
            "native_hidden_rows": n, "native_head_rows": 2 * n, "native_DP_calls": 2,
            "independent_values": {"bytes": len(raw_values), "sha256": H.sha(raw_values)},
            "report": {"bytes": len(report_raw), "sha256": H.sha(report_raw)}}


def main():
    if len(sys.argv) != 4:
        raise ValueError("checker frozen-protocol protocol-sha owner-output")
    pp, out = Path(sys.argv[1]), Path(sys.argv[3])
    raw = pp.read_bytes()
    import hashlib
    if hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("frozen protocol identity")
    p = json.loads(raw)
    root = pp.parent
    # This initial source is a qualified pure module, never its legacy main.
    helper = root / "legacy_helpers_v1.py"
    hb = helper.read_bytes()
    if {"bytes": len(hb), "sha256": hashlib.sha256(hb).hexdigest()} != p["sources"][helper.name]:
        raise ValueError("original helper identity")
    spec = importlib.util.spec_from_file_location("exact_legacy_helpers", helper)
    H = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(H)
    R = load_module("qualified_RN", root / "q147_catalogue_reader.py", p["sources"]["q147_catalogue_reader.py"], H)
    S = load_module("qualified_strict_pure_reference", root / "reference_strict_v1.py", p["sources"]["reference_strict_v1.py"], H)
    work = {key: 0 for key in ["independent_isa_rne_mul", "independent_isa_rne_add",
        "independent_exact_dp_calls", "independent_exact_dp_states", "independent_exact_dp_edge_terms",
        "independent_readout_rne_mul", "independent_readout_rne_add", "independent_q_score_rows",
        "independent_cover_action_rows", "independent_cover_edge_terms", "independent_bfs_visited_states",
        "independent_bfs_examined_edge_terms", "independent_strict_bound_edge_products"]}
    diagnostics = H.parse((out / "GRADIENT_EXACT_DIAGNOSTICS.private.json").read_bytes())
    manifest = H.parse((out / "NATIVE_REQUEST_MANIFEST.json").read_bytes())
    H.need(len(diagnostics["results"]) == len(manifest["requests"]) == 24, "complete fixed 24 proposals")
    inputs = Path(p["original_inputs_root"])
    results = []
    cache = {}
    for expected in p["worlds"]:
        cache[expected["name"]] = prepare_world(inputs / expected["name"], expected, H, R, S, work)
    for item, d in zip(manifest["requests"], diagnostics["results"]):
        H.need(item["tag"] == d["world"] + "__" + d["algorithm"] + "__" + str(d["step"]), "fixed original enumeration")
        result = check_point(root, out, cache[d["world"]], item, d, p, H, R, S, work)
        results.append(result)
        # Every completed point survives an eventual later checker failure.
        one = out / "checked_points" / (item["tag"] + ".json")
        one.parent.mkdir(exist_ok=True)
        with one.open("xb") as f:
            f.write(H.canonical(result) + b"\n")
            f.flush()
            import os
            os.fsync(f.fileno())
    final = {"status": "COMPLETE_ALL24_ACTUAL_NATIVE_ISA_VALUE_AND_ROLLBACK_CHECKS", "results": results,
             "work": work, "new_native_transactions": 24, "new_QR_calls": 0,
             "new_optimizer_calls": 0, "new_graphs": 0,
             "shared_single_candidate_claim": False,
             "quality_selection_after_outcomes": False,
             "native_value_accepts": sum(x["native_value_accepted"] for x in results),
             "strict_original_family_accepts": sum(x["strict_family_accept"] for x in results),
             "native_rejections_with_complete_rollback": sum(x["complete_rollback_verified"] for x in results)}
    raw_final = (json.dumps(final, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    target = out / "QUALITY_RESULT.json"
    with target.open("xb") as f:
        f.write(raw_final)
        f.flush()
        import os
        os.fsync(f.fileno())
    H.need(target.read_bytes() == raw_final, "complete quality result readback")
    print(json.dumps({"status": final["status"], "native_value_accepts": final["native_value_accepts"],
                      "strict_original_family_accepts": final["strict_original_family_accepts"], "work": work,
                      "result": {"bytes": len(raw_final), "sha256": H.sha(raw_final)}}))


if __name__ == "__main__":
    main()
