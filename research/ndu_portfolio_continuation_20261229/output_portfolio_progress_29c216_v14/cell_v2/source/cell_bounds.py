"""Producer geometry and theorem-based bounds, not fixed-policy gradients."""
from fractions import Fraction as F
import cell_contract as K

Z=F(0)


def geometry(index, parent, bounds, depth):
    if type(index) is not int or not 0<=index<9: raise ValueError("Cell ordinal")
    if type(bounds) is not tuple or len(bounds)!=3: raise ValueError("Three box axes")
    for a,b in bounds:
        if type(a) is not F or type(b) is not F or not -1<=a<b<=1:
            raise ValueError("Nonempty full-domain subcell")
    return {"id":"C%03d"%index,"index":index,"parent":parent,"box":bounds,
            "center":tuple((a+b)/2 for a,b in bounds),
            "radius":tuple((b-a)/2 for a,b in bounds),"depth":depth}


def split(parent, next_index):
    terms=tuple(r*l for r,l in zip(parent["geometry"]["radius"],K.L))
    axis=max(range(3),key=lambda j:(terms[j],-j))
    box=parent["geometry"]["box"];cut=parent["geometry"]["center"][axis]
    left=list(box);right=list(box)
    left[axis]=(box[axis][0],cut);right[axis]=(cut,box[axis][1])
    depth=parent["geometry"]["depth"]+1
    return axis,cut,(geometry(next_index,parent["geometry"]["id"],tuple(left),depth),
                    geometry(next_index+1,parent["geometry"]["id"],tuple(right),depth))


def bound(cell,parent_upper,optimal,own,files,budget):
    radius=sum((r*l for r,l in zip(cell["radius"],K.L)),Z)
    up=optimal["root"][1]+radius
    upper=min(Z,parent_upper,up)
    gap=optimal["root"][1]-own["root"][0]
    if own["root"][0]>upper or gap<0: raise ValueError("Feasible lower exceeds upper")
    return {"schema":"ndu.q4.cell-bound.v1","operator_id":K.OPERATOR,
        "geometry":cell,"global_L":K.L,"global_L_theorem_sha256":K.THEOREM,
        "center_optimal":optimal["root"],"own_value":own["root"],"center_gap":gap,
        "lip_radius":radius,"center_upper_plus_radius":up,
        "analytic_upper":Z,"parent_upper":parent_upper,"upper":upper,
        "value_lower_is_executable_own":True,"policy_file":K.point_file(cell["index"],"SELECTED_OWN"),
        "point_files":files,"kernel_budget":budget,
        "net_child_width_cap":F(803,800),"risk_density_lower":F(797,1600),
        "local_q_box_LP_used":False,"fixed_policy_gradient_used":False,
        "complete_graph_nodes":564,"complete_action_slots":814}


def initial_incumbent():
    return {"kind":"ANALYTIC_ALL_STOP","theta":(Z,Z,Z),
            "value":(K.INITIAL_LOWER,K.INITIAL_LOWER),"cell_id":None,
            "policy_file":None,"policy_pin":None,"all_history_rule":"stop"}


def update_incumbent(current,record):
    if record["own_value"][0]<=current["value"][0]:return current
    return {"kind":"VERIFIED_CANDIDATE_OWN_PENDING_READER",
            "theta":record["geometry"]["center"],"value":record["own_value"],
            "cell_id":record["geometry"]["id"],"policy_file":record["policy_file"],
            "policy_pin":record["point_files"]["SELECTED_OWN"],"all_history_rule":None}


def snapshot(cover,incumbent,pending,completed_splits,centers):
    upper=max(item["upper"] for item in cover.values())
    lower=incumbent["value"][0]
    if upper<lower:raise ValueError("Coverage contradiction; never clamp gap")
    return {"coverage":tuple({"id":k,"box":cover[k]["geometry"]["box"],
                              "upper":cover[k]["upper"]} for k in sorted(cover)),
            "incumbent":incumbent,"global_upper":upper,"feasible_lower":lower,
            "remaining_gap":upper-lower,"pending":pending,
            "completed_splits":completed_splits,"completed_centers":centers}


def summary(state,points,events):
    certified=state["remaining_gap"]<=K.EPS
    return {"schema":"ndu.q4.cell-summary.v1","operator_id":K.OPERATOR,
        "theta_domain":K.THETA,"epsilon":K.EPS,"global_L":K.L,
        "global_L_theorem_sha256":K.THEOREM,
        "status":"CERTIFIED_EPS_REFERENCE" if certified else "BUDGET_HOLD",
        "continuous_epsilon_certified":certified,
        "stop_reason":"GLOBAL_GAP" if certified else "FOUR_SPLIT_CAP",
        "remaining_gap":state["remaining_gap"],"global_upper":state["global_upper"],
        "feasible_lower":state["feasible_lower"],"state":state,
        "completed_points":len(points),"value_tables":2*len(points),
        "value_root_pairs":416*len(points),"point_ids":tuple(points),"events":events,
        "full_history_feedback_only":True,"shared_neural_actor_realizability_claimed":False,
        "local_q_box_LP_implemented":False,"fixed_policy_gradient_used_as_bound":False,
        "no_new_project_weights":True,"actual":None}
