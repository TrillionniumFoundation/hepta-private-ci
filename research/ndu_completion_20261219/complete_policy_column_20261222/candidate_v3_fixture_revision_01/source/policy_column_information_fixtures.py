"""Additional synthetic v3 cases; these are not real observer/decoder receipts."""
import copy
import hashlib
from policy_column_math import canonical_digest
from policy_column_trace import verify_path

OWNER_SOURCE = "300f5996a4beec4f937ac99805075dd41d081cf2186b594f548270ff27003fea"
NEW_CASES = (
    "hidden_atom_same_observation_policy_rejected",
    "distinct_revealed_observations_policy_admitted",
    "same_visible_initial_input_context_label_not_information",
    "missing_information_contract_is_unsupported",
    "missing_action_catalog_is_unsupported",
    "action_index_frozen_identity_mismatch",
    "policy_cannot_forge_revealed_event",
    "perfect_recall_retains_earlier_revealed_event",
)

def h(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()

def attach_information(policy, law):
    # A fixture oracle constructs its independent catalog once, before mutation.
    common, nodes = policy["scope"], policy["nodes"]
    by_id = {node["id"]: node for node in nodes}
    states = [None] * (1 + max(node["state_index"] for node in nodes))
    for node in nodes:
        index = node["state_index"]
        if states[index] is None:
            states[index] = {"state_id": node["state_id"], "state_index": index,
                             "emission": None, "refinements": []}
        row = {"action_id": node["action_id"], "descriptor_sha": h("descriptor:" + node["action_id"]),
               "parameters_sha": h("parameters:" + node["action_id"]),
               "modeled_units": node["cost"]["modeled_units"]}
        if node["kind"] == "emit":
            states[index]["emission"] = row
        else:
            assert node["action_index"] == len(states[index]["refinements"])
            states[index]["refinements"].append(row)
    assert all(row is not None for row in states)
    catalog = {"schema": "hepta.policy-column.owner-actions.v1", "model_sha": common["model_sha"],
               "owner_source_sha": OWNER_SOURCE, "projection_sha": "", "states": states}
    catalog["projection_sha"] = canonical_digest({
        "model_sha": common["model_sha"], "owner_source_sha": OWNER_SOURCE,
        "budget_units": common["model_budget_units"], "horizon": common["horizon"],
        "eta_bits": common["eta_bits"], "states": states})
    revealed = {}
    for leaf in nodes:
        if leaf["kind"] != "emit":
            continue
        trace = leaf["owner_trace"]
        for index, record in enumerate(trace[:-1]):
            node, target = by_id[record["node_id"]], trace[index + 1]["node_id"]
            atom = next(row["atom_id"] for row in node["children"] if row["child"] == target)
            key = (node["state_id"], node["action_id"], atom)
            value = record["observation"]["observation_digest"]
            assert key not in revealed or revealed[key] == value
            revealed[key] = value
    law["information_contract"] = {
        "schema": "hepta.policy-column.information.v1",
        "observation_profile": {"kind": "public-input-and-revealed-event-digests.v1",
                                "producer_source_sha": h("fixture.visible-projection")},
        "action_catalog": catalog,
        "initial_observations": [{"context_id": context["id"], "input_sha": context["input_sha"],
                                 "initial_observation_digest": context["initial_observation_digest"]}
                                for context in policy["contexts"]],
        "revealed_events": [{"state_id": key[0], "action_id": key[1], "atom_id": key[2],
                             "observation_digest": value} for key, value in revealed.items()]}

def paths(policy, chosen, events):
    common, nodes = policy["scope"], {node["id"]: node for node in policy["nodes"]}
    for session, cid, path in chosen:
        context = next(row for row in policy["contexts"] if row["id"] == cid)
        leaf = nodes[path[-1]]
        config = {"session_id": session, "task_digest": common["task_sha"],
                  "validator_digest": common["validator_sha"],
                  "initial_state": nodes[path[0]]["state_index"],
                  "initial_observation_digest": context["initial_observation_digest"]}
        evidence = {"session_id": session, "version": len(path), "task_digest": common["task_sha"],
                    "validator_digest": common["validator_sha"], "output_digest": h("output:" + str(session))}
        current = {"session_id": session, "version": 0, "state": config["initial_state"],
                   "remaining_refinements": common["horizon"], "remaining_units": common["model_budget_units"],
                   "observation_digest": config["initial_observation_digest"]}
        trace = []
        for index, nid in enumerate(path):
            node = nodes[nid]
            action = ({"kind": "Refine", "index": node["action_index"]}
                      if node["kind"] == "refine" else {"kind": "Emit"})
            decision = {"before": copy.deepcopy(current), "version": index + 1,
                        "action": action, "value_bits": "0000000000000000",
                        "cost_units": node["cost"]["modeled_units"]}
            current["version"] += 1
            current["remaining_units"] -= node["cost"]["modeled_units"]
            if node["kind"] == "refine":
                target = path[index + 1]
                current["remaining_refinements"] -= 1
                current["state"] = nodes[target]["state_index"]
                current["observation_digest"] = events[(nid, target)]
                observation = {"kind": "Refinement", "version": index + 1,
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
            "evidence": evidence, "decoder": {"completed": True, "required_mask": common["required_mask"],
            "completed_mask": common["required_mask"], "output_digest": evidence["output_digest"],
            "validator_digest": common["validator_sha"], "receipt_sha": h("decoder:" + str(session))}}

def branching(policy, law, hidden):
    policy["scope"]["horizon"] = law["scope"]["horizon"] = 2
    old = policy["nodes"][1]
    policy["nodes"][1] = {
        "id": "l", "state_id": "s1", "state_index": 1, "kind": "refine", "action_id": "a1",
        "action_index": 0, "cost": old["cost"], "estimate_digest": h("law:a1"),
        "children": [{"atom_id": "advance", "child": "lf"}]}
    leaf = copy.deepcopy(policy["nodes"][3])
    leaf.update(id="lf", state_id="s4", state_index=4)
    leaf["cost"] = {"kind": "physical_forward_mac", "physical_mac": 1,
                    "modeled_units": 1, "receipt_sha": h("cost:lf")}
    leaf["moment"]["verifier_receipt_sha"] = h("fixture.zero-return:lf")
    policy["nodes"].append(leaf)
    law["entries"].append({
        "state_id": "s1", "action_id": "a1", "estimate_digest": h("law:a1"), "sample_count": 1,
        "atoms": [{"id": "advance", "next_state_id": "s4", "net_reward_q32": 0, "count": 1,
                   "sources": [{"sample_id": "advance0", "evidence_digest": h("advance0")}]}]})
    events = {("r", "l"): h("visible.same" if hidden else "visible.left"),
              ("r", "u"): h("visible.same" if hidden else "visible.right"),
              ("l", "lf"): h("visible.advance")}
    paths(policy, ((1, "A", ["r", "l", "lf"]), (2, "A", ["r", "u"]), (3, "B", ["b"])), events)
    attach_information(policy, law)


def recall_branching(policy, law):
    branching(policy, law, False)
    policy["scope"]["horizon"] = law["scope"]["horizon"] = 3
    policy["nodes"][2] = {
        "id": "u", "state_id": "s2", "state_index": 2, "kind": "refine", "action_id": "a1",
        "action_index": 0, "cost": {"kind": "physical_forward_mac", "physical_mac": 3,
            "modeled_units": 1, "receipt_sha": h("cost:recall.u")},
        "estimate_digest": h("law:recall.u"),
        "children": [{"atom_id": "advance.u", "child": "uf"}]}
    previous = policy["nodes"][4]
    policy["nodes"][4] = {
        "id": "lf", "state_id": "s4", "state_index": 4, "kind": "refine", "action_id": "a2",
        "action_index": 0, "cost": previous["cost"], "estimate_digest": h("law:recall.lf"),
        "children": [{"atom_id": "advance.final", "child": "lfinal"}]}
    for nid, state, index in (("uf", "s5", 5), ("lfinal", "s6", 6)):
        leaf = copy.deepcopy(policy["nodes"][3])
        leaf.update(id=nid, state_id=state, state_index=index)
        leaf["cost"] = {"kind": "physical_forward_mac", "physical_mac": 1,
                        "modeled_units": 1, "receipt_sha": h("cost:" + nid)}
        leaf["moment"]["verifier_receipt_sha"] = h("fixture.zero-return:" + nid)
        policy["nodes"].append(leaf)
    for sid, aid, estimate, atom, target in (
        ("s2", "a1", "law:recall.u", "advance.u", "s5"),
        ("s4", "a2", "law:recall.lf", "advance.final", "s6")):
        law["entries"].append({"state_id": sid, "action_id": aid,
            "estimate_digest": h(estimate), "sample_count": 1,
            "atoms": [{"id": atom, "next_state_id": target, "net_reward_q32": 0, "count": 1,
                       "sources": [{"sample_id": atom + "0", "evidence_digest": h(atom + "0")}]}]})
    events = {("r", "l"): h("visible.left"), ("r", "u"): h("visible.right"),
              ("l", "lf"): h("visible.same.last"), ("u", "uf"): h("visible.same.last"),
              ("lf", "lfinal"): h("visible.final")}
    paths(policy, ((1, "A", ["r", "l", "lf", "lfinal"]),
                   (2, "A", ["r", "u", "uf"]), (3, "B", ["b"])), events)
    attach_information(policy, law)

def run_information_fixtures(positive, rejected, base, request, export_column):
    rejected(NEW_CASES[0], "nonadapted_policy_same_visible_history",
             lambda policy, law: branching(policy, law, True))
    def observed():
        policy, law = base()
        branching(policy, law, False)
        column = export_column(*request(policy, law))
        assert column["root_moment"]["value"] == ["1", "1"]
        assert column["expected_physical_mac"] == ["57", "8"]
        assert column["maximum_path_physical_mac"] == 9
        report = column["information_policy"]
        assert report["verified_relative_to_frozen_catalogs"] is True
        assert report["visited_path_decisions"] == 6 and report["information_sets"] == 5
        assert report["producer_or_disclosure_authenticated"] is False
    positive(NEW_CASES[1], observed)
    def same_initial(policy, law):
        a, b = policy["contexts"]
        b["input_sha"], b["initial_observation_digest"] = a["input_sha"], a["initial_observation_digest"]
        leaf = policy["nodes"][3]
        value = a["initial_observation_digest"]
        leaf["completion"]["config"]["initial_observation_digest"] = value
        leaf["completion"]["snapshot"]["observation_digest"] = value
        leaf["owner_trace"][0]["decision"]["before"]["observation_digest"] = value
        leaf["owner_trace"][0]["after"]["observation_digest"] = value
        attach_information(policy, law)
    rejected(NEW_CASES[2], "nonadapted_policy_same_visible_history", same_initial)
    rejected(NEW_CASES[3], "unsupported_missing_information_contract",
             lambda policy, law: law.pop("information_contract"))
    rejected(NEW_CASES[4], "unsupported_missing_frozen_action_catalog",
             lambda policy, law: law["information_contract"].pop("action_catalog"))
    def inconsistent_registered_index(policy, law):
        catalog = law["information_contract"]["action_catalog"]
        identity = h("fixture.model.with.two.registered.actions")
        policy["scope"]["model_sha"] = law["scope"]["model_sha"] = identity
        catalog["model_sha"] = identity
        catalog["states"][0]["refinements"].append({
            "action_id": "a0.alternative", "descriptor_sha": h("descriptor:a0.alternative"),
            "parameters_sha": h("parameters:a0.alternative"), "modeled_units": 1})
        common = policy["scope"]
        catalog["projection_sha"] = canonical_digest({
            "model_sha": identity, "owner_source_sha": catalog["owner_source_sha"],
            "budget_units": common["model_budget_units"], "horizon": common["horizon"],
            "eta_bits": common["eta_bits"], "states": catalog["states"]})
        policy["nodes"][0]["action_index"] = 1
        nodes = {node["id"]: node for node in policy["nodes"]}
        for leaf in policy["nodes"]:
            if leaf["kind"] != "emit":
                continue
            for row in leaf["owner_trace"]:
                if row["node_id"] == "r":
                    row["decision"]["action"]["index"] = 1
            # This must succeed before entering the specified-rejection catcher.
            # Thus the unchanged path validator cannot explain the new rejection.
            trace = leaf["owner_trace"]
            verify_path(trace, [row["node_id"] for row in trace], nodes, leaf["completion"], common)
    rejected(NEW_CASES[5], "frozen_action_index_binding", inconsistent_registered_index)
    def forge_event(policy, law):
        leaf = policy["nodes"][1]
        value = h("unrevealed.private.atom")
        leaf["owner_trace"][0]["observation"]["observation_digest"] = value
        leaf["owner_trace"][0]["after"]["observation_digest"] = value
        leaf["owner_trace"][1]["decision"]["before"]["observation_digest"] = value
        leaf["owner_trace"][1]["after"]["observation_digest"] = value
        leaf["completion"]["snapshot"]["observation_digest"] = value
    rejected(NEW_CASES[6], "policy_invented_revealed_event", forge_event)

    def recall():
        policy, law = base()
        recall_branching(policy, law)
        column = export_column(*request(policy, law))
        assert column["root_moment"]["value"] == ["1", "1"]
        assert column["expected_physical_mac"] == ["29", "4"]
        report = column["information_policy"]
        assert report["visited_path_decisions"] == 8 and report["information_sets"] == 7
    positive(NEW_CASES[7], recall)
