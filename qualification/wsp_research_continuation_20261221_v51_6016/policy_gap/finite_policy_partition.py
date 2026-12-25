"""Unexecuted reference: exact cells from complete bound one-switch records."""


def need(condition, message):
    if not condition:
        raise ValueError(message)


def compile_cells(records, lower, upper):
    """Return a complete rank partition, without invoking any model.

    Each record is (state, mask, action_at_lower, change_rank, new_action).
    Constant records use None for both final fields. The caller must obtain
    records from the qualified literal machine-circuit inverse, including
    states whose two actions are both inner-safe. This function only validates
    their finite combinatorial contract; it cannot establish their provenance.
    """
    need(type(lower) is int and type(upper) is int and lower <= upper,
         "nonempty inclusive integer-rank domain")
    need(type(records) in (list, tuple) and 0 < len(records) <= 319,
         "bounded complete state axis")
    actions, events = [], {}
    for expected_state, record in enumerate(records):
        need(type(record) in (list, tuple) and len(record) == 5,
             "complete state switch record")
        state, mask, action, change_rank, new_action = record
        need(type(state) is int and state == expected_state and
             type(mask) is int and 1 <= mask <= 63 and
             type(action) is int and 0 <= action < 6 and mask & (1 << action),
             "one ordered legal initial action")
        actions.append(action)
        if change_rank is None:
            need(new_action is None, "constant record has no target action")
            continue
        need(type(change_rank) is int and lower < change_rank <= upper and
             type(new_action) is int and 0 <= new_action < 6 and
             new_action != action and mask & (1 << new_action),
             "one legal in-domain action switch")
        events.setdefault(change_rank, []).append((state, action, new_action))

    cells, start = [], lower
    for boundary in sorted(events):
        cells.append({"lower": start, "upper": boundary - 1,
                      "actions": tuple(actions)})
        for state, old, new in events[boundary]:
            need(actions[state] == old, "state changes at most once")
            actions[state] = new
        start = boundary
    cells.append({"lower": start, "upper": upper, "actions": tuple(actions)})
    need(len(cells) <= len(records) + 1 and
         cells[0]["lower"] == lower and cells[-1]["upper"] == upper and
         all(c["lower"] <= c["upper"] for c in cells) and
         all(a["upper"] + 1 == b["lower"] for a, b in zip(cells, cells[1:])),
         "complete disjoint contiguous rank partition")
    return {"cells": cells, "states": len(records),
            "distinct_boundaries": len(events),
            "state_switches": sum(map(len, events.values())),
            "full_action_word_copies": len(cells) * len(records),
            "parameter_queries": 0, "value_evaluations": 0,
            "threshold_provenance_requires_external_binding": True}
