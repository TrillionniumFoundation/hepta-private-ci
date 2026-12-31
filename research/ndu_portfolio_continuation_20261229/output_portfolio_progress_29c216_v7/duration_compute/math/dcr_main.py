"""Whole-result independent new-target reader; no producer/builder/root import."""
from fractions import Fraction
import dc_contract as K
import dc_registry as Registry
import q4_read_exact as R
import q4_read_graph as RG
import dcr_control as C
import dcr_directions as D

F = Fraction
Z = F(0)


def state(theta, generation):
    return {"schema": "ndu.q4.duration-compute-reference-state.v1", "generation": generation,
            "operator_id": K.OPERATOR, "theta": theta, "gamma": F(1), "h": F(1, 4),
            "beta": F(1, 2), "compute_unit_price": F(1, 2000), "time_unit_price": F(1, 1000),
            "external_mu": (F(1, 2), F(1, 2)), "policy_id": K.POLICY}


def verify_candidates(points, saved):
    base, rows, best = points[0], [], None
    for item in points[1:]:
        gain = R.minus(item["own_value"], base["own_value"])
        changes = {}
        for key in ("quality", "compute_fee", "duration", "time_fee", "total_cash_fee"):
            changes[key] = item["quality_cost_risk"][key] - base["quality_cost_risk"][key]
        changes["risk_cost"] = R.minus(item["quality_cost_risk"]["risk_cost"], base["quality_cost_risk"]["risk_cost"])
        row = {"index": item["index"], "id": item["id"], "theta": item["theta"],
               "value": item["own_value"], "gain": gain, "eligible": gain[0] > 0,
               "quality_and_cost_changes": changes, "nominal_quality_strictly_improved": changes["quality"] > 0,
               "fresh_new_objective": True}
        rows.append(row)
        if gain[0] > 0 and (best is None or gain[0] > best["gain"][0]):
            best = row
    expected = {"schema": "ndu.q4.duration-compute-candidates.v1", "operator_id": K.OPERATOR,
        "baseline": {"id": base["id"], "theta": base["theta"], "value": base["own_value"]},
        "candidates": tuple(rows), "registered_candidates": 12,
        "tie_rule": "Maximum certified gain lower, first registered on equality",
        "status": "HOLD" if best is None else "CERTIFIED_NEW_OBJECTIVE_CANDIDATE",
        "selected_id": "baseline" if best is None else best["id"],
        "selected_theta": base["theta"] if best is None else best["theta"],
        "selected_gain": R.pt(Z) if best is None else best["gain"],
        "ndu_improvement_is_not_quality_improvement": True, "old_gamma08_values_or_ranking_reused": False}
    R.equal(saved, expected, "candidate.complete_registered_new_objective")
    return expected


def verify_noops(saved):
    R.fields(saved, ("schema", "operator_id", "cases", "new_root_constructions",
        "actual_graph_noop_action_added", "comparison_requires_same_law_and_remaining_action_opportunities"), "noops")
    specs = (("negative_origin", F(-1), F(1), F(1, 2000), F(1, 2000), F(1, 1000)),
        ("zero_origin", F(0), F(1), F(1, 2000), F(1, 2000), F(1, 1000)),
        ("positive_origin", F(1), F(1), F(1, 2000), F(1, 2000), F(1, 1000)),
        ("compute_only", F(-1), F(1), F(1, 2000), F(1, 2000), Z),
        ("time_only", F(-1), F(1), Z, Z, F(1, 1000)),
        ("old_discount_same_fees", F(-1), F(4, 5), F(1, 2000), F(1, 2000), F(1, 1000)))
    rows = []
    for name, terminal, gamma, pre, post, ct in specs:
        delta = (gamma - 1) * terminal - pre - gamma * post - ct / 4
        rows.append({"id": name, "terminal_continuation": terminal, "p": (F(1),),
            "h": F(1, 4), "beta": F(1, 2), "gamma": gamma, "pre_compute": pre,
            "post_compute": post, "duration": F(1, 4), "time_price": ct,
            "constant_Gplus": terminal - post, "wait_value": terminal + delta, "gain": delta,
            "same_operator_as_main": gamma == 1})
    R.equal(saved, {"schema": "ndu.q4.duration-compute-noops.v1", "operator_id": K.OPERATOR,
            "cases": tuple(rows), "new_root_constructions": 0, "actual_graph_noop_action_added": False,
            "comparison_requires_same_law_and_remaining_action_opportunities": True}, "all_six_noops")
    R.equal(tuple(x["gain"] for x in rows[:3]), (F(-1, 800),) * 3, "origin_translation_exact")
    R.equal(rows[3]["gain"], F(-1, 1000), "compute_only_noop")
    R.equal(rows[4]["gain"], F(-1, 4000), "time_only_noop")
    R.equal(rows[5]["gain"], F(3977, 20000), "old_discount_separate_contrast")


