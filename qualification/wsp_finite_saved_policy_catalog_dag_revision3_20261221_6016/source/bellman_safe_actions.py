"""Exact saved-baseline substitution, safe-action export, and reachability only.

No new policy is selected and no value recurrence is performed here. A local
negative advantage, even when reachable, is not by itself a final-value-loss
proof: other changed states can compensate it.
"""
from fractions import Fraction
from catalog_contracts import need
from catalog_domain import ARMS, LAWS
from fixed_law_envelope_core import backup
from frozen_value_core import TERMINAL


def verify_saved_reference(catalog, laws, budget):
    backups, reports = {}, {}
    all_equal = True
    for name in LAWS:
        law = laws[name]
        values = catalog.saved_values[("reference_r3", name)]
        rows, selected = [], []
        for state, action in enumerate(catalog.policies["reference_r3"]):
            value = backup(law, state, action, values, budget, "baseline")
            residual = budget.fraction(value - values[state], "saved baseline residual")
            budget.add("baseline_equality_checks")
            equal = residual == 0
            all_equal = all_equal and equal
            rows.append({"state": state, "action": action,
                         "saved_exact": str(values[state]), "backup_exact": str(value),
                         "residual_exact": str(residual), "equal": equal})
            selected.append(value)
        reports[name] = {"law_identity": law.identity, "rows": rows,
                         "all_equal": all(row["equal"] for row in rows)}
        backups[name] = tuple(selected)
    return all_equal, backups, reports


def export_advantages(catalog, laws, baseline_backups, baseline_verified, budget):
    need(baseline_verified is True, "all-state two-law R3 equality precedes safe sets")
    tables, reports = {}, {}
    for name in LAWS:
        law = laws[name]
        saved = catalog.saved_values[("reference_r3", name)]
        rows, table = [], []
        for state, mask in enumerate(law.core["masks"]):
            state_table, state_rows = {}, []
            reference_action = catalog.policies["reference_r3"][state]
            for action, legal in enumerate(mask):
                if not legal:
                    continue
                if action == reference_action:
                    budget.add("advantage_baseline_backup_reuses")
                    value = baseline_backups[name][state]
                else:
                    value = backup(law, state, action, saved, budget, "advantage")
                advantage = budget.fraction(value - saved[state], "exact one-step advantage")
                budget.add("advantage_entries_constructed")
                budget.add("advantage_sign_checks")
                safe = advantage >= 0
                state_table[action] = advantage
                state_rows.append({"action": action, "backup_exact": str(value),
                                   "advantage_exact": str(advantage), "safe": safe,
                                   "reference_action": action == reference_action})
            table.append(state_table)
            rows.append({"state": state, "actions": state_rows})
        tables[name] = tuple(table)
        reports[name] = {"law_identity": law.identity, "rows": rows,
                         "value_reference": "original saved R3 vector for this same law"}
    common = []
    for state in range(catalog.identity.states):
        actions = []
        for action, legal in enumerate(catalog.world["masks"][state]):
            if legal:
                budget.add("common_safe_action_checks")
                pair_safe = True
                for name in LAWS:
                    budget.add("common_safe_law_sign_checks")
                    if tables[name][state][action] < 0:
                        pair_safe = False
                if pair_safe:
                    actions.append(action)
        need(catalog.policies["reference_r3"][state] in actions,
             "the equality-verified R3 action belongs to the common safe set")
        common.append({"state": state, "safe_actions": actions,
                       "reference_action": catalog.policies["reference_r3"][state]})
    return tables, reports, {
        "semantics": "intersection of exact nonnegative advantages under both fixed laws",
        "domain_kind": catalog.identity.kind, "domain_digest": catalog.identity.digest,
        "case_id": catalog.identity.case_id, "states": catalog.identity.states,
        "root": catalog.identity.root, "world_sha256": catalog.identity.world_digest,
        "law_identities": {name: laws[name].identity for name in LAWS},
        "baseline_input_pins": {
            name: {"bytes": catalog.input_pins[name]["bytes"],
                   "sha256": catalog.input_pins[name]["sha256"]}
            for name in ("reference_r3_ACTIONS.u8", "reference_r3_independent_VALUES.json.gz",
                         "reference_r3_learned_VALUES.json.gz")},
        "all_state_R3_equalities_verified": True,
        "rows": common, "new_policy_selected": False,
        "sufficiency_scope": "any legal DAG policy selecting only these actions weakly dominates saved R3 under both fixed laws",
        "necessity_claimed": False, "checkpoint_realizability_claimed": False,
    }


def positive_policy_reachability(law, actions, root, budget):
    n = law.core["n"]
    need(len(actions) == n and 0 <= root < n, "complete saved policy and fixed root")
    budget.add("policy_bfs_intents")
    seen = [False] * n
    seen[root] = True
    queue, cursor = [root], 0
    while cursor < len(queue):
        state = queue[cursor]
        cursor += 1
        budget.add("policy_bfs_vertices_visited")
        action = actions[state]
        need(type(action) is int and 0 <= action < 6 and law.core["masks"][state][action],
             "reachable saved action remains legal")
        if action in TERMINAL:
            continue
        for p, child, fee in law.core["edges"][state][action]:
            budget.add("policy_bfs_raw_edges_scanned")
            if p > 0 and not seen[child]:
                seen[child] = True
                queue.append(child)
    budget.add("policy_bfs_completed")
    return tuple(seen)


def annotate_saved_policies(catalog, laws, advantages, budget):
    reports = {}
    for name in LAWS:
        for arm in ARMS:
            actions = catalog.policies[arm]
            reached = positive_policy_reachability(laws[name], actions,
                                                  catalog.identity.root, budget)
            rows, negative = [], []
            for state, action in enumerate(actions):
                advantage = advantages[name][state][action]
                budget.add("saved_policy_local_sign_checks")
                is_negative = advantage < 0
                record = {"state": state, "action": action,
                          "advantage_exact": str(advantage),
                          "positive_support_reachable": reached[state],
                          "local_negative": is_negative}
                rows.append(record)
                if is_negative:
                    negative.append(record)
            reports[arm + "/" + name] = {
                "arm": arm, "law": name, "law_identity": laws[name].identity,
                "root": catalog.identity.root, "all_state_rows": rows,
                "negative_witnesses": negative,
                "reachable_states": [i for i, flag in enumerate(reached) if flag],
                "reachability_semantics": "this saved policy and this fixed law, positive normalized mass only",
                "negative_advantage_proves_final_value_loss": False,
                "forward_occupancy_propagations": 0,
                "new_policy_value_recurrences": 0,
            }
    return reports
