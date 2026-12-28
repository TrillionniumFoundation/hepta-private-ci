"""Boolean positive-edge localization over frozen two-parent DAGs.
No value, Fraction, normalization, Actor, training, or execution on import.
"""
import math
import struct

LAWS = ("independent", "learned")
MODES = ("r3", "e6", "union")
TERMINAL = (0, 4, 5)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def locate_world(raw, case, a0, a1, saved_rows, poll):
    n = case["states"]
    need(type(n) is int and 0 < n <= 25000 and case["root"] == raw["root"] == 0,
         "original finite world and root")
    need(raw["public"]["id"] == case["public_id"], "same world identity")
    need(type(a0) is bytes and type(a1) is bytes and len(a0) == len(a1) == n,
         "complete two original policies")
    states, masks = raw["states"], raw["masks"]
    need(len(states) == len(masks) == len(saved_rows) == n, "complete original axes")
    need(set(raw["raw_laws"]) == set(LAWS), "two fixed original laws")
    counts = {"state_axis_bindings": 0, "law_state_visits": 0,
              "selected_parent_rows": 0, "terminal_parent_rows": 0,
              "raw_edge_checks": 0, "mass_F64_conversions": 0,
              "positive_edges": 0, "mode_edge_relaxations": 0}
    for i, row in enumerate(saved_rows):
        if i % 128 == 0:
            poll()
        need(type(row) is list and len(row) == 9 and row[:3] == [i, a0[i], a1[i]],
             "saved complete lazy row and original policy binding")
        need(all(type(x) is int and x in (-1, 0, 1) for x in row[3:5]),
             "saved exact delta signs, no new subtraction")
        need(type(row[5]) is int and row[5] in (a0[i], a1[i], 255)
             and type(row[6]) is int and row[6] in (1, 2, 3, 4),
             "abstract decision or explicit conflict")
        need((row[5] == 255) == (row[6] == 4), "conflict cannot become an action")
        mask = masks[i]
        need(type(mask) is list and len(mask) == 6
             and all(type(x) is bool for x in mask)
             and a0[i] < 6 and a1[i] < 6 and mask[a0[i]] and mask[a1[i]],
             "both original actions legal")
        need(type(states[i]["tick"]) is int and 0 <= states[i]["tick"] <= 6,
             "original finite DAG clock")
        counts["state_axis_bindings"] += 1
    results = {}
    for li, law in enumerate(LAWS):
        graph = raw["raw_laws"][law]
        need(len(graph["edges"]) == n, "complete original edge axis")
        marks = {m: bytearray(n) for m in MODES}
        parents = {m: [-2] * n for m in MODES}
        actions = {m: bytearray([255]) * n for m in MODES}
        for m in MODES:
            marks[m][0] = 1
            parents[m][0] = -1
        for i in range(n):
            if i % 128 == 0:
                poll()
            counts["law_state_visits"] += 1
            if not marks["union"][i]:
                need(not marks["r3"][i] and not marks["e6"][i], "parent reach is a union subset")
                continue
            choices = (a0[i],) if a0[i] == a1[i] else (a0[i], a1[i])
            for a in choices:
                counts["selected_parent_rows"] += 1
                if a in TERMINAL:
                    counts["terminal_parent_rows"] += 1
                    continue
                row = graph["edges"][i][a - 1]
                need(type(row) is list and 0 < len(row) <= 64, "bounded selected original row")
                active = ["union"]
                if marks["r3"][i] and a == a0[i]:
                    active.append("r3")
                if marks["e6"][i] and a == a1[i]:
                    active.append("e6")
                positive = False
                for edge in row:
                    need(type(edge) is list and len(edge) == 3, "original mass/child/fee layout")
                    p, child, _fee = edge
                    need(type(child) is int and i < child < n
                         and states[child]["tick"] == states[i]["tick"] + 1,
                         "strict original successor and tick")
                    need(type(p) in (int, float), "original numeric mass")
                    f = float(p)
                    need(math.isfinite(f) and f >= 0
                         and (type(p) is not int or int(f) == p), "same finite nonnegative F64 mass")
                    counts["raw_edge_checks"] += 1
                    counts["mass_F64_conversions"] += 1
                    need(counts["raw_edge_checks"] <= 4 * n * 64, "finite whole-world edge cap")
                    if f == 0:
                        continue
                    positive = True
                    counts["positive_edges"] += 1
                    for m in active:
                        counts["mode_edge_relaxations"] += 1
                        if not marks[m][child]:
                            marks[m][child] = 1
                            parents[m][child] = i
                            actions[m][child] = a
                need(positive, "selected continuation has positive original total mass")

        stats, streams = {}, {}
        for m in MODES:
            mark = marks[m]
            need(mark[0] == 1 and parents[m][0] == -1 and actions[m][0] == 255,
                 "distinguished original root witness")
            packed = bytearray(4 * n)
            for i in range(n):
                if i % 128 == 0:
                    poll()
                parent, action = parents[m][i], actions[m][i]
                if i == 0:
                    pass
                elif mark[i]:
                    need(0 <= parent < i and marks[m][parent] and action in (1, 2, 3),
                         "complete positive-edge discovery witness")
                    if m == "r3":
                        need(action == a0[parent], "R3 witness follows R3")
                    elif m == "e6":
                        need(action == a1[parent], "e6 witness follows e6")
                    else:
                        need(action in (a0[parent], a1[parent]), "union witness follows a parent")
                else:
                    need(parent == -2 and action == 255, "unreached witness sentinel")
                struct.pack_into("<i", packed, 4 * i, parent)
            stats[m] = {
                "reachable": sum(mark),
                "negative_saved_delta_reachable": sum(
                    bool(mark[i]) and saved_rows[i][3 + li] < 0 for i in range(n)),
                "original_action_difference_reachable": sum(
                    bool(mark[i]) and a0[i] != a1[i] for i in range(n)),
                "lazy_restoration_reachable": sum(
                    bool(mark[i]) and saved_rows[i][6] == 3 for i in range(n)),
                "lazy_conflict_reachable": sum(
                    bool(mark[i]) and saved_rows[i][6] == 4 for i in range(n))}
            streams[m] = {"reachable_u8": bytes(mark),
                          "discovery_parent_i32le": bytes(packed),
                          "discovery_action_u8": bytes(actions[m])}
        need(all((not marks["r3"][i] or marks["union"][i])
                 and (not marks["e6"][i] or marks["union"][i]) for i in range(n)),
             "complete two-parent reachability inclusion")
        results[law] = {
            "streams": streams, "statistics": stats,
            "joint_closure_extra_states": sum(
                bool(marks["union"][i]) and not marks["r3"][i] and not marks["e6"][i]
                for i in range(n)),
            "semantics": "boolean reachability only; fixed external law; all two-parent choices",
            "candidate_evaluated": False}
    need(counts["state_axis_bindings"] == n and counts["law_state_visits"] == 2 * n,
         "complete original state visits")
    return {"laws": results, "counts": counts, "new_Fraction_parses": 0,
            "new_probability_normalizations": 0, "new_policy_value_DP": 0,
            "new_Actor_calls": 0, "new_training": 0}
