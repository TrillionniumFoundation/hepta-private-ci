"""Strict readers for retained baseline, full suffixes, and all seven local tables."""
import gzip
import io
from fractions import Fraction as F
import antichain_exact as ae
import composite
from source_graph import need, strict_json


def fraction(text):
    need(type(text) is str and len(text) <= 10000, "SAVED_FRACTION_TEXT")
    try:
        value = F(text)
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("SAVED_FRACTION_PARSE") from error
    need(str(value) == text, "SAVED_FRACTION_CANONICAL")
    return ae.bounded(value)


def json_lines(raw, max_rows, counts, tag):
    need(type(raw) is bytes and len(raw) <= 16 << 20, "GZIP_INPUT_EXTENT")
    total = 0
    rows = []
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        while True:
            line = stream.readline((2 << 20) + 1)
            if not line:
                break
            total += len(line)
            need(len(line) <= 2 << 20 and total <= 32 << 20 and line.endswith(b"\n"),
                 "SAVED_JSONL_EXPANSION_CAP")
            need(len(rows) < max_rows, "SAVED_JSONL_ROW_CAP")
            rows.append(strict_json(line))
    counts[tag + "_decoded_rows"] += len(rows)
    counts[tag + "_decoded_bytes"] += total
    return rows


def baseline(graph, raw, world, counts):
    record = strict_json(raw)
    need(type(record) is dict and set(record) == {"world", "physical_states", "augmented_states",
         "root_joint_pmf", "positive_occupancy"} and record["world"] == world
         and record["physical_states"] == graph["n"]
         and record["augmented_states"] == len(graph["keys"]), "SAVED_BASELINE_SCHEMA")
    pmf = ae.rows_pmf(record["root_joint_pmf"])
    occupancy, previous = [F()] * len(graph["keys"]), -1
    need(type(record["positive_occupancy"]) is list, "SAVED_OCCUPANCY_ROWS")
    for row in record["positive_occupancy"]:
        need(type(row) is list and len(row) == 2 and type(row[0]) is int
             and previous < row[0] < len(occupancy), "SAVED_OCCUPANCY_ORDER")
        k, text = row
        value = fraction(text)
        need(0 < value <= 1, "SAVED_OCCUPANCY_POSITIVE")
        occupancy[k] = value
        previous = k
    need(occupancy[0] == 1, "SAVED_ROOT_OCCUPANCY")
    counts["retained_baseline_pmfs_decoded"] += 1
    return pmf, tuple(occupancy)


def suffixes(graph, raw, world, fees_pin, eta, counts):
    rows = json_lines(raw, 32767, counts, "retained_suffix")
    need(bool(rows) and rows[0] == {
        "schema": "hepta.e6.complete-suffix-fee-translation.v1", "world": world,
        "physical_states": graph["n"], "augmented_states": len(graph["keys"]),
        "fee_keys": fees_pin, "translation": "X=Y-incoming_fee; N=global_terminal_tick+1"},
        "SAVED_COMPLETE_SUFFIX_HEADER")
    expected = [(i, a) for i in range(graph["n"]) for a in range(6) if graph["masks"][i][a]]
    need(len(rows) == len(expected) + 1, "FULL_LEGAL_SUFFIX_COVERAGE")
    indices = [{} for _ in range(graph["n"])]
    for row, (i, action) in zip(rows[1:], expected):
        need(type(row) is dict and set(row) == {"physical_id", "action", "relative_joint_pmf"}
             and type(row["physical_id"]) is int and row["physical_id"] == i
             and type(row["action"]) is int and row["action"] == action,
             "SAVED_SUFFIX_LEXICOGRAPHIC_MENU")
        distribution = ae.rows_pmf(row["relative_joint_pmf"])
        need(all(n >= graph["ticks"][i] + 1 + int(action in (1, 2, 3)) for _y, n in distribution),
             "SAVED_SUFFIX_GLOBAL_INCLUSIVE_CALLS")
        indices[i][action] = ae.SuffixIndex(distribution, counts)
        counts["retained_legal_suffix_pmfs_decoded"] += 1
        counts["retained_legal_suffix_atoms_decoded"] += len(distribution)
    values = tuple(indices[i][graph["actions"][i]].at(fee, eta) for i, fee in graph["keys"])
    counts["retained_baseline_vectors_decoded"] += len(values)
    return values, indices


