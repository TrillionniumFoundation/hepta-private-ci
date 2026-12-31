"""Fresh thirteen-point joint reference search; source-only until root execution."""
from fractions import Fraction as F
import physical_model as Physical
import gplus_kernel as G
import q4_boxes as B
import dc_control as C
import dc_contract as K
import jp_contract as J
import jp_directions as D
import jp_registry as Registry

Z = F(0)


def certificate(graph, optimal, own):
    margins, strict = {}, True
    for key in optimal["node_order"]:
        row = optimal["rows"][key]
        selected = next(x for x in row["actions"] if x["action"] == optimal["choices"][key])
        others = tuple({"action":x["action"],"upper":x["value"][1]} for x in row["actions"] if x["action"] != selected["action"])
        margin = selected["value"][0] - max(x["upper"] for x in others) if others else None
        certified = margin is None or margin > 0
        strict = strict and certified
        margins[key] = {"chosen":selected["action"],"chosen_lower":selected["value"][0],
                        "competitors":others,"margin":margin,"strict":certified}
    gap = B.sub(optimal["root"], own["root"])
    B.need(gap[1] >= 0, "Feasible selected policy versus valid optimal upper")
    flows = sum(1 for key,node in graph["nodes"].items()
                for a in node["actions"] if a["label"] == own["choices"][key] and a["kind"] == "flow")
    B.need(flows <= J.MAX_SELECTED_FLOWS, "One selected flow per flow-capable state")
    return {"schema":"ndu.q4.joint-optimality-certificate.v1","policy_identity":J.policy_identity(own["choices"]),
            "gap":(max(Z,gap[0]),gap[1]),"all_state_action_margins":margins,
            "strict_all_state_unique_optimal_policy":strict,"selected_flow_nodes":flows,
            "max_lower_hint_alone_is_not_exact_argmax":True,
            "gradient_scope":"FROZEN_SELECTED_POLICY",
            "bellman_gradient_also_qualified_by_strict_margin":strict}


def changes(current, baseline):
    out = {k:current[k]-baseline[k] for k in ("quality","compute_fee","duration","time_fee","total_cash_fee")}
    out["risk_cost"] = B.sub(current["risk_cost"],baseline["risk_cost"])
    return out


