"""Independent complete joint saved relations; no builder/producer/root imports."""
from fractions import Fraction as F
import q4_read_exact as R
import q4_read_graph as RG
import dcr_control as C
import jpr_directions as D
import jp_contract as J
import jp_registry as Registry

Z=F(0)


def certificate(graph, optimal, own):
    nodes={};all_strict=True;flows=0
    for key in optimal["node_order"]:
        label=own["choices"][key]
        R.equal(label,optimal["choices"][key],key+".selected_hint_own")
        competitors=[];selected_lower=None
        for row in optimal["rows"][key]["actions"]:
            if row["action"]==label:selected_lower=row["value"][0]
            else:competitors.append({"action":row["action"],"upper":row["value"][1]})
        R.need(selected_lower is not None,"LEGAL_SELECTED_LABEL",key)
        margin=None
        if competitors:
            highest=max(x["upper"] for x in competitors)
            margin=selected_lower-highest
        yes=(not competitors) or margin>0
        all_strict=all_strict and yes
        nodes[key]={"chosen":label,"chosen_lower":selected_lower,"competitors":tuple(competitors),
                    "margin":margin,"strict":yes}
        action=next(a for a in graph["nodes"][key]["actions"] if a["label"]==label)
        flows+=int(action["kind"]=="flow")
    gaplo=max(Z,optimal["root"][0]-own["root"][1])
    gaphi=optimal["root"][1]-own["root"][0]
    R.need(gaphi>=gaplo and flows<=52,"VALID_OPTIMALITY_GAP","certificate")
    return {"schema":"ndu.q4.joint-optimality-certificate.v1","policy_identity":J.policy_identity(own["choices"]),
        "gap":(gaplo,gaphi),"all_state_action_margins":nodes,"strict_all_state_unique_optimal_policy":all_strict,
        "selected_flow_nodes":flows,"max_lower_hint_alone_is_not_exact_argmax":True,
        "gradient_scope":"FROZEN_SELECTED_POLICY","bellman_gradient_also_qualified_by_strict_margin":all_strict}


def difference(a,b):
    out={}
    for name in ("quality","compute_fee","duration","time_fee","total_cash_fee"):
        out[name]=a[name]-b[name]
    out["risk_cost"]=(a["risk_cost"][0]-b["risk_cost"][1],a["risk_cost"][1]-b["risk_cost"][0])
    return out