def selections(graph, raw, plan_raw, world, mu0, values, indices, eta, counts):
    """Verify the frozen choices and deterministic tie rule; never substitute another action."""
    rows = json_lines(raw, 32769, counts, "retained_local_choice")
    need(bool(rows) and rows[0] == {"world": world, "fixed_eta": str(eta)}, "SAVED_LOCAL_HEADER")
    expected_ids = [k for k, p in enumerate(mu0) if p]
    need(len(rows) == 1 + len(expected_ids), "COMPLETE_OLD_POSITIVE_TABLE")
    selections_out, per_tick = {}, [0] * 7
    for row, k in zip(rows[1:], expected_ids):
        i, fee = graph["keys"][k]
        a0 = graph["actions"][i]
        need(type(row) is dict and set(row) == {"augmented_id", "physical_id", "fee", "tick", "reach",
             "parent_action", "selected_action", "alternatives"}
             and type(row["augmented_id"]) is int and row["augmented_id"] == k
             and type(row["physical_id"]) is int and row["physical_id"] == i
             and fraction(row["fee"]) == fee and fraction(row["reach"]) == mu0[k]
             and type(row["tick"]) is int and row["tick"] == graph["ticks"][i]
             and type(row["parent_action"]) is int and row["parent_action"] == a0,
             "FROZEN_LOCAL_STATE_IDENTITY")
        legal = [a for a in range(6) if graph["masks"][i][a]]
        need(type(row["alternatives"]) is list and len(row["alternatives"]) == len(legal),
             "SAVED_LOCAL_ALL_LEGAL_ACTIONS")
        eligible = []
        for alternative, action in zip(row["alternatives"], legal):
            need(type(alternative) is dict and set(alternative) == {"action", "mean", "calls", "hinge",
                 "J_lower", "locally_safe"} and type(alternative["action"]) is int
                 and alternative["action"] == action and type(alternative["locally_safe"]) is bool,
                 "SAVED_ALTERNATIVE_SCHEMA")
            source_q = indices[i][action].at(fee, eta)
            graph_q = composite.q_vector(graph, k, action, values, eta, counts)
            need(source_q == graph_q, "SAVED_SUFFIX_VS_GRAPH_FIRST_ACTION_VECTOR")
            delta = ae.difference(source_q, values[k])
            gain, safe = ae.lower_gain(delta), ae.locally_safe(delta)
            need(all(fraction(alternative[name]) == delta[name] for name in composite.FIELDS)
                 and fraction(alternative["J_lower"]) == gain
                 and alternative["locally_safe"] is safe, "SAVED_LOCAL_ADVANTAGE_IDENTITY")
            if safe:
                eligible.append((gain, action))
            counts["retained_alternative_identities_verified"] += 1
        chosen = row["selected_action"]
        need(type(chosen) is int and chosen in legal, "SAVED_CHOSEN_ACTION")
        if eligible:
            best_gain = max(g for g, _a in eligible)
            expected_chosen = min(a for g, a in eligible if g == best_gain)
        else:
            expected_chosen = a0
        need(chosen == expected_chosen, "ORIGINAL_GAIN_AND_LOWEST_INDEX_TIE_RULE")
        if chosen != a0:
            selections_out[k] = chosen
            per_tick[graph["ticks"][i]] += 1
        counts["retained_positive_local_rows_verified"] += 1
    plans = json_lines(plan_raw, 7, counts, "retained_single_tick_plan")
    need(len(plans) == 7, "ALL_SEVEN_SAVED_PLANS")
    for tick, plan in enumerate(plans):
        need(type(plan) is dict and plan.get("world") == world and type(plan.get("tick")) is int
             and plan["tick"] == tick and type(plan.get("changed_nodes")) is int
             and plan["changed_nodes"] == per_tick[tick]
             and plan.get("joint_replacement_exact") is True and plan.get("vector_replacement_exact") is True
             and plan.get("parameter_implementation_verified") is False and plan.get("decision") is None,
             "FROZEN_SEVEN_PLAN_PARTITION")
        # The old plan PMF strings remain untouched. No old plan is propagated,
        # summed, ranked, or used to select a subset of the seven ticks.
    counts["retained_selected_nodes"] += len(selections_out)
    for tick, n in enumerate(per_tick):
        counts["retained_selected_tick_" + str(tick)] += n
    return selections_out