def select(points, fixed_value, fixed_decomposition):
    base = points[0]
    refined_fixed = B.intersect(fixed_value,(fixed_value[0],base["optimal_value"][1]))
    policy_gain = B.sub(base["own_value"],refined_fixed)
    rows = []
    for p in points[1:]:
        gain = B.sub(p["own_value"],base["optimal_value"])
        rows.append({"index":p["index"],"id":p["id"],"theta":p["theta"],
            "optimal_value":p["optimal_value"],"own_value":p["own_value"],
            "policy_identity":p["policy_identity"],"own_optimal_gap":p["certificate"]["gap"],
            "gain_over_baseline_optimal":gain,"eligible":gain[0]>0,
            "gain_over_baseline_selected":B.sub(p["own_value"],base["own_value"]),
            "gain_over_original_fixed":B.sub(p["own_value"],refined_fixed),
            "changes_vs_baseline_selected":changes(p["quality_cost_risk"],base["quality_cost_risk"]),
            "changes_vs_original_fixed":changes(p["quality_cost_risk"],fixed_decomposition),
            "frozen_policy_gradient":p["gradient"],"max_or_selection_differentiated":False})
    admissible = [x for x in rows if x["eligible"]]
    winner = max(admissible,key=lambda x:x["gain_over_baseline_optimal"][0]) if admissible else None
    policy_ok = policy_gain[0]>0
    if winner is not None:
        chosen = points[winner["index"]]
        status, source = "PARAMETER_AND_POLICY_IMPROVEMENT", "P%02d.SELECTED_OWN.json" % winner["index"]
    elif policy_ok:
        chosen = base
        status, source = "POLICY_ONLY_IMPROVEMENT", "P00.SELECTED_OWN.json"
    else:
        chosen = None
        status, source = "HOLD", "BASELINE_FIXED_OWN.json"
    value = chosen["own_value"] if chosen else refined_fixed
    lo = max(p["own_value"][0] for p in points)
    hi = max(p["optimal_value"][1] for p in points)
    B.need(lo<=hi and value[0]<=hi,"Finite-registry global upper")
    gain_current = B.sub(value,refined_fixed) if chosen else B.point(Z)
    if chosen: B.need(gain_current[0]>0,"Every committed reference state strictly improves old feasible own")
    return {"schema":"ndu.q4.joint-candidates.v1","operator_id":J.OPERATOR,"experiment":J.EXPERIMENT,
        "baseline":{"id":base["id"],"theta":base["theta"],"optimal_value":base["optimal_value"],
            "selected_own_value":base["own_value"],"original_fixed_own":fixed_value,
            "refined_original_fixed_own":refined_fixed,"policy_only_gain":policy_gain,
            "policy_only_eligible":policy_ok},
        "candidates":tuple(rows),"registered_candidates":12,
        "tie_rule":"Max gain lower over baseline optimal upper; first registered on equality",
        "parameter_gate":"candidate own lower > baseline optimal upper",
        "parameter_status":"CERTIFIED" if winner else "HOLD",
        "status":status,"selected_id":chosen["id"] if chosen else "baseline",
        "selected_theta":chosen["theta"] if chosen else base["theta"],
        "selected_own_file":source,"selected_value":value,"gain_over_previous_reference":gain_current,
        "finite_registry_optimum_enclosure":(lo,hi),"submitted_policy_registry_gap_upper":hi-value[0],
        "continuous_parameter_global_optimum_claimed":False,
        "ndu_gain_is_not_quality_gain":True,"old_fixed_policy_ranking_used":False}


def pending(before, points, selection):
    if selection["status"] == "HOLD":
        after = before
    else:
        point = next(p for p in points if p["id"] == selection["selected_id"])
        after = J.state(point["theta"],point["policy_choices"],1,point["id"])
    return {"schema":"ndu.q4.joint-pending-state.v1","before":before,"candidate":after,
            "selection_status":selection["status"],"selected_id":selection["selected_id"],
            "status":"HOLD" if selection["status"]=="HOLD" else "AWAIT_INDEPENDENT_READER",
            "state_committed":False,"actual":None}


