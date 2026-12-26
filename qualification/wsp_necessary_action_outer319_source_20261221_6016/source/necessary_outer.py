"""One reverse-topological necessary action envelope. No policy is selected.

The mathematical recurrence also applies to one law. This concrete kernel is
bounded to one or two laws, and its actual wrapper freezes exactly two.
"""
from catalog_contracts import need
from outer_law import backup


def _text(value, budget):
    budget.fraction(value, "serialized exact outer quantity")
    text = str(value)
    need(len(text) <= 5464, "8192-bit normalized rational decimal bound")
    budget.add("fraction_fields_serialized")
    return text


def construct(problem, laws, budget, emit_completed_state):
    law_names = tuple(laws)
    need(1 <= len(law_names) <= 2 and set(law_names) == set(problem.floors),
         "one or two fixed floor components; actual wrapper separately fixes two")
    need(all(laws[name].problem_digest == problem.digest for name in law_names),
         "one authenticated outer problem")
    n = problem.n
    upper = {name: [None] * n for name in law_names}
    action_sets = [None] * n
    states_with_upper = []
    state_records = []
    invariant_failures = []
    first_empty = None
    for state in range(n - 1, -1, -1):
        budget.add("outer_state_intents")
        actions = problem.all_legal_actions[state]
        need(actions and actions == tuple(sorted(set(actions))),
             "full unique original legal actions")
        exact = {}
        action_rows = []
        retained = []
        for action in actions:
            budget.add("outer_actions_intended")
            values, passes = {}, {}
            # Never short-circuit the other law after a failed component.
            for name in law_names:
                value = backup(laws[name], state, action, upper[name], budget)
                values[name] = value
                budget.add("floor_comparisons")
                passes[name] = value >= problem.floors[name][state]
            failed_laws = [name for name in law_names if not passes[name]]
            keep = not failed_laws
            if keep:
                retained.append(action)
                budget.add("retained_actions")
            else:
                budget.add("deleted_actions")
                budget.add("strict_deletion_reason_checks")
                need(failed_laws and all(passes[name] is False for name in failed_laws),
                     "each deleted action retains its complete strict-failure law set")
            exact[action] = values
            action_rows.append({
                "action": action,
                "backup_exact": {name: _text(values[name], budget) for name in law_names},
                "floor_pass": passes, "retained": keep,
                "failed_floor_laws": failed_laws,
                "first_strict_failure_law": failed_laws[0] if failed_laws else None,
                "is_original_R3_action": action == problem.reference_actions[state],
                "belongs_to_qualified_inner_set": action in problem.inner_actions[state]})
            budget.add("outer_actions_completed")
        budget.add("states_all_backups_completed")
        row_failures = []
        budget.add("baseline_action_retention_checks")
        baseline_retained = problem.reference_actions[state] in retained
        if not baseline_retained:
            row_failures.append({"kind": "BASELINE_ACTION_NOT_RETAINED"})
        inner_checks = []
        for action in problem.inner_actions[state]:
            budget.add("inner_subset_membership_checks")
            included = action in retained
            inner_checks.append({"action": action, "retained": included})
            if not included:
                row_failures.append({"kind": "QUALIFIED_INNER_ACTION_NOT_RETAINED",
                                     "action": action})
        selected, upper_text = {}, {}
        upper_floor_checks, witness_checks, retained_upper_checks = {}, {}, []
        if retained:
            for name in law_names:
                best_action = retained[0]
                best_value = exact[best_action][name]
                for action in retained[1:]:
                    budget.add("component_argmax_comparisons")
                    if exact[action][name] > best_value:
                        best_action, best_value = action, exact[action][name]
                # The action loop is in numeric order and equality does not
                # replace the first maximizer. No cross-law policy is claimed.
                selected[name] = best_action
                upper[name][state] = best_value
                upper_text[name] = _text(best_value, budget)
                budget.add("upper_floor_comparisons")
                floor_ok = best_value >= problem.floors[name][state]
                upper_floor_checks[name] = floor_ok
                if not floor_ok:
                    row_failures.append({"kind": "UPPER_BELOW_FLOOR", "law": name})
                budget.add("upper_witness_equalities")
                witness_ok = exact[best_action][name] == best_value
                witness_checks[name] = witness_ok
                if not witness_ok:
                    row_failures.append({"kind": "ARGMAX_WITNESS_MISMATCH", "law": name})
            for action in retained:
                checks = {}
                for name in law_names:
                    budget.add("retained_upper_comparisons")
                    ok = exact[action][name] <= upper[name][state]
                    checks[name] = ok
                    if not ok:
                        row_failures.append({"kind": "RETAINED_BACKUP_EXCEEDS_UPPER",
                                             "action": action, "law": name})
                retained_upper_checks.append({"action": action, "component_checks": checks})
        else:
            row_failures.append({"kind": "FIRST_EMPTY_COMMON_ACTION_SET"})
        floor_text = {name: _text(problem.floors[name][state], budget) for name in law_names}
        record = {
            "schema": "hepta.necessary-action-outer.completed-state.v1",
            "state": state, "laws": list(law_names),
            "initial_all_legal_actions": list(actions), "floor_exact": floor_text,
            "actions": action_rows, "retained_actions": list(retained),
            "upper_exact": upper_text if retained else None,
            "component_argmax_actions": selected if retained else None,
            "argmax_tie_rule": "smallest_original_action_index",
            "component_argmax_is_common_policy": False,
            "baseline_action": problem.reference_actions[state],
            "baseline_action_retained": baseline_retained,
            "qualified_inner_membership_checks": inner_checks,
            "upper_floor_checks": upper_floor_checks,
            "upper_witness_checks": witness_checks,
            "retained_backup_upper_checks": retained_upper_checks,
            "invariant_failures": row_failures,
            "first_empty": not retained}
        # The caller durably writes the complete state before it is recorded as
        # a retained state. A failing writer is never replayed or overwritten.
        emit_completed_state(record)
        budget.add("state_records_completed")
        state_records.append(state)
        action_sets[state] = tuple(retained)
        for failure in row_failures:
            invariant_failures.append({"state": state, **failure})
        if not retained:
            first_empty = record
            break
        budget.add("states_with_upper_completed")
        states_with_upper.append(state)
    complete = first_empty is None and len(states_with_upper) == n
    if first_empty is not None:
        # The actual input binds a proven feasible R3 reference. An empty set
        # therefore contradicts this qualification; it is not an admissible new
        # claim that the original fixed world has no feasible policy.
        status = "CONTRADICTION_WITH_BOUND_BASELINE"
    elif invariant_failures:
        status = "NECESSARY_OUTER_INVARIANT_CHECKS_FAILED"
    else:
        status = "NECESSARY_OUTER_COMPLETE_WITH_BASELINE_AND_INNER_RETAINED"
    return {
        "status": status, "complete_full_graph": complete,
        "invariants_passed": complete and not invariant_failures,
        "states_with_upper_descending": states_with_upper,
        "state_records_descending": state_records,
        "all_retained_action_sets": action_sets if complete else None,
        "first_empty_record": first_empty, "invariant_failures": invariant_failures,
        "unprocessed_ancestor_values_fabricated": False,
        "component_argmax_witnesses_are_not_a_common_policy": True,
        "nonempty_multi_law_envelope_proves_common_feasibility": False,
        "single_law_mathematical_existence_scope": "only if the full one-law construction is nonempty",
        "this_actual_wrapper_laws": list(law_names),
        "baseline_known_feasible_from_completed_originals": True,
        "new_problem_infeasibility_admitted": False,
        "parameter_query_or_candidate_selection": False}
