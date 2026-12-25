"""Complete finite-policy column fold, conditional on frozen caller evidence.

No decoder/model is called. Source identity is checked; evidence authenticity,
semantic reward calibration and correctness of an external moment verifier are
not established by this adapter. Legacy Rust projections remain unsupported.
"""
from policy_column_math import (ColumnError, SCHEMA, Work, canonical_digest,
    digest, exact_solver_tuple, fields, ident, integer, load_frozen, moment,
    need, pair, projected_interval)
from policy_column_law import completion, cost, laws, reject_legacy, scope
from policy_column_trace import verify_path
from policy_column_information import Information

MAX_NODES = 8192
MAX_LEAVES = 4096
MAX_CONTEXTS = 512

def export_column(policy_bytes, law_bytes, policy_sha, law_sha):
    policy = load_frozen(policy_bytes, policy_sha)
    law_document = load_frozen(law_bytes, law_sha)
    need(type(policy) is dict, "policy_document")
    if policy.get("schema") in ("GenerationExecutionSessionV1",
                                "JointEntropicEstimateV1", "mean_conditional_ce"):
        reject_legacy(policy["schema"])
    if policy.get("schema") == "hepta.policy-column.full-tree.v1":
        raise ColumnError("unsupported_missing_information_contract")
    fields(policy, "schema policy_id scope initial_mac initial_cost_receipt_sha "
           "path_budget_mac contexts nodes", "policy_fields")
    need(policy["schema"] == "hepta.policy-column.full-tree.v2", "policy_schema")
    policy_id, common = ident(policy["policy_id"]), scope(policy["scope"])
    need(type(law_document) is dict and "information_contract" in law_document,
         "unsupported_missing_information_contract")
    fields(law_document, "schema scope entries information_contract", "law_document_fields")
    need(law_document["schema"] == "hepta.policy-column.joint-counts.v2", "law_schema")
    catalog = laws({"schema": "hepta.policy-column.joint-counts.v1",
                    "scope": law_document["scope"], "entries": law_document["entries"]}, common)
    information = Information(law_document["information_contract"], common, catalog)
    initial = integer(policy["initial_mac"])
    budget = integer(policy["path_budget_mac"], 1)
    digest(policy["initial_cost_receipt_sha"])
    need(initial <= budget, "initial_path_budget")
    contexts, records = policy["contexts"], policy["nodes"]
    need(type(contexts) is list and 1 <= len(contexts) <= MAX_CONTEXTS, "context_cap")
    need(type(records) is list and 1 <= len(records) <= MAX_NODES, "node_cap")
    nodes, state_indices, index_states = {}, {}, {}
    for node in records:
        need(type(node) is dict, "node_object")
        action = node.get("kind")
        if action == "refine":
            fields(node, "id state_id state_index kind action_id action_index cost estimate_digest children",
                   "refine_fields")
            ident(node["action_id"])
            integer(node["action_index"], 0, 7)
            digest(node["estimate_digest"])
            need(type(node["children"]) is list and len(node["children"]) <= 1024, "children_list")
        elif action == "emit":
            fields(node, "id state_id state_index kind action_id cost terminal_return_q32 moment completion owner_trace",
                   "emit_fields")
            integer(node["terminal_return_q32"], -(1 << 32), 1 << 32)
        else:
            raise ColumnError("unsupported_action_or_unfinished_node")
        nid, state = ident(node["id"]), ident(node["state_id"])
        index = integer(node["state_index"], 0, 255)
        need(nid not in nodes, "duplicate_node")
        need(state not in state_indices or state_indices[state] == index, "state_index_binding")
        need(index not in index_states or index_states[index] == state, "state_index_alias")
        state_indices[state] = index
        index_states[index] = state
        cost(node["cost"])
        ident(node["action_id"])
        information.node_action(node)
        nodes[nid] = node
    w = Work()
    one, zero = w.q(1), w.q(0)
    weight_sum, mass_sum = zero, zero
    low, high, expected_cost = zero, zero, zero
    context_ids, used, completed, receipts = set(), set(), set(), set()
    used_laws, leaves, original_evidence, context_catalog = set(), [], [], []
    numeric_kind, maximum_mac = None, 0
    for context in contexts:
        fields(context, "id input_sha initial_observation_digest weight_count weight_total root",
               "context_fields")
        cid = ident(context["id"])
        need(cid not in context_ids, "duplicate_context")
        context_ids.add(cid)
        digest(context["input_sha"])
        digest(context["initial_observation_digest"])
        root = ident(context["root"])
        need(root in nodes, "missing_context_root")
        n = integer(context["weight_count"], 1, 16384)
        d = integer(context["weight_total"], 1, 16384)
        need(n <= d, "context_weight")
        weight = w.q(n, d)
        weight_sum = w.add(weight_sum, weight)
        context_catalog.append({k: context[k] for k in (
            "id", "input_sha", "initial_observation_digest", "weight_count", "weight_total")})
        local_mass = zero
        stack = [(root, weight, initial, 0, 0, ())]
        while stack:
            nid, mass, physical, modeled, net_return, history = stack.pop()
            need(nid in nodes, "missing_successor")
            need(nid not in used, "cycle_shared_node_or_reused_context_tree")
            used.add(nid)
            node = nodes[nid]
            history = history + (nid,)
            need(len(history) <= common["horizon"] + 1, "finite_horizon")
            physical += node["cost"]["physical_mac"]
            modeled += node["cost"]["modeled_units"]
            need(physical <= budget, "path_budget_violation")
            need(modeled <= common["model_budget_units"], "modeled_path_budget_violation")
            if node["kind"] == "refine":
                need(len(history) <= common["horizon"], "refinement_horizon")
                key = (node["state_id"], node["action_id"])
                need(key in catalog, "missing_joint_state_action_law")
                entry, atoms = catalog[key]
                need(node["estimate_digest"] == entry["estimate_digest"], "estimate_binding")
                used_laws.add(key)
                child_map = {}
                for child in node["children"]:
                    fields(child, "atom_id child", "child_fields")
                    aid, target = ident(child["atom_id"]), ident(child["child"])
                    need(aid not in child_map, "duplicate_supported_atom")
                    child_map[aid] = target
                need(set(child_map) == set(atoms), "incomplete_joint_support")
                # Preserve the source atom order. Stack push is reversed only to
                # retain that order in the depth-first output sequence.
                pending = []
                for aid, atom in atoms.items():
                    target = child_map[aid]
                    need(target in nodes, "missing_successor")
                    need(nodes[target]["state_id"] == atom["next_state_id"],
                         "paired_reward_successor_binding")
                    next_mass = w.mul(mass, w.q(atom["count"], entry["sample_count"]))
                    pending.append((target, next_mass, physical, modeled,
                                    net_return + atom["net_reward_q32"], history))
                stack.extend(reversed(pending))
                continue
            total_return = net_return + node["terminal_return_q32"]
            integer(node["moment"].get("return_q32") if type(node["moment"]) is dict else None,
                    -(1 << 40), 1 << 40)
            kind, lo, hi = moment(node["moment"], common, total_return, w)
            need(numeric_kind is None or numeric_kind == kind, "mixed_numeric_evidence_types")
            numeric_kind = kind
            owner = node["completion"]
            session, receipt = completion(owner, common, nodes[root]["state_index"],
                                          node["state_index"], len(history), modeled)
            need(owner["config"]["initial_observation_digest"]
                 == context["initial_observation_digest"], "initial_observation_binding")
            verify_path(node["owner_trace"], history, nodes, owner, common)
            information.path(context, node["owner_trace"], history, nodes)
            need(session not in completed and receipt not in receipts, "reused_completion_record")
            completed.add(session)
            receipts.add(receipt)
            need(len(leaves) < MAX_LEAVES, "leaf_cap")
            maximum_mac = max(maximum_mac, physical)
            low = w.add(low, w.mul(mass, lo))
            high = w.add(high, w.mul(mass, hi))
            expected_cost = w.add(expected_cost, w.mul(mass, w.q(physical)))
            local_mass = w.add(local_mass, mass)
            mass_sum = w.add(mass_sum, mass)
            leaves.append({"context_id": cid, "leaf_id": nid, "path": list(history),
                           "physical_mass": pair(mass), "physical_mac": physical,
                           "modeled_units": modeled, "net_return_q32": total_return,
                           "completion_receipt_sha": receipt,
                           "output_digest": owner["evidence"]["output_digest"]})
            original_evidence.append({"context_id": cid, "leaf_id": nid,
                                      "evidence": node["moment"]})
        need(local_mass == weight, "context_terminal_mass")
    need(weight_sum == one and mass_sum == one, "root_physical_mass")
    need(used == set(nodes), "unreachable_or_extra_policy_nodes")
    need(low > zero and low <= high, "root_moment_bounds")
    need(expected_cost <= w.q(budget), "expected_cost_consistency")
    if numeric_kind == "exact_rational_reference":
        need(low == high, "exact_moment_disagreement")
        root_moment = {"kind": numeric_kind, "value": pair(low)}
    else:
        root_moment = {"kind": "saved_interval160", "value": projected_interval(low, high)}
    information_report = information.finish()
    return {
        "schema": SCHEMA, "contract_revision": 3,
        "information_policy": information_report,
        "status": "bound_complete_column", "policy_id": policy_id,
        "policy_source_sha": policy_sha, "joint_law_source_sha": law_sha,
        "scope": common, "context_catalog_sha": canonical_digest(context_catalog),
        "contexts": context_catalog, "root_moment": root_moment,
        "unrounded_root_bounds": {"lo": pair(low), "hi": pair(high)},
        "expected_physical_mac": pair(expected_cost), "path_budget_mac": budget,
        "maximum_path_physical_mac": maximum_mac,
        "initial_cost_receipt_sha": policy["initial_cost_receipt_sha"],
        "all_supported_paths_completed": True,
        "cost_law": "physical_context_weights_times_joint_counts",
        "modeled_units_are_physical_mac": False,
        "root_moment_is_average_conditional_ce": False,
        "numeric_scope": "conditional_on_frozen_leaf_evidence",
        "numeric_verifier_or_decoder_authentication_performed": False,
        "authority": "deny_all", "leaf_paths": leaves,
        "original_leaf_moment_evidence": original_evidence,
        "used_state_action_laws": [list(x) for x in sorted(used_laws)],
        "work": w.report(),
    }

def export_for_exact_solver(requests):
    """Re-admit original pinned inputs; no arbitrary preconstructed column shortcut."""
    need(type(requests) is list and 1 <= len(requests) <= 8, "exact_solver_column_cap")
    columns, result, policy_ids = [], [], set()
    signature = None
    for request in requests:
        need(type(request) is tuple and len(request) == 4, "exact_solver_request")
        column = export_column(*request)
        need(column["policy_id"] not in policy_ids, "duplicate_policy")
        policy_ids.add(column["policy_id"])
        current = (column["scope"], column["context_catalog_sha"],
                   column["joint_law_source_sha"], column["path_budget_mac"])
        need(signature is None or current == signature, "incomparable_policy_columns")
        signature = current
        result.append(exact_solver_tuple(column))
        columns.append(column)
    return result, columns