def expected_candidates(points, fixed, decomp):
    base=points[0]
    fixed_refined=R.meet(fixed,(fixed[0],base["optimal_value"][1]))
    pgain=R.minus(base["own_value"],fixed_refined)
    rows=[];winner=None
    for point in points[1:]:
        gain=(point["own_value"][0]-base["optimal_value"][1],
              point["own_value"][1]-base["optimal_value"][0])
        eligible=point["own_value"][0]>base["optimal_value"][1]
        row={"index":point["index"],"id":point["id"],"theta":point["theta"],
            "optimal_value":point["optimal_value"],"own_value":point["own_value"],
            "policy_identity":point["policy_identity"],"own_optimal_gap":point["certificate"]["gap"],
            "gain_over_baseline_optimal":gain,"eligible":eligible,
            "gain_over_baseline_selected":R.minus(point["own_value"],base["own_value"]),
            "gain_over_original_fixed":R.minus(point["own_value"],fixed_refined),
            "changes_vs_baseline_selected":difference(point["quality_cost_risk"],base["quality_cost_risk"]),
            "changes_vs_original_fixed":difference(point["quality_cost_risk"],decomp),
            "frozen_policy_gradient":point["gradient"],"max_or_selection_differentiated":False}
        rows.append(row)
        if eligible and (winner is None or gain[0]>winner["gain_over_baseline_optimal"][0]):winner=row
    policy_ok=pgain[0]>0
    selected=None
    if winner is not None:
        selected=next(x for x in points if x["id"]==winner["id"])
        status="PARAMETER_AND_POLICY_IMPROVEMENT"
    elif policy_ok:
        selected=base;status="POLICY_ONLY_IMPROVEMENT"
    else:status="HOLD"
    value=selected["own_value"] if selected is not None else fixed_refined
    filename="P%02d.SELECTED_OWN.json"%selected["index"] if selected is not None else "BASELINE_FIXED_OWN.json"
    best_lower=max(p["own_value"][0] for p in points)
    all_upper=max(p["optimal_value"][1] for p in points)
    R.need(best_lower<=all_upper and value[0]<=all_upper,"FINITE_REGISTRY_BOUND","candidate")
    gain=R.minus(value,fixed_refined) if selected is not None else R.pt(Z)
    R.need(selected is None or gain[0]>0,"STRICT_REFERENCE_IMPROVEMENT","candidate")
    return {"schema":"ndu.q4.joint-candidates.v1","operator_id":J.OPERATOR,"experiment":J.EXPERIMENT,
        "baseline":{"id":base["id"],"theta":base["theta"],"optimal_value":base["optimal_value"],
            "selected_own_value":base["own_value"],"original_fixed_own":fixed,
            "refined_original_fixed_own":fixed_refined,"policy_only_gain":pgain,"policy_only_eligible":policy_ok},
        "candidates":tuple(rows),"registered_candidates":12,
        "tie_rule":"Max gain lower over baseline optimal upper; first registered on equality",
        "parameter_gate":"candidate own lower > baseline optimal upper",
        "parameter_status":"CERTIFIED" if winner is not None else "HOLD","status":status,
        "selected_id":selected["id"] if selected is not None else "baseline",
        "selected_theta":selected["theta"] if selected is not None else base["theta"],
        "selected_own_file":filename,"selected_value":value,"gain_over_previous_reference":gain,
        "finite_registry_optimum_enclosure":(best_lower,all_upper),"submitted_policy_registry_gap_upper":all_upper-value[0],
        "continuous_parameter_global_optimum_claimed":False,"ndu_gain_is_not_quality_gain":True,
        "old_fixed_policy_ranking_used":False}


def verify_candidates(points,fixed,decomp,saved):
    expected=expected_candidates(points,fixed,decomp)
    R.equal(saved,expected,"joint.complete_candidates")
    return expected


def expected_pending(before,points,selection):
    after=before
    if selection["status"]!="HOLD":
        point=next(x for x in points if x["id"]==selection["selected_id"])
        after=J.state(point["theta"],point["policy_choices"],1,point["id"])
    return {"schema":"ndu.q4.joint-pending-state.v1","before":before,"candidate":after,
        "selection_status":selection["status"],"selected_id":selection["selected_id"],
        "status":"HOLD" if selection["status"]=="HOLD" else "AWAIT_INDEPENDENT_READER",
        "state_committed":False,"actual":None}


def budget(record,index,flows):
    R.fields(record,("counts","caps","high_water","counter_scope","fraction_bits","root_intermediate_bits","new_parent_actual_inherited"),"budget")
    caps={"cases_started":1024,"cases_completed":1024,"prefix_candidates":16384,
          "coordinate_checks":262144,"root_constructions":1024,"fraction_operations":16777216,"comparisons":2097152}
    R.equal(record["caps"],caps,"budget.fixed_point_caps")
    R.fields(record["counts"],tuple(caps),"budget.counts")
    for key,cap in caps.items():
        x=record["counts"][key]
        R.need(type(x) is int and 0<=x<=cap,"EXPLICIT_BUDGET_COUNTER",key)
    calls=624 if index==0 else 416
    R.equal(record["counts"]["cases_started"],calls,"budget.started")
    R.equal(record["counts"]["cases_completed"],calls,"budget.completed")
    R.equal(record["counts"]["root_constructions"],calls+4*flows,"budget.roots")
    R.equal(record["counter_scope"],"Explicit inherited arithmetic calls only; not Python internals","budget.scope")
    R.equal(record["fraction_bits"],8192,"budget.fraction_bits")
    R.equal(record["root_intermediate_bits"],32768,"budget.root_bits")
    R.equal(record["new_parent_actual_inherited"],False,"budget.actual")
    R.fields(record["high_water"],("numerator_bits","denominator_bits","root_integer_bits"),"budget.high_water")
    for key,cap in (("numerator_bits",8192),("denominator_bits",8192),("root_integer_bits",32768)):
        x=record["high_water"][key]
        R.need(type(x) is int and 0<=x<=cap,"REPORTED_HIGH_WATER",key)


