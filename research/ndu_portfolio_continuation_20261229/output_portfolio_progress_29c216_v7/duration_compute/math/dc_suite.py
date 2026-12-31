"""Fresh new-objective experiment. Only the root may execute this producer."""
from fractions import Fraction
import hashlib
import physical_model as Physical
import gplus_kernel as G
import q4_boxes as B
import dc_contract as K
import dc_control as C
import dc_directions as D
import dc_registry as Registry

F = Fraction
Z = F(0)


def noops():
    rows = []
    specs = (("negative_origin", F(-1), F(1), K.P, K.P, K.TIME_PRICE),
             ("zero_origin", F(0), F(1), K.P, K.P, K.TIME_PRICE),
             ("positive_origin", F(1), F(1), K.P, K.P, K.TIME_PRICE),
             ("compute_only", F(-1), F(1), K.P, K.P, Z),
             ("time_only", F(-1), F(1), Z, Z, K.TIME_PRICE),
             ("old_discount_same_fees", F(-1), F(4, 5), K.P, K.P, K.TIME_PRICE))
    for label, terminal, gamma, pre, post, price in specs:
        net = terminal - post
        wait = gamma * net - pre - K.H * price
        gain = wait - terminal
        rows.append({"id": label, "terminal_continuation": terminal, "p": (F(1),),
                     "h": K.H, "beta": K.BETA, "gamma": gamma, "pre_compute": pre,
                     "post_compute": post, "duration": K.H, "time_price": price,
                     "constant_Gplus": net, "wait_value": wait, "gain": gain,
                     "same_operator_as_main": gamma == 1})
    B.need(all(x["gain"] < 0 for x in rows[:5]) and rows[5]["gain"] > 0
           and rows[0]["gain"] == rows[1]["gain"] == rows[2]["gain"],
           "No waiting reward and constant-origin invariance, separate contrast")
    return {"schema": "ndu.q4.duration-compute-noops.v1", "operator_id": K.OPERATOR,
            "cases": tuple(rows), "new_root_constructions": 0,
            "actual_graph_noop_action_added": False,
            "comparison_requires_same_law_and_remaining_action_opportunities": True}


def state(theta, generation):
    return {"schema": "ndu.q4.duration-compute-reference-state.v1", "generation": generation,
            "operator_id": K.OPERATOR, "theta": theta, "gamma": F(1), "h": K.H,
            "beta": K.BETA, "compute_unit_price": K.P, "time_unit_price": K.TIME_PRICE,
            "external_mu": (F(1, 2), F(1, 2)), "policy_id": K.POLICY}


def candidates(points):
    base = points[0]
    rows = []
    for p in points[1:]:
        delta = B.sub(p["own_value"], base["own_value"])
        changes = {name: p["quality_cost_risk"][name] - base["quality_cost_risk"][name]
                   for name in ("quality", "compute_fee", "duration", "time_fee", "total_cash_fee")}
        changes["risk_cost"] = B.sub(p["quality_cost_risk"]["risk_cost"], base["quality_cost_risk"]["risk_cost"])
        rows.append({"index": p["index"], "id": p["id"], "theta": p["theta"],
                     "value": p["own_value"], "gain": delta, "eligible": delta[0] > 0,
                     "quality_and_cost_changes": changes,
                     "nominal_quality_strictly_improved": changes["quality"] > 0,
                     "fresh_new_objective": True})
    eligible = [r for r in rows if r["eligible"]]
    chosen = max(eligible, key=lambda r: r["gain"][0]) if eligible else None
    return {"schema": "ndu.q4.duration-compute-candidates.v1", "operator_id": K.OPERATOR,
            "baseline": {"id": base["id"], "theta": base["theta"], "value": base["own_value"]},
            "candidates": tuple(rows), "registered_candidates": 12,
            "tie_rule": "Maximum certified gain lower, first registered on equality",
            "status": "CERTIFIED_NEW_OBJECTIVE_CANDIDATE" if chosen else "HOLD",
            "selected_id": chosen["id"] if chosen else "baseline",
            "selected_theta": chosen["theta"] if chosen else base["theta"],
            "selected_gain": chosen["gain"] if chosen else B.point(Z),
            "ndu_improvement_is_not_quality_improvement": True,
            "old_gamma08_values_or_ranking_reused": False}


