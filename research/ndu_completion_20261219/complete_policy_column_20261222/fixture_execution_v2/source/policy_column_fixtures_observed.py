"""Small semantic fixtures. Synthetic records only; no decoder or model execution."""
import copy
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy_column_export import export_column, export_for_exact_solver
from policy_column_math import ColumnError, Q160, Work
from policy_column_information_fixtures import attach_information, run_information_fixtures

def h(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")

def request(policy, law):
    p, l = encode(policy), encode(law)
    return p, l, hashlib.sha256(p).hexdigest(), hashlib.sha256(l).hexdigest()

def common():
    value = {k: h(k) for k in ("source_sha", "model_sha", "target_sha",
             "objective_sha", "task_sha", "validator_sha", "cost_registry_sha")}
    value.update(model_id="fixture.model", target_id="fixture.target",
                 eta_bits="4014000000000000", required_mask=3,
                 model_budget_units=4, horizon=1, evidence_scope="synthetic_fixture")
    return value

def charge(node, mac):
    return {"kind": "physical_forward_mac", "physical_mac": mac,
            "modeled_units": 1, "receipt_sha": h("cost:" + node)}

def base(interval=False):
    s = common()
    contexts = [{"id": k, "input_sha": h("input:" + k),
                 "initial_observation_digest": h("initial:" + k),
                 "weight_count": 1, "weight_total": 2, "root": root}
                for k, root in (("A", "r"), ("B", "b"))]
    r = {"id": "r", "state_id": "s0", "state_index": 0, "kind": "refine",
         "action_id": "a0", "action_index": 0, "cost": charge("r", 2),
         "estimate_digest": h("law"),
         "children": [{"atom_id": "left", "child": "l"},
                      {"atom_id": "right", "child": "u"}]}
    nodes = [r]
    for nid, state, index, mac in (("l", "s1", 1, 4), ("u", "s2", 2, 6),
                                   ("b", "s3", 3, 5)):
        value = {"scale_bits": 160, "lo": str(Q160 - 1), "hi": str(Q160 + 1)} if interval else ["1", "1"]
        moment = {"kind": "saved_interval160" if interval else "exact_rational_reference",
                  "value": value, "return_q32": 0, "eta_bits": s["eta_bits"],
                  "target_sha": s["target_sha"], "verifier_source_sha": h("fixture.reference"),
                  "verifier_receipt_sha": h("fixture.zero-return:" + nid)}
        nodes.append({"id": nid, "state_id": state, "state_index": index, "kind": "emit", "action_id": "emit",
                      "cost": charge(nid, mac), "terminal_return_q32": 0,
                      "moment": moment, "completion": {}, "owner_trace": []})
    p = {"schema": "hepta.policy-column.full-tree.v2", "policy_id": "fixture.policy",
         "scope": s, "initial_mac": 1, "initial_cost_receipt_sha": h("initial.cost"),
         "path_budget_mac": 9, "contexts": contexts, "nodes": nodes}
    atoms = []
    for aid, target, count in (("left", "s1", 3), ("right", "s2", 1)):
        atoms.append({"id": aid, "next_state_id": target, "net_reward_q32": 0,
                      "count": count, "sources": [
                          {"sample_id": aid + str(i), "evidence_digest": h(aid + str(i))}
                          for i in range(count)]})
    law = {"schema": "hepta.policy-column.joint-counts.v2", "scope": copy.deepcopy(s),
           "entries": [{"state_id": "s0", "action_id": "a0", "estimate_digest": h("law"),
                        "sample_count": 4, "atoms": atoms}]}
    by_id = {n["id"]: n for n in nodes}
    for session, cid, path in ((1, "A", ["r", "l"]), (2, "A", ["r", "u"]),
                               (3, "B", ["b"])):
        context = next(c for c in contexts if c["id"] == cid)
        leaf = by_id[path[-1]]
        config = {"session_id": session, "task_digest": s["task_sha"],
                  "validator_digest": s["validator_sha"],
                  "initial_state": by_id[path[0]]["state_index"],
                  "initial_observation_digest": context["initial_observation_digest"]}
        evidence = {"session_id": session, "version": len(path),
                    "task_digest": s["task_sha"], "validator_digest": s["validator_sha"],
                    "output_digest": h("output:" + str(session))}
        current = {"session_id": session, "version": 0, "state": config["initial_state"],
                   "remaining_refinements": 1, "remaining_units": 4,
                   "observation_digest": config["initial_observation_digest"]}
        trace = []
        for i, nid in enumerate(path):
            node = by_id[nid]
            action = {"kind": "Refine", "index": 0} if node["kind"] == "refine" else {"kind": "Emit"}
            decision = {"before": copy.deepcopy(current), "version": i + 1,
                        "action": action, "value_bits": "0000000000000000", "cost_units": 1}
            current["version"] += 1
            current["remaining_units"] -= 1
            if node["kind"] == "refine":
                current["remaining_refinements"] -= 1
                current["state"] = by_id[path[i + 1]]["state_index"]
                current["observation_digest"] = h("observed:" + str(session))
                observation = {"kind": "Refinement", "version": i + 1,
                               "next_state": current["state"],
                               "observation_digest": current["observation_digest"]}
            else:
                observation = {"kind": "Emission", "evidence": copy.deepcopy(evidence)}
            trace.append({"node_id": nid, "decision": decision, "observation": observation,
                          "after": copy.deepcopy(current), "physical_cost": {
                              "kind": "physical_forward_mac", "mac": node["cost"]["physical_mac"],
                              "receipt_sha": node["cost"]["receipt_sha"]}})
        leaf["owner_trace"] = trace
        leaf["completion"] = {"phase": "Sealed", "config": config, "snapshot": current,
            "evidence": evidence, "decoder": {"completed": True, "required_mask": 3,
            "completed_mask": 3, "output_digest": evidence["output_digest"],
            "validator_digest": s["validator_sha"], "receipt_sha": h("decoder:" + str(session))}}
    attach_information(p, law)
    return p, law

def run(progress=None):
    results = []
    def begin(name):
        if progress is not None:
            progress("start", {"name": name})
    def record(row):
        results.append(row)
        if progress is not None:
            progress("return", row)
    def positive(name, check):
        begin(name)
        check()
        record({"name": name, "outcome": "return"})
    def rejected(name, expected, mutate, interval=False, solver=False):
        begin(name)
        p, l = base(interval)
        mutate(p, l)
        try:
            call = export_for_exact_solver if solver else lambda xs: export_column(*xs[0])
            call([request(p, l)])
        except ColumnError as exc:
            assert exc.code == expected, (name, exc.code, expected)
            record({"name": name, "outcome": "specified_reject", "code": exc.code})
        else:
            raise AssertionError((name, "missing_rejection"))

    def exact():
        p, l = base()
        c = export_column(*request(p, l))
        assert c["root_moment"] == {"kind": "exact_rational_reference", "value": ["1", "1"]}
        assert c["expected_physical_mac"] == ["27", "4"]
        assert c["maximum_path_physical_mac"] == 9
        assert [x["physical_mass"] for x in c["leaf_paths"]] == [["3", "8"], ["1", "8"], ["1", "2"]]
        assert c["authority"] == "deny_all" and not c["numeric_verifier_or_decoder_authentication_performed"]
    positive("exact_full_policy_same_physical_law", exact)

    def interval():
        p, l = base(True)
        original = [copy.deepcopy(n["moment"]) for n in p["nodes"] if n["kind"] == "emit"]
        c = export_column(*request(p, l))
        assert c["root_moment"]["value"] == {"scale_bits": 160, "lo": str(Q160 - 1), "hi": str(Q160 + 1)}
        assert [x["evidence"] for x in c["original_leaf_moment_evidence"]] == original
    positive("interval160_original_words_preserved", interval)

    def solver():
        p, l = base()
        rows, columns = export_for_exact_solver([request(p, l)])
        assert str(rows[0][1]) == "1" and str(rows[0][2]) == "27/4" and len(columns) == 1
    positive("exact_reference_solver_adapter", solver)

    rejected("drop_positive_joint_branch", "incomplete_joint_support",
             lambda p, l: p["nodes"][0]["children"].pop())
    rejected("break_pairing", "paired_reward_successor_binding",
             lambda p, l: l["entries"][0]["atoms"][0].update(next_state_id="s2"))
    rejected("reward_moment_binding", "moment_return_binding",
             lambda p, l: l["entries"][0]["atoms"][0].update(net_reward_q32=1))
    rejected("physical_tail_over_budget_mean_still_feasible", "path_budget_violation",
             lambda p, l: p.update(path_budget_mac=8))
    rejected("tilted_cost", "tilted_or_modeled_cost_not_physical",
             lambda p, l: p["nodes"][0]["cost"].update(kind="tilted_expected_cost"))
    rejected("owner_pending", "decoder_not_completed",
             lambda p, l: p["nodes"][1]["completion"].update(phase="AwaitOutputs"))
    rejected("decoder_false", "incomplete_decoder_bundle",
             lambda p, l: p["nodes"][1]["completion"]["decoder"].update(completed=False))
    rejected("decoder_output_mismatch", "decoder_output_binding",
             lambda p, l: p["nodes"][1]["completion"]["decoder"].update(output_digest=h("other")))
    rejected("missing_actual_path_records", "complete_owner_trace_required",
             lambda p, l: p["nodes"][1].update(owner_trace=[]))
    rejected("trace_before_mismatch", "trace_before_binding",
             lambda p, l: p["nodes"][1]["owner_trace"][0]["decision"]["before"].update(version=1))
    rejected("wrong_refinement_index", "refine_action_binding",
             lambda p, l: p["nodes"][1]["owner_trace"][0]["decision"]["action"].update(index=1))
    rejected("false_integer_snapshot", "invalid_integer",
             lambda p, l: p["nodes"][1]["completion"]["snapshot"].update(version=True))
    rejected("f64_as_moment", "unsupported_action_q_conditional_ce_or_f64_moment",
             lambda p, l: p["nodes"][1]["moment"].update(kind="f64_point_without_bound"))
    rejected("average_conditional_ce", "unsupported_action_q_conditional_ce_or_f64_moment",
             lambda p, l: p["nodes"][1]["moment"].update(kind="mean_conditional_ce"))
    rejected("interval_cannot_enter_exact_solver", "interval_requires_new_solver_contract",
             lambda p, l: None, interval=True, solver=True)
    rejected("zero_width_interval_still_interval", "interval_requires_new_solver_contract",
             lambda p, l: [n["moment"]["value"].update(lo=str(Q160), hi=str(Q160))
                           for n in p["nodes"] if n["kind"] == "emit"], interval=True, solver=True)
    rejected("interval_scale_changed", "interval_scale",
             lambda p, l: p["nodes"][1]["moment"]["value"].update(scale_bits=159), interval=True)
    rejected("interval_inverted", "nonpositive_or_inverted_moment",
             lambda p, l: p["nodes"][1]["moment"]["value"].update(lo=str(Q160 + 2)), interval=True)
    rejected("root_weight_mass", "root_physical_mass",
             lambda p, l: p["contexts"][1].update(weight_total=3))
    rejected("context_source_mismatch", "initial_observation_binding",
             lambda p, l: p["contexts"][0].update(initial_observation_digest=h("other")))
    rejected("target_mismatch", "law_scope_mismatch",
             lambda p, l: l["scope"].update(target_sha=h("other")))
    rejected("reused_decoder_receipt", "reused_completion_record",
             lambda p, l: p["nodes"][2]["completion"]["decoder"].update(receipt_sha=h("decoder:1")))
    rejected("extra_unreachable_node", "unreachable_or_extra_policy_nodes",
             lambda p, l: p["nodes"].append(dict(copy.deepcopy(p["nodes"][3]), id="extra")))
    rejected("nonfinite_json", "f64_or_nonfinite_json_not_numeric_evidence",
             lambda p, l: p.update(initial_mac=float("inf")))
    for name, error in (
        ("GenerationExecutionSessionV1", "unsupported_owner_missing_complete_policy_law_physical_cost_root_moment"),
        ("JointEntropicEstimateV1", "unsupported_action_q_not_complete_policy_moment"),
        ("mean_conditional_ce", "unsupported_mean_conditional_ce"),
    ):
        rejected("legacy_" + name, error, lambda p, l, n=name: p.update(schema=n))

    begin("source_sha")
    p, l = base()
    raw = request(p, l)
    try:
        export_column(raw[0], raw[1], h("wrong_pin"), raw[3])
    except ColumnError as exc:
        assert exc.code == "source_sha_mismatch"
        record({"name": "source_sha", "outcome": "specified_reject", "code": exc.code})
    else:
        raise AssertionError("source_sha")

    begin("derived_bit_failure_is_incomplete")
    w = Work()
    a = w.q(1 << 2047)
    square = w.mul(a, a)
    try:
        w.mul(square, a)
    except ColumnError as exc:
        assert exc.code == "derived_fraction_bit_incomplete"
        assert w.attempted == 3 and w.returned == 2 and w.maximum_bits == 6142
        record({"name": "derived_bit_failure_is_incomplete", "outcome": "specified_reject", "code": exc.code})
    else:
        raise AssertionError("derived_bit_failure")
    run_information_fixtures(positive, rejected, base, request, export_column)
    print(json.dumps({"schema": "hepta.policy-column.semantic-fixtures.v1",
                      "synthetic_only": True, "model_or_decoder_runs": 0,
                      "cases": results, "complete": True}, sort_keys=True))
    return 0

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("optimized_asserts_forbidden")
    raise SystemExit(run())