def verify(joint_raw,duration_raw,physical_raw,load,pins,guard):
    registry=J.registry(joint_raw,duration_raw,physical_raw)
    R.need(set(pins)==set(Registry.POSITIVE_NAMES),"ALL_JOINT_ORIGINALS","pins")
    for name,raw in (("INPUT.original.json",joint_raw),("DURATION_INPUT.original.json",duration_raw),("PHYSICAL_INPUT.original.json",physical_raw)):
        R.equal(pins[name],J.pin(raw),name)
    order=list(Registry.PREFIX_NAMES)
    for i in range(13):
        order.extend("P%02d.%s.json"%(i,k) for k in Registry.POINT_KINDS)
        if i==0:order.extend(Registry.EXTRA_NAMES)
    order.extend(Registry.TAIL_NAMES)
    R.equal(load("MATH_INDEX.json"),{"schema":"ndu.q4.joint-math-index.v1",
        "files":tuple({"file":n,"pin":pins[n]} for n in order),"logical_positive_files":102,
        "fresh_points":13,"actual_inherited":False},"joint.complete_math_index")
    points=[];calls=[];fixed_value=None;fixed_decomposition=None;before=None
    stats={"rows":0,"prefixes":0,"coordinate_relations":0,"root_pairs":0}
    def table(graph,saved,tag,choices):
        result=C.table(graph,saved,F(1,2),tag,choices)
        for key in stats:stats[key]+=result["kernel_checks"][key]
        return result
    for item in registry:
        guard();i=item["index"];prefix="P%02d"%i
        graph=load(prefix+".GRAPH.json");RG.verify(graph,item["theta"])
        charges=load(prefix+".CHARGES.json");C.ledger(graph,charges)
        optimal=load(prefix+".OPTIMAL.json");oc=table(graph,optimal,prefix+"_opt",None)
        own=load(prefix+".SELECTED_OWN.json");wc=table(graph,own,prefix+"_own",oc["choices"])
        decomp=load(prefix+".DECOMPOSITION.json");dc=C.decomposition(graph,own,decomp)
        moment=load(prefix+".MOMENT.json");reverse=load(prefix+".REVERSE.json")
        forward=D.verify_moment(graph,own,moment);backward=D.verify_reverse(graph,own,reverse)
        gradient=tuple(R.meet(forward[j],backward[j]) for j in range(3))
        cert=certificate(graph,optimal,own)
        points.append({"index":i,"id":item["id"],"theta":item["theta"],
            "pins":{k:pins[prefix+"."+k+".json"] for k in Registry.POINT_KINDS},
            "optimal_value":oc["root"],"own_value":wc["root"],"policy_choices":dict(wc["choices"]),
            "policy_identity":J.policy_identity(wc["choices"]),"certificate":cert,"gradient":gradient,
            "quality_cost_risk":dc,"fresh_build_graph_call":i+1})
        calls.append({"ordinal":i+1,"theta_id":item["id"],"theta":item["theta"],
            "entry":"physical_model.build_graph","nodes":564,"actions":814,"old_graph_or_value_loaded":False})
        if i==0:
            before=J.state(item["theta"],graph["fixed_own_policy"]["choices"],0,item["id"])
            R.equal(load("STATE_BEFORE.json"),before,"joint.before")
            fixed=load("BASELINE_FIXED_OWN.json")
            fc=table(graph,fixed,"baseline_fixed",graph["fixed_own_policy"]["choices"])
            fd=C.decomposition(graph,fixed,load("BASELINE_FIXED_DECOMPOSITION.json"))
            fixed_value,fixed_decomposition=fc["root"],fd
            del fixed,fc,fd
        del graph,charges,optimal,own,decomp,moment,reverse,oc,wc
    R.equal(stats["rows"],5616,"joint.value_endpoint_count")
    R.equal(stats["root_pairs"],5616,"joint.value_square_pairs")
    R.equal(load("FRESH_CALLS.json"),{"schema":"ndu.q4.joint-fresh-calls.v1","calls":tuple(calls),"count":13},"joint.calls")
    selection=verify_candidates(points,fixed_value,fixed_decomposition,load("CANDIDATE_RECORD.json"))
    pend=expected_pending(before,points,selection)
    R.equal(load("STATE_PENDING.json"),pend,"joint.pending_state")
    summary=load("SUMMARY.json")
    R.need(type(summary["point_budgets"]) in (list,tuple) and len(summary["point_budgets"])==13,"ALL_POINT_BUDGETS","summary")
    records=[]
    for point,record in zip(points,summary["point_budgets"]):
        R.fields(record,("theta_id","selected_flow_nodes","budget"),"point_budget")
        R.equal(record["theta_id"],point["id"],"budget.theta")
        R.equal(record["selected_flow_nodes"],point["certificate"]["selected_flow_nodes"],"budget.flow_count")
        budget(record["budget"],point["index"],record["selected_flow_nodes"])
        records.append(record)
    roots=4*sum(p["certificate"]["selected_flow_nodes"] for p in points)
    expected={"schema":"ndu.q4.joint-summary.v1","operator_id":J.OPERATOR,"experiment":J.EXPERIMENT,
        "input":J.pin(joint_raw),"duration_input":J.pin(duration_raw),"physical_input":J.pin(physical_raw),
        "points":tuple(points),"original_fixed_value":fixed_value,"original_fixed_decomposition":fixed_decomposition,
        "point_budgets":tuple(records),"complete_graphs":13,"value_tables":27,"direction_pairs":13,
        "physical_nodes":7332,"physical_action_slots":10582,"value_rows":15228,"value_action_slots":21978,
        "value_point_calls":5616,"value_root_constructions":5616,"direction_root_constructions":roots,
        "selection_status":selection["status"],"selected_id":selection["selected_id"],
        "parameter_status":selection["parameter_status"],"all_candidates_retained":True,
        "continuous_parameter_global_optimum_claimed":False,"actual":None}
    R.equal(summary,expected,"joint.complete_summary")
    review={"schema":"ndu.q4.joint-independent-review.v1","operator_id":J.OPERATOR,
        "complete_graphs":13,"value_tables":27,"frozen_policy_direction_pairs":13,
        "logical_positive_files":102,"value_kernel_relations":stats,"direction_square_pairs":roots,
        "total_square_pairs":5616+roots,"new_root_constructions":0,"builder_or_producer_imports":0,
        "selection_status":selection["status"],"selected_id":selection["selected_id"],
        "parameter_status":selection["parameter_status"],"finite_registry_bound":selection["finite_registry_optimum_enclosure"],
        "submitted_registry_gap_upper":selection["submitted_policy_registry_gap_upper"],"actual":None}
    commit={"schema":"ndu.q4.joint-verified-state.v1","before":before,"after":pend["candidate"],
        "status":"HOLD_REFERENCE_STATE" if selection["status"]=="HOLD" else "COMMITTED_REFERENCE_STATE",
        "joint_improvement_kind":selection["status"],"parameter_status":selection["parameter_status"],
        "selected_id":selection["selected_id"],"state_committed":selection["status"]!="HOLD",
        "same_objective_gain":selection["gain_over_previous_reference"],
        "valid_only_after_all_negative_relations_and_reader_lifecycle":True,"project_weights_modified":False,"actual":None}
    context={"points":points,"fixed_value":fixed_value,"fixed_decomposition":fixed_decomposition,
             "pending":pend,"summary":expected}
    return review,commit,context
