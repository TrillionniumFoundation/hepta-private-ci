"""Independent mathematical interval gate; does not choose or charge Native actions."""


def certify_selected(table, legal_actions, selected):
    """Caller must bind true Q enclosures and the complete verified legal menu."""
    if (type(table) is not dict or len(table) > 5 or type(selected) is not str
            or type(legal_actions) not in (list, tuple)
            or not 1 <= len(legal_actions) <= 5
            or any(type(a) is not str or not a or len(a) > 128 for a in legal_actions)
            or len(set(legal_actions)) != len(legal_actions)
            or set(table) != set(legal_actions) or selected not in table):
        raise ValueError("COMPLETE_MENU_REQUIRED")
    for bounds in table.values():
        if (type(bounds) not in (list, tuple) or len(bounds) != 2
                or any(type(x) is not int or abs(x).bit_length() > 256 for x in bounds)
                or bounds[0] > bounds[1]):
            raise ValueError("COMMON_DYADIC_INTEGER_INTERVAL_REQUIRED")
    lower, upper = table[selected]
    others = [table[action][1] for action in legal_actions if action != selected]
    maximum_other_upper = max(others) if others else None
    singleton = not others
    passed = singleton or lower >= maximum_other_upper
    strict = bool(others) and lower > maximum_other_upper
    return dict(schema="hepta.nonstrict-interval-admission.v1", selected=selected,
                status="certified_singleton" if singleton else (
                    "certified_strict_unique" if strict else (
                        "certified_optimal_not_necessarily_unique" if passed else "unresolved_overlap")),
                denominator_power=160, selected_lower=str(lower), selected_upper=str(upper),
                maximum_other_upper=None if singleton else str(maximum_other_upper),
                certified_optimal=passed, unique_optimality_certified=singleton or strict,
                native_selection_verified=False, native_precharge_gate_executed=False,
                claim_scope="supplied true-Q enclosures and complete legal menu only")