def budget(record):
    R.fields(record, ("counts", "caps", "high_water", "counter_scope", "fraction_bits",
                     "root_intermediate_bits", "new_parent_actual_inherited"), "budget")
    caps = {"cases_started": 4096, "cases_completed": 4096, "prefix_candidates": 65536,
            "coordinate_checks": 1048576, "root_constructions": 4096,
            "fraction_operations": 67108864, "comparisons": 8388608}
    R.equal(record["caps"], caps, "budget.fixed_caps")
    R.fields(record["counts"], tuple(caps), "budget.counts")
    for name, cap in caps.items():
        R.need(type(record["counts"][name]) is int and 0 <= record["counts"][name] <= cap,
               "EXPLICIT_ARITHMETIC_COUNT", name)
    for name, value in (("cases_started", 3328), ("cases_completed", 3328), ("root_constructions", 3432)):
        R.equal(record["counts"][name], value, "budget." + name)
    R.equal(record["counter_scope"], "Explicit inherited arithmetic calls only; not Python internals", "budget.scope")
    R.equal(record["fraction_bits"], 8192, "budget.fraction_bits")
    R.equal(record["root_intermediate_bits"], 32768, "budget.root_bits")
    R.equal(record["new_parent_actual_inherited"], False, "budget.no_inherited_actual")
    R.fields(record["high_water"], ("numerator_bits", "denominator_bits", "root_integer_bits"), "budget.high_water")
    for name, cap in (("numerator_bits", 8192), ("denominator_bits", 8192), ("root_integer_bits", 32768)):
        R.need(type(record["high_water"][name]) is int and 0 <= record["high_water"][name] <= cap,
               "REPORTED_HIGH_WATER", name)


