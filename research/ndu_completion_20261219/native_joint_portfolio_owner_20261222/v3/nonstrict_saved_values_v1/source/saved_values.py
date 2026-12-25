"""Consume saved optimal_trace enclosures; never evaluate an exp/log or Bellman backup."""
import re
from admission import certify_selected
from menu_contract import ContractError, canonical, require, validate_graph

DENOMINATOR_POWER = 160


def interval(record):
    require(type(record) is dict and set(record) == {"lo", "hi", "denominator_power"}
            and type(record["denominator_power"]) is int
            and record["denominator_power"] == DENOMINATOR_POWER, "DYADIC_RECORD")
    values = []
    for name in ("lo", "hi"):
        text = record[name]
        require(type(text) is str and len(text) <= 79
                and re.fullmatch(r"0|-?[1-9][0-9]*", text) is not None, "CANONICAL_INTEGER")
        value = int(text)
        require(abs(value).bit_length() <= 256, "INTEGER_BIT_CAP")
        values.append(value)
    require(values[0] <= values[1], "INTERVAL_ORDER")
    return tuple(values)


def analyze_saved_case(case, initial, saved, tick):
    require(type(initial) is dict and set(initial) == {"graph", "fixture_metadata"}, "INPUT_FIELDS")
    graph = initial["graph"]
    index = validate_graph(graph, tick)
    require(saved["name"] == case and saved["status"] == "enclosed"
            and saved["predeclared_checks_all_true"] is True, "SAVED_CASE_STATUS")
    identity = saved["graph_identity"]
    require(identity["sha256"] == index["graph_sha256"] and identity["nodes"] == len(index["nodes"])
            and identity["joint_atoms"] == index["atoms"] and identity["source_rows"] == index["source_rows"]
            and identity["max_path_structural_work"] == index["max_path_structural_work"]
            and identity["physical_budget_complete"] is True
            and identity["structural_budget_complete"] is True, "SAVED_GRAPH_BINDING")
    trace = saved["optimal_trace"]
    require(type(trace) is list and len(trace) == len(index["nodes"]), "COMPLETE_OPTIMAL_TRACE")
    rows = {}
    for row in trace:
        require(type(row) is dict and row["quantity"] == "optimal_value"
                and row["status"] == "enclosed", "TRUE_OPTIMAL_TRACE_REQUIRED")
        sid = row["state_id"]
        require(sid in index["nodes"] and sid not in rows
                and type(row["rank"]) is int and row["rank"] == index["nodes"][sid]["rank"],
                "TRACE_NODE_BINDING")
        rows[sid] = row
    require(set(rows) == set(index["nodes"]), "TRACE_COVERAGE")
    records, admitted_total, old_certified, resolved = [], 0, 0, 0
    for sid in index["order"]:
        tick("trace_nodes")
        row, menu = rows[sid], index["menus"][sid]
        require(type(row["q"]) is dict and set(row["q"]) == set(menu), "COMPLETE_TRUE_Q_MENU")
        table = {action: interval(row["q"][action]) for action in menu}
        value = interval(row["value"])
        require(value == (max(q[0] for q in table.values()), max(q[1] for q in table.values())),
                "SAVED_MAX_VALUE_RELATION")
        gates = []
        for action in menu:
            tick("gate_attempts")
            gates.append(certify_selected(table, menu, action))
        admitted = [gate["selected"] for gate in gates if gate["certified_optimal"]]
        old = row["argmax"]
        require(old["status"] in ("certified_singleton", "certified_strict_unique",
                                  "unresolved_overlap"), "OLD_CERTIFICATE_STATUS")
        if old["status"] != "unresolved_overlap":
            require(any(g["selected"] == old["action"] and g["unique_optimality_certified"]
                        for g in gates), "OLD_CERTIFICATE_CONSISTENCY")
            old_certified += 1
        else:
            require(old["action"] is None, "OLD_UNRESOLVED_ACTION")
            resolved += bool(admitted)
        if len(admitted) > 1:
            points = [table[action] for action in admitted]
            require(all(lo == hi == points[0][0] for lo, hi in points), "MULTIPLE_PASS_POINT_THEOREM")
        admitted_total += len(admitted)
        records.append(dict(state_id=sid, rank=row["rank"], complete_legal_menu=menu,
            saved_true_q=row["q"], saved_true_value=row["value"], original_v1_argmax=old,
            gates=gates, admitted_actions=admitted, selected=admitted[0] if admitted else None,
            selection_rule="first admitted in saved verified Emit-first legal menu",
            v1_unresolved_resolved=old["status"] == "unresolved_overlap" and bool(admitted)))
    complete = all(record["selected"] is not None for record in records)
    root = next(record for record in records if record["state_id"] == index["root"])
    return dict(schema="hepta.nonstrict.saved-values.case-result.v1", case=case, nodes=records,
        graph_sha256=index["graph_sha256"], nodes_checked=len(records),
        legal_actions_checked=sum(len(record["complete_legal_menu"]) for record in records),
        admitted_actions=admitted_total, original_v1_certified_nodes=old_certified,
        original_v1_unresolved_nodes=len(records)-old_certified, newly_resolved_nodes=resolved,
        selected_root_action=root["selected"], all_state_policy_certified_conditional=complete,
        max_path_structural_work=index["max_path_structural_work"],
        terminal_value_exact_zero=True, true_q_source="byte-pinned saved optimal_trace",
        interval_soundness_recomputed=False, native_state_id_verified=False,
        native_selection_verified=False, native_precharge_gate_executed=False,
        real_backend_verified=False, original_v1_modified=False,
        claim_scope="finite graph optimum conditional on original sound true-Q enclosures and nodewise policy class")