def produce(input_raw, physical_input_raw, emit, guard):
    registry = K.inputs(input_raw)
    K.need(K.pin(physical_input_raw) == {"bytes": 14846, "sha256": K.PHYSICAL_INPUT_SHA},
           "Original physical input, distinct from new utility input")
    budget, files = G.KernelBudget(K.CASE_CAP), []
    def rawsave(name, raw):
        guard(); emit(name, raw); files.append({"file": name, "pin": K.pin(raw)})
    def save(name, value):
        rawsave(name, B.canonical_bytes(value, K.FILE_CAP))
    rawsave("INPUT.original.json", input_raw)
    rawsave("PHYSICAL_INPUT.original.json", physical_input_raw)
    before = state(registry[0]["theta"], 0)
    save("PARAMETER_STATE_BEFORE.json", before)
    points, calls, controls = [], [], None
    for item in registry:
        guard()
        i, theta = item["index"], item["theta"]
        prefix = "P%02d" % i
        graph = Physical.build_graph(theta)
        own = C.evaluate(graph, K.BETA, budget, prefix + "_own", graph["fixed_own_policy"]["choices"], guard)
        charge = C.ledger(graph)
        moment = D.moment_jvp(graph, own, budget, guard)
        reverse = D.reverse(graph, own, budget, guard)
        gradient = tuple(B.intersect(moment["gradient"][j], reverse["gradient"][j]) for j in range(3))
        decomp = C.decomposition(graph, own, guard)
        outputs = dict(zip(Registry.POINT_KINDS, (graph, charge, own, moment, reverse, decomp)))
        point_pins = {}
        for kind in Registry.POINT_KINDS:
            name = prefix + "." + kind + ".json"
            save(name, outputs[kind]); point_pins[kind] = files[-1]["pin"]
        points.append({"index": i, "id": item["id"], "theta": theta, "pins": point_pins,
                       "own_value": own["root"], "gradient": gradient,
                       "quality_cost_risk": decomp["root"], "fresh_build_graph_call": i + 1})
        calls.append({"ordinal": i + 1, "id": item["id"], "theta": theta,
                      "entry": "physical_model.build_graph", "all_nodes": 564, "all_actions": 814,
                      "saved_graph_or_old_values_loaded": False})
        if i == 0:
            optimal = C.evaluate(graph, K.BETA, budget, "baseline_optimal", None, guard)
            selected = C.evaluate(graph, K.BETA, budget, "baseline_selected", optimal["choices"], guard)
            selected_d = C.decomposition(graph, selected, guard)
            beta0 = C.evaluate(graph, F(0), budget, "baseline_beta0", graph["fixed_own_policy"]["choices"], guard)
            beta0_d = C.decomposition(graph, beta0, guard)
            for name, value in zip(Registry.EXTRA_NAMES, (optimal, selected, selected_d, beta0, beta0_d)):
                save(name, value)
            gap = B.sub(optimal["root"], selected["root"])
            B.need(gap[1] >= 0, "Feasible selected own versus optimal upper")
            controls = {"optimal_enclosure": optimal["root"], "selected_own": selected["root"],
                        "selected_own_gap_enclosure": (max(Z, gap[0]), gap[1]),
                        "optimal_chosen_action_is_display_only": True,
                        "beta0_same_policy_value": beta0["root"], "beta0_decomposition": beta0_d["root"],
                        "same_policy_risk_adjustment": B.sub(beta0["root"], own["root"]),
                        "fixed_policy_is_not_all_action_optimality": True}
            del optimal, selected, selected_d, beta0, beta0_d
        del outputs, graph, own, charge, moment, reverse, decomp
    B.need(budget.counts["cases_started"] == budget.counts["cases_completed"] == 3328
           and budget.counts["root_constructions"] == 3432, "Complete fixed new work accounting")
    save("NOOP_DIAGNOSTICS.json", noops())
    save("FRESH_CALLS.json", {"schema": "ndu.q4.duration-compute-calls.v1", "calls": tuple(calls),
                             "new_graph_calls": 13, "old_target_reused": False})
    selection = candidates(points)
    save("CANDIDATE_RECORD.json", selection)
    selected = selection["status"] == "CERTIFIED_NEW_OBJECTIVE_CANDIDATE"
    after = state(selection["selected_theta"], 1) if selected else before
    pending = {"schema": "ndu.q4.duration-compute-pending.v1", "before": before, "candidate": after,
               "selected_id": selection["selected_id"], "eligible": selected,
               "status": "AWAIT_INDEPENDENT_READER" if selected else "HOLD",
               "parameter_state_committed": False, "root_actual_admission": None}
    save("PARAMETER_STATE_PENDING.json", pending)
    summary = {"schema": "ndu.q4.duration-compute-summary.v1", "operator_id": K.OPERATOR,
               "input": K.pin(input_raw), "physical_input": K.pin(physical_input_raw),
               "points": tuple(points), "baseline_controls": controls,
               "selected_id": selection["selected_id"], "selection_status": selection["status"],
               "complete_graphs": 13, "value_tables": 16, "direction_pairs": 13,
               "physical_nodes": 7332, "physical_action_slots": 10582,
               "value_rows": 9024, "value_action_slots": 13024, "kernel_budget": budget.record(),
               "new_gamma1_actual_inherited": False, "reference_units_hardware_calibrated": False,
               "root_actual_admission": None}
    save("SUMMARY.json", summary)
    expected = list(Registry.PREFIX_NAMES)
    for i in range(13):
        expected.extend("P%02d.%s.json" % (i, k) for k in Registry.POINT_KINDS)
        if i == 0: expected.extend(Registry.EXTRA_NAMES)
    expected.extend(Registry.TAIL_NAMES)
    B.need(tuple(x["file"] for x in files) == tuple(expected), "Complete ordered original output set")
    emit("MATH_INDEX.json", B.canonical_bytes({"schema": "ndu.q4.duration-compute-math-index.v1",
         "files": tuple(files), "logical_positive_files": len(files) + 1,
         "all_thirteen_fresh_points": True, "old_actual_inherited": False}, K.FILE_CAP))
    return summary
