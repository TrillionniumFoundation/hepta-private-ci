"""Independent saved equations and partition replay. No producer or roots."""
from fractions import Fraction as F
import q4_read_exact as R
import q4_read_graph as Graph
import dcr_control as Values
import cell_contract as K

ZERO=F(0)
LIPSCHITZ=(F(8334409,163840000),F(3214409,81920000),F(12974409,163840000))


def saved_budget(record):
    R.fields(record,("counts","caps","high_water","counter_scope","fraction_bits",
                     "root_intermediate_bits","new_parent_actual_inherited"),"cell.budget")
    caps={"cases_started":416,"cases_completed":416,"prefix_candidates":6656,
          "coordinate_checks":106496,"root_constructions":416,
          "fraction_operations":6815744,"comparisons":851968}
    R.equal(record["caps"],caps,"cell.budget.caps")
    R.fields(record["counts"],tuple(caps),"cell.budget.counts")
    for key,cap in caps.items():
        v=record["counts"][key]
        R.need(type(v) is int and 0<=v<=cap,"BUDGET_INTEGER",key)
    for key in ("cases_started","cases_completed","root_constructions"):
        R.equal(record["counts"][key],416,"cell.budget."+key)
    R.equal(record["counter_scope"],"Explicit inherited arithmetic calls only; not Python internals","cell.budget.scope")
    R.equal(record["fraction_bits"],8192,"cell.budget.fraction_bits")
    R.equal(record["root_intermediate_bits"],32768,"cell.budget.root_bits")
    R.equal(record["new_parent_actual_inherited"],False,"cell.budget.inherited")
    R.fields(record["high_water"],("numerator_bits","denominator_bits","root_integer_bits"),"cell.budget.high_water")
    for key in record["high_water"]:
        cap=32768 if key=="root_integer_bits" else 8192
        v=record["high_water"][key]
        R.need(type(v) is int and 0<=v<=cap,"BUDGET_REPORTED_HIGH_WATER",key)


def cell_geometry(number,parent,bounds,depth):
    R.need(type(bounds) in (list,tuple) and len(bounds)==3,"CELL_BOX","geometry")
    middle=[];half=[]
    for pair in bounds:
        a,b=R.box(pair)
        R.need(-1<=a<b<=1,"CELL_SUBSET_THETA","geometry")
        middle.append((b+a)/F(2));half.append((b-a)/F(2))
    return {"id":"C%03d"%number,"index":number,"parent":parent,
            "box":tuple(tuple(x) for x in bounds),"center":tuple(middle),
            "radius":tuple(half),"depth":depth}