def verify(input_raw, physical_input_raw, load, pins, guard):
    registry = K.inputs(input_raw)
    R.equal(K.pin(physical_input_raw), {"bytes": 14846, "sha256": K.PHYSICAL_INPUT_SHA}, "physical_input_original")
    R.need(set(pins) == set(Registry.POSITIVE_NAMES), "ALL_POSITIVE_ORIGINALS", "pins")
    R.equal(pins["INPUT.original.json"], K.pin(input_raw), "new_objective_input")
    R.equal(pins["PHYSICAL_INPUT.original.json"], K.pin(physical_input_raw), "physical_input")
    order = list(Registry.PREFIX_NAMES)
    for i in range(13):
        order.extend("P%02d.%s.json" % (i, k) for k in Registry.POINT_KINDS)
        if i == 0: order.extend(Registry.EXTRA_NAMES)
    order.extend(Registry.TAIL_NAMES)
    R.equal(load("MATH_INDEX.json"), {"schema": "ndu.q4.duration-compute-math-index.v1",
            "files": tuple({"file": n, "pin": pins[n]} for n in order),
            "logical_positive_files": 92, "all_thirteen_fresh_points": True, "old_actual_inherited": False},
            "complete_positive_index")
    before = state(registry[0]["theta"], 0)
    R.equal(load("PARAMETER_STATE_BEFORE.json"), before, "new_objective_initial_state")
    points, calls, controls = [], [], None
    stats = {"rows": 0, "prefixes": 0, "coordinate_relations": 0, "root_pairs": 0}
    def checked_table(graph, saved, beta, tag, choices):
        out = C.table(graph, saved, beta, tag, choices)
        for name in stats: stats[name] += out["kernel_checks"][name]
        return out
    for item in registry:
        guard()
        i, theta, prefix = item["index"], item["theta"], "P%02d" % item["index"]
        graph = load(prefix + ".GRAPH.json")
        RG.verify(graph, theta)
        charges = load(prefix + ".CHARGES.json"); C.ledger(graph, charges)
        own = load(prefix + ".OWN.json")
        verified = checked_table(graph, own, F(1, 2), prefix + "_own", graph["fixed_own_policy"]["choices"])
        moment, reverse = load(prefix + ".MOMENT.json"), load(prefix + ".REVERSE.json")
        forward, backward = D.verify_moment(graph, own, moment), D.verify_reverse(graph, own, reverse)
        gradient = tuple(R.meet(forward[j], backward[j]) for j in range(3))
        decomp = load(prefix + ".DECOMPOSITION.json")
        decomp_root = C.decomposition(graph, own, decomp)
        R.equal(sum(1 for node in graph["nodes"].values() for a in node["actions"]
                    if a["label"] == own["choices"][node["id"]] and a["kind"] == "flow"), 6, prefix + ".six_flow_seeds")
        points.append({"index": i, "id": item["id"], "theta": theta,
            "pins": {k: pins[prefix + "." + k + ".json"] for k in Registry.POINT_KINDS},
            "own_value": verified["root"], "gradient": gradient, "quality_cost_risk": decomp_root,
            "fresh_build_graph_call": i + 1})
        calls.append({"ordinal": i + 1, "id": item["id"], "theta": theta,
                      "entry": "physical_model.build_graph", "all_nodes": 564, "all_actions": 814,
                      "saved_graph_or_old_values_loaded": False})
        if i == 0:
            optimal = load("P00.OPTIMAL.json")
            oc = checked_table(graph, optimal, F(1, 2), "baseline_optimal", None)
            selected = load("P00.SELECTED_OWN.json")
            sc = checked_table(graph, selected, F(1, 2), "baseline_selected", oc["choices"])
            C.decomposition(graph, selected, load("P00.SELECTED_DECOMPOSITION.json"))
            beta0 = load("P00.BETA0_OWN.json")
            bc = checked_table(graph, beta0, F(0), "baseline_beta0", graph["fixed_own_policy"]["choices"])
            bd = C.decomposition(graph, beta0, load("P00.BETA0_DECOMPOSITION.json"))
            gap = R.minus(oc["root"], sc["root"])
            R.need(gap[1] >= 0, "OWN_VERSUS_OPTIMAL_UPPER", "baseline")
            controls = {"optimal_enclosure": oc["root"], "selected_own": sc["root"],
                "selected_own_gap_enclosure": (max(Z, gap[0]), gap[1]),
                "optimal_chosen_action_is_display_only": True, "beta0_same_policy_value": bc["root"],
                "beta0_decomposition": bd, "same_policy_risk_adjustment": R.minus(bc["root"], verified["root"]),
                "fixed_policy_is_not_all_action_optimality": True}
            del optimal, selected, beta0, oc, sc, bc, bd
        del graph, charges, own, verified, moment, reverse, decomp
    R.equal(stats["rows"], 3328, "all_complete_value_endpoints")
    R.equal(stats["root_pairs"], 3120, "all_value_Q96_square_pairs")
    verify_noops(load("NOOP_DIAGNOSTICS.json"))
    R.equal(load("FRESH_CALLS.json"), {"schema": "ndu.q4.duration-compute-calls.v1", "calls": tuple(calls),
             "new_graph_calls": 13, "old_target_reused": False}, "all_fresh_call_records")
    selection = verify_candidates(points, load("CANDIDATE_RECORD.json"))
    eligible = selection["status"] == "CERTIFIED_NEW_OBJECTIVE_CANDIDATE"
    after = state(selection["selected_theta"], 1) if eligible else before
    R.equal(load("PARAMETER_STATE_PENDING.json"), {"schema": "ndu.q4.duration-compute-pending.v1",
         "before": before, "candidate": after, "selected_id": selection["selected_id"], "eligible": eligible,
         "status": "AWAIT_INDEPENDENT_READER" if eligible else "HOLD",
         "parameter_state_committed": False, "root_actual_admission": None}, "pending_full_state")
    summary = load("SUMMARY.json"); budget(summary["kernel_budget"])
    R.equal(summary, {"schema": "ndu.q4.duration-compute-summary.v1", "operator_id": K.OPERATOR,
        "input": K.pin(input_raw), "physical_input": K.pin(physical_input_raw), "points": tuple(points),
        "baseline_controls": controls, "selected_id": selection["selected_id"], "selection_status": selection["status"],
        "complete_graphs": 13, "value_tables": 16, "direction_pairs": 13,
        "physical_nodes": 7332, "physical_action_slots": 10582, "value_rows": 9024,
        "value_action_slots": 13024, "kernel_budget": summary["kernel_budget"],
        "new_gamma1_actual_inherited": False, "reference_units_hardware_calibrated": False,
        "root_actual_admission": None}, "entire_new_summary")
    review = {"schema": "ndu.q4.duration-compute-independent-review.v1", "operator_id": K.OPERATOR,
        "all_positive_originals": 92, "complete_graphs": 13, "value_tables": 16, "direction_pairs": 13,
        "value_kernel_relations": stats, "direction_square_pairs": 312, "total_square_pairs": 3432,
        "new_root_constructions": 0, "producer_or_builder_imports": 0,
        "selected_id": selection["selected_id"], "selected_gain": selection["selected_gain"],
        "selection_status": selection["status"], "hardware_calibration_claimed": False,
        "reported_instruction_counter_recomputed": False, "root_actual_admission": None}
    commit = {"schema": "ndu.q4.duration-compute-verified-state.v1", "before": before, "after": after,
        "selected_id": selection["selected_id"], "status": "COMMITTED_REFERENCE_STATE" if eligible else "HOLD_REFERENCE_STATE",
        "parameter_state_committed": eligible, "new_same_objective_gain": selection["selected_gain"],
        "valid_only_after_all_negative_relations_and_reader_lifecycle": True,
        "persistent_project_weights_modified": False, "root_actual_admission": None}
    return review, commit, points