def produce(joint_raw, duration_raw, physical_raw, emit, guard):
    registry = J.registry(joint_raw,duration_raw,physical_raw)
    files, points, calls, records = [], [], [], []
    def rawsave(name,raw):
        guard();emit(name,raw);files.append({"file":name,"pin":J.pin(raw)})
    def save(name,obj):rawsave(name,B.canonical_bytes(obj,J.FILE_CAP))
    rawsave("INPUT.original.json",joint_raw)
    rawsave("DURATION_INPUT.original.json",duration_raw)
    rawsave("PHYSICAL_INPUT.original.json",physical_raw)
    before, fixed_value, fixed_decomposition = None,None,None
    for item in registry:
        guard();index=item["index"];prefix="P%02d"%index
        graph=Physical.build_graph(item["theta"])
        if index==0:
            before=J.state(item["theta"],graph["fixed_own_policy"]["choices"],0,item["id"])
            save("STATE_BEFORE.json",before)
        budget=G.KernelBudget(J.POINT_BUDGET)
        optimal=C.evaluate(graph,K.BETA,budget,prefix+"_opt",None,guard)
        own=C.evaluate(graph,K.BETA,budget,prefix+"_own",optimal["choices"],guard)
        charges=C.ledger(graph)
        decomp=C.decomposition(graph,own,guard)
        moment=D.moment_jvp(graph,own,budget,guard)
        reverse=D.reverse(graph,own,budget,guard)
        gradient=tuple(B.intersect(moment["gradient"][j],reverse["gradient"][j]) for j in range(3))
        cert=certificate(graph,optimal,own)
        output=dict(zip(Registry.POINT_KINDS,(graph,charges,optimal,own,decomp,moment,reverse)))
        point_pins={}
        for kind in Registry.POINT_KINDS:
            save(prefix+"."+kind+".json",output[kind]);point_pins[kind]=files[-1]["pin"]
        points.append({"index":index,"id":item["id"],"theta":item["theta"],"pins":point_pins,
            "optimal_value":optimal["root"],"own_value":own["root"],"policy_choices":dict(own["choices"]),
            "policy_identity":J.policy_identity(own["choices"]),"certificate":cert,"gradient":gradient,
            "quality_cost_risk":decomp["root"],"fresh_build_graph_call":index+1})
        if index==0:
            fixed=C.evaluate(graph,K.BETA,budget,"baseline_fixed",graph["fixed_own_policy"]["choices"],guard)
            fd=C.decomposition(graph,fixed,guard)
            save("BASELINE_FIXED_OWN.json",fixed);save("BASELINE_FIXED_DECOMPOSITION.json",fd)
            fixed_value,fixed_decomposition=fixed["root"],fd["root"]
            del fixed,fd
        expected_cases=208*(3 if index==0 else 2)
        B.need(budget.counts["cases_started"]==budget.counts["cases_completed"]==expected_cases and
               budget.counts["root_constructions"]==expected_cases+4*cert["selected_flow_nodes"],
               "Complete per-point value and selected-policy root accounting")
        records.append({"theta_id":item["id"],"selected_flow_nodes":cert["selected_flow_nodes"],"budget":budget.record()})
        calls.append({"ordinal":index+1,"theta_id":item["id"],"theta":item["theta"],
                      "entry":"physical_model.build_graph","nodes":564,"actions":814,
                      "old_graph_or_value_loaded":False})
        del output,graph,optimal,own,charges,decomp,moment,reverse,budget
    save("FRESH_CALLS.json",{"schema":"ndu.q4.joint-fresh-calls.v1","calls":tuple(calls),"count":13})
    selection=select(points,fixed_value,fixed_decomposition)
    save("CANDIDATE_RECORD.json",selection)
    save("STATE_PENDING.json",pending(before,points,selection))
    summary={"schema":"ndu.q4.joint-summary.v1","operator_id":J.OPERATOR,"experiment":J.EXPERIMENT,
        "input":J.pin(joint_raw),"duration_input":J.pin(duration_raw),"physical_input":J.pin(physical_raw),
        "points":tuple(points),"original_fixed_value":fixed_value,"original_fixed_decomposition":fixed_decomposition,
        "point_budgets":tuple(records),"complete_graphs":13,"value_tables":27,"direction_pairs":13,
        "physical_nodes":7332,"physical_action_slots":10582,"value_rows":15228,"value_action_slots":21978,
        "value_point_calls":5616,"value_root_constructions":5616,
        "direction_root_constructions":4*sum(x["selected_flow_nodes"] for x in records),
        "selection_status":selection["status"],"selected_id":selection["selected_id"],
        "parameter_status":selection["parameter_status"],"all_candidates_retained":True,
        "continuous_parameter_global_optimum_claimed":False,"actual":None}
    save("SUMMARY.json",summary)
    expected=list(Registry.PREFIX_NAMES)
    for i in range(13):
        expected.extend("P%02d.%s.json"%(i,k) for k in Registry.POINT_KINDS)
        if i==0:expected.extend(Registry.EXTRA_NAMES)
    expected.extend(Registry.TAIL_NAMES)
    B.need(tuple(x["file"] for x in files)==tuple(expected),"All ordered joint originals")
    emit("MATH_INDEX.json",B.canonical_bytes({"schema":"ndu.q4.joint-math-index.v1","files":tuple(files),
         "logical_positive_files":102,"fresh_points":13,"actual_inherited":False},J.FILE_CAP))
    return summary