def verify(input_raw,fetch,guard):
    K.input_original(input_raw)
    R.equal(K.L,LIPSCHITZ,"registered.uniform_theorem_constants")
    read_pins={};order=[]
    def load(name):
        guard();raw=fetch(name);p=K.pin(raw)
        if name in read_pins:R.equal(read_pins[name],p,"stable.original."+name)
        else:read_pins[name]=p;order.append(name)
        return R.unpack(K.strict_json(raw))
    load("INPUT.original.json")
    R.equal(read_pins["INPUT.original.json"],K.pin(input_raw),"input.same_original")
    points={};expected_events=[];event_files=[]
    stats={"rows":0,"prefixes":0,"coordinate_relations":0,"root_pairs":0}
    original_domain=tuple((F(-1),F(1)) for _ in range(3))
    root=cell_geometry(0,None,original_domain,0)
    cover={"C000":{"geometry":root,"upper":ZERO}}
    incumbent={"kind":"ANALYTIC_ALL_STOP","theta":(ZERO,ZERO,ZERO),
        "value":(F(-86,125),F(-86,125)),"cell_id":None,"policy_file":None,
        "policy_pin":None,"all_history_rule":"stop"}
    pending=None;number_splits=0;baseline={}

    def snapshot():
        leaves=tuple({"id":name,"box":cover[name]["geometry"]["box"],
                      "upper":cover[name]["upper"]} for name in sorted(cover))
        high=max(row["upper"] for row in leaves);low=incumbent["value"][0]
        R.need(low<=high,"COVER_UPPER_OVER_FEASIBLE_LOWER","journal")
        return {"coverage":leaves,"incumbent":incumbent,"global_upper":high,
            "feasible_lower":low,"remaining_gap":high-low,"pending":pending,
            "completed_splits":number_splits,"completed_centers":len(points)}

    def event(kind,details):
        index=len(expected_events);name="events/E%03d.json"%index
        expected={"sequence":index,"type":kind,"details":details,
            "previous":None if not event_files else event_files[-1]["pin"],"snapshot":snapshot()}
        R.equal(load(name),expected,"event."+name)
        expected_events.append(expected);event_files.append({"file":name,"pin":read_pins[name]})

    event("INIT",{"theta_domain":original_domain,"analytic_upper":ZERO,
        "all_stop_request_values":(F(-3,4)-F(1,2000),F(-5,8)-F(1,2000)),
        "fixed_mu":(F(1,2),F(1,2)),"analytic_lower":F(-86,125)})

    def point(geo,parent_upper):
        i=geo["index"];tag=geo["id"]
        g=load(K.point_file(i,"GRAPH"));Graph.verify(g,geo["center"])
        charges=load(K.point_file(i,"CHARGES"));Values.ledger(g,charges)
        op=load(K.point_file(i,"OPTIMAL"));oc=Values.table(g,op,F(1,2),tag+"_opt")
        ow=load(K.point_file(i,"SELECTED_OWN"));wc=Values.table(g,ow,F(1,2),tag+"_own",oc["choices"])
        dc=load(K.point_file(i,"DECOMPOSITION"));Values.decomposition(g,ow,dc)
        for row in (oc,wc):
            for key in stats:stats[key]+=row["kernel_checks"][key]
        kept=load("cells/"+tag+".json")
        saved_budget(kept["kernel_budget"])
        width=sum((LIPSCHITZ[j]*(geo["box"][j][1]-geo["box"][j][0])/2 for j in range(3)),ZERO)
        center_cap=oc["root"][1]+width
        upper=center_cap if center_cap<ZERO else ZERO
        if parent_upper<upper:upper=parent_upper
        point_gap=oc["root"][1]-wc["root"][0]
        R.need(point_gap>=0 and wc["root"][0]<=upper,"CENTER_OWN_AND_CELL_UPPER",tag)
        expected={"schema":"ndu.q4.cell-bound.v1","operator_id":K.OPERATOR,
            "geometry":geo,"global_L":LIPSCHITZ,"global_L_theorem_sha256":K.THEOREM,
            "center_optimal":oc["root"],"own_value":wc["root"],"center_gap":point_gap,
            "lip_radius":width,"center_upper_plus_radius":center_cap,
            "analytic_upper":ZERO,"parent_upper":parent_upper,"upper":upper,
            "value_lower_is_executable_own":True,"policy_file":K.point_file(i,"SELECTED_OWN"),
            "point_files":{kind:read_pins[K.point_file(i,kind)] for kind in K.KINDS},
            "kernel_budget":kept["kernel_budget"],"net_child_width_cap":F(803,800),
            "risk_density_lower":F(797,1600),"local_q_box_LP_used":False,
            "fixed_policy_gradient_used":False,"complete_graph_nodes":564,"complete_action_slots":814}
        R.equal(kept,expected,"cell."+tag+".complete_bound")
        points[tag]=expected
        if i==0:baseline.update(graph=g,optimal=op,own=ow,ledger=charges,bound=expected,choices=oc["choices"])
        return expected

    def improve(record):
        if record["own_value"][0]<=incumbent["value"][0]:return incumbent
        return {"kind":"VERIFIED_CANDIDATE_OWN_PENDING_READER","theta":record["geometry"]["center"],
            "value":record["own_value"],"cell_id":record["geometry"]["id"],
            "policy_file":record["policy_file"],"policy_pin":record["point_files"]["SELECTED_OWN"],
            "all_history_rule":None}

    cover["C000"]=point(root,ZERO);incumbent=improve(cover["C000"])
    event("ROOT_COMPLETE",{"cell_id":"C000","bound_pin":read_pins["cells/C000.json"]})
    while number_splits<4 and snapshot()["remaining_gap"]>F(1,1000):
        guard()
        largest=max(v["upper"] for v in cover.values())
        parent_id=sorted(k for k in cover if cover[k]["upper"]==largest)[0]
        parent=cover[parent_id];box=parent["geometry"]["box"]
        weighted=tuple((b-a)*LIPSCHITZ[j]/2 for j,(a,b) in enumerate(box))
        axis=next(j for j in range(3) if weighted[j]==max(weighted))
        cut=(box[axis][0]+box[axis][1])/2
        next_id=len(points);children=[]
        for side in range(2):
            child_box=tuple(((a,cut) if side==0 else (cut,b)) if j==axis else (a,b)
                            for j,(a,b) in enumerate(box))
            children.append(cell_geometry(next_id+side,parent_id,child_box,parent["geometry"]["depth"]+1))
        # Exact geometric union; no sample-based coverage argument.
        R.equal(children[0]["box"][axis][1],children[1]["box"][axis][0],"split.common_face")
        pending={"parent":parent_id,"axis":axis,"cut":cut,
                 "children":tuple(c["id"] for c in children),"completed":()}
        event("PENDING_SPLIT",dict(pending))
        completed=[]
        for geo in children:
            record=point(geo,parent["upper"]);incumbent=improve(record)
            completed.append(geo["id"]);pending={**pending,"completed":tuple(completed)}
            R.need(parent_id in cover,"PARENT_RETAINED_UNTIL_BOTH_CHILDREN","cover")
            event("CHILD_COMPLETE",{"cell_id":geo["id"],"bound_pin":read_pins["cells/"+geo["id"]+".json"]})
        cover={k:v for k,v in cover.items() if k!=parent_id}
        for geo in children:cover[geo["id"]]=points[geo["id"]]
        number_splits+=1;pending=None
        event("COMMIT_SPLIT",{"parent":parent_id,"children":tuple(c["id"] for c in children)})
    state=snapshot()
    R.need(pending is None and (number_splits==4 or state["remaining_gap"]<=F(1,1000)),
           "REGISTERED_STOP","final")
    event("FINAL",{"reason":"GLOBAL_GAP" if state["remaining_gap"]<=F(1,1000) else "FOUR_SPLIT_CAP"})
    journal={"schema":"ndu.q4.cell-journal.v1","events":tuple(expected_events),"event_files":tuple(event_files)}
    R.equal(load("JOURNAL.json"),journal,"journal.full")
    yes=state["remaining_gap"]<=F(1,1000)
    expected_summary={"schema":"ndu.q4.cell-summary.v1","operator_id":K.OPERATOR,
        "theta_domain":original_domain,"epsilon":F(1,1000),"global_L":LIPSCHITZ,
        "global_L_theorem_sha256":K.THEOREM,"status":"CERTIFIED_EPS_REFERENCE" if yes else "BUDGET_HOLD",
        "continuous_epsilon_certified":yes,"stop_reason":"GLOBAL_GAP" if yes else "FOUR_SPLIT_CAP",
        "remaining_gap":state["remaining_gap"],"global_upper":state["global_upper"],
        "feasible_lower":state["feasible_lower"],"state":state,
        "completed_points":len(points),"value_tables":2*len(points),"value_root_pairs":416*len(points),
        "point_ids":tuple(points),"events":len(expected_events),"full_history_feedback_only":True,
        "shared_neural_actor_realizability_claimed":False,"local_q_box_LP_implemented":False,
        "fixed_policy_gradient_used_as_bound":False,"no_new_project_weights":True,"actual":None}
    R.equal(load("SUMMARY.json"),expected_summary,"summary.full")
    R.equal(stats["rows"],416*len(points),"complete.value_endpoint_rows")
    R.equal(stats["root_pairs"],416*len(points),"complete.saved_root_pairs")
    index=R.unpack(K.strict_json(fetch("MATH_INDEX.json")))
    R.equal(index,{"schema":"ndu.q4.cell-math-index.v1",
        "files":tuple({"file":n,"pin":read_pins[n]} for n in order),
        "points":len(points),"tables":2*len(points),"events":len(expected_events),
        "full_domain":original_domain,"actual":None},"complete.math_index")
    baseline.update(journal=journal,summary=expected_summary)
    result={"schema":"ndu.q4.cell-independent-review.v1","operator_id":K.OPERATOR,
        "points":len(points),"value_tables":2*len(points),"cover_leaves":len(cover),
        "complete_splits":number_splits,"kernel_checks":stats,
        "global_upper":state["global_upper"],"feasible_lower":state["feasible_lower"],
        "remaining_gap":state["remaining_gap"],"continuous_epsilon_certified":yes,
        "status":expected_summary["status"],"new_root_calls":0,"producer_or_builder_imports":0,
        "all_actions_and_own_children_checked":True,"whole_theta_cover_checked":True,
        "proof_scope":"uniform parent L; local q-LP and cell derivative bounds not implemented",
        "actual":None}
    return result,baseline,tuple(order)
