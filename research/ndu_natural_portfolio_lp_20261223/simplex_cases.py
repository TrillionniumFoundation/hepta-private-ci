"""Prospective hand cases. Synthetic LPs, never admitted neural models."""
from fractions import Fraction as F
from exact_simplex import Limits, Problem, solve
from floor_elimination import ACTIONS, reduce_floor_problem
from verify_standard import need, verify

CASES = (
 "bounded_unique_optimum","negative_rhs","negative_rhs_inconsistent","basis_index_ratio_tie",
 "redundant_equality","inconsistent_equalities",
 "negative_zero_artificial_pivot","zero_equalities","unbounded_ray","degenerate_Bland_case",
 "rational_optimum","alternate_optima","pivot_limit_is_not_proof","fraction_limit_is_not_proof",
 "fraction_limit_after_pivot","bool_input_rejected","changed_primal_rejected","changed_dual_rejected","changed_farkas_rejected",
 "changed_ray_rejected","floor_only_STOP","continuous_count16_gap","hard_failure_infeasible",
 "reversed_public_state_order","changed_floor_equation_rejected","cyclic_flow_rejected",
 "changed_global_slack_rejected",
)

def problem(matrix,rhs,objective):
    return Problem(tuple(tuple(F(v) for v in row) for row in matrix),
                   tuple(F(v) for v in rhs),tuple(F(v) for v in objective))

GENERIC = {
 "bounded_unique_optimum":(problem(((1,1,1,0),(2,1,0,1)),(4,5),(-3,-2,0,0)),"optimal",F(-9)),
 "negative_rhs":(problem(((-1,),),(-2,),(1,)),"optimal",F(2)),
 "negative_rhs_inconsistent":(problem(((-1,),(-1,)),(-1,-2),(1,)),"infeasible",None),
 "basis_index_ratio_tie":(problem(((0,1),(1,1)),(1,1),(1,0)),"optimal",F(0)),
 "redundant_equality":(problem(((1,1),(2,2)),(1,2),(1,1)),"optimal",F(1)),
 "inconsistent_equalities":(problem(((1,),(1,)),(1,2),(1,)),"infeasible",None),
 "negative_zero_artificial_pivot":(problem(((-1,),),(0,),(1,)),"optimal",F(0)),
 "zero_equalities":(problem(((0,0),),(0,),(1,2)),"optimal",F(0)),
 "unbounded_ray":(problem(((1,-1),),(0,),(-1,0)),"unbounded",None),
 "degenerate_Bland_case":(problem(((F(1,2),F(-11,2),F(-5,2),9,1,0,0),
     (F(1,2),F(-3,2),F(-1,2),1,0,1,0),(1,0,0,0,0,0,1)),
     (0,0,1),(-10,57,9,24,0,0,0)),"optimal",F(-1)),
 "rational_optimum":(problem(((1,3),),(F(1,7),),(2,1)),"optimal",F(1,21)),
 "alternate_optima":(problem(((1,1),),(1,),(1,1)),"optimal",F(1)),
}

def rejection(action):
    try:
        action()
    except ValueError as error:
        return {"rejected":True,"exception_type":type(error).__name__,"message":str(error)}
    raise AssertionError("Invalid mathematical record was accepted")

def occupation(states,transitions,roots,objective,global_row=None):
    """Literal original exporter equations, independent of the reduction."""
    n=len(states)
    globals_=() if global_row is None else (global_row[0],)
    action_names=tuple(s+":"+a for s in states for a in ACTIONS)
    floor_names=tuple("floor:"+name for name in action_names)
    variables=tuple("x:"+name for name in action_names)+tuple(
        "slack:"+name for name in floor_names+globals_)
    names=tuple("flow:"+s for s in states)+floor_names+globals_
    width=len(variables); matrix=[]; rhs=[]
    for target in range(n):
        row=[F(0)]*width
        for source in range(n):
            for action in range(5):
                row[5*source+action]=F(int(target==source))-transitions.get((source,action,target),F(0))
        matrix.append(tuple(row));rhs.append(F(roots[target]))
    for i in range(5*n):
        row=[F(0)]*width
        for j in range(5*(i//5),5*(i//5)+5):
            row[j]=F(int(i==j))-F(1,16)
        row[5*n+i]=F(-1)
        matrix.append(tuple(row));rhs.append(F(0))
    if global_row is not None:
        name,coeff,bound=global_row
        row=list(map(F,coeff))+[F(0)]*(5*n)+[F(1) if name=="failure_upper" else F(-1)]
        matrix.append(tuple(row));rhs.append(F(bound))
    cost=tuple(map(F,objective))+(F(0),)*(width-5*n)
    return Problem(tuple(matrix),tuple(rhs),cost),variables,names

def fixture(name):
    if name=="floor_only_STOP":
        return occupation(("s",),{},(1,),(F(3,4),F(1,4),F(1,4),F(1,4),F(1,8)))
    if name in ("continuous_count16_gap","changed_global_slack_rejected"):
        return occupation(("s",),{},(1,),(F(3,4),F(1,4),F(1,4),F(1,4),F(1,4)),
                          ("modal_lower:text",(1,0,0,0,0),F(2,5)))
    if name=="hard_failure_infeasible":
        return occupation(("s",),{},(1,),(F(1,4),)*5,("failure_upper",(1,)*5,F(0)))
    if name in ("reversed_public_state_order","cyclic_flow_rejected"):
        edges={(1,a,0):F(1) for a in range(4)}
        if name=="cyclic_flow_rejected":
            edges.update({(0,a,1):F(1) for a in range(4)})
        return occupation(("a_child","z_root"),edges,(0,1),
                          (F(1,4),)*5+(F(0),)*4+(F(1,4),))
    return fixture("floor_only_STOP")

def legacy_check(original,variables,names,result,legacy,types):
    failure=F(0) if "failure_upper" in names else None
    modal=(F(2,5),None,None,None) if "modal_lower:text" in names else (None,)*4
    sparse=tuple(tuple((j,v) for j,v in enumerate(row) if v!=0) for row in original.matrix)
    lp=legacy.OccupationLP("0"*64,types.Constraints(failure,modal),variables,names,sparse,
                          original.rhs,original.objective,original.objective,())
    if result["status"]=="infeasible":
        return legacy.verify_farkas(lp,result["farkas"])
    p=legacy.verify_primal(lp,result["primal"])
    d=legacy.verify_dual_lower(lp,result["dual"])
    need(p["objective_lower"]==d["shifted_moment_lower"]==result["objective"],
         "Unchanged frozen verifier gives the same exact primal-dual value")
    return {"primal":p,"dual":d,"exact_gap":F(0),"original_frozen_verifier_used":True,
            "synthetic_LP_only_no_model_or_exponential_enclosure_admitted":True}

def run_case(name,legacy,types,capture):
    need(name in CASES,"Prospectively listed qualification case")
    if name in GENERIC:
        lp,status,value=GENERIC[name]
        capture("input",{"problem":lp})
        result=solve(lp);capture("solver",result);checked=verify(lp,result)
        need(result["status"]==status,"Hand-derived mathematical status")
        if value is not None:
            need(result["objective"]==value,"Hand-derived exact optimum")
        if name=="basis_index_ratio_tie":
            pivot=result["execution"]["pivot_trace"][1]
            need(pivot["entering"]==1 and pivot["leaving"]==0 and pivot["basis_after"]==(2,1),
                 "Minimum basic-variable index wins the exact ratio tie, not the row index")
        if name=="negative_zero_artificial_pivot":
            need(any(p["reason"]=="zero_artificial_removed" and p["pivot"]<0
                     for p in result["execution"]["pivot_trace"]),"Negative zero-RHS cleanup pivot")
        if name in ("redundant_equality","zero_equalities"):
            need(result["execution"]["removed_row_dependencies"],"Exact redundant-row dependence")
        return {"original_problem":lp,"result":result,"independent_check":checked,
                "expected_status":status,"expected_objective":value}
    if name in ("pivot_limit_is_not_proof","fraction_limit_is_not_proof","fraction_limit_after_pivot"):
        if name.startswith("pivot"):
            lp=GENERIC["bounded_unique_optimum"][0];limits=Limits(max_pivots=0)
        elif name=="fraction_limit_after_pivot":
            lp=problem(((1,0,0),(0,32767,1),(0,1,32767)),(1,1,1),(0,0,0))
            limits=Limits(fraction_bits=16)
        else:
            lp=problem(((1,),),(2**40,),(1,));limits=Limits(fraction_bits=16)
        capture("input",{"problem":lp,"limits":limits})
        result=solve(lp,limits);capture("solver",result);checked=verify(lp,result)
        need(result["status"]=="resource_limit" and checked["proof_available"] is False,
             "Resource stop has no optimality claim")
        if name=="fraction_limit_after_pivot":
            need(result["execution"]["completed_pivots"]==1
                 and result["execution"]["basis"]==(0,4,5)
                 and len(result["execution"]["pivot_trace"])==1,
                 "Failed second pivot preserves the complete first-pivot tableau and trace")
        return {"original_problem":lp,"limits":limits,"result":result,"independent_check":checked}
    if name=="bool_input_rejected":
        return rejection(lambda:Problem(((F(1),),),(F(1),),(True,)))
    mutations={"changed_primal_rejected":("bounded_unique_optimum","primal"),
               "changed_dual_rejected":("bounded_unique_optimum","dual"),
               "changed_farkas_rejected":("inconsistent_equalities","farkas"),
               "changed_ray_rejected":("unbounded_ray","ray")}
    if name in mutations:
        base,field=mutations[name]
        lp=GENERIC[base][0];capture("input",{"problem":lp})
        good=solve(lp);capture("solver",good);verify(lp,good);bad=dict(good)
        bad[field]=(tuple(F(0) for _ in bad[field]) if field in ("farkas","ray")
                    else (bad[field][0]+F(1),)+bad[field][1:])
        capture("changed_witness",bad)
        return {"original_problem":lp,"unaltered_result":good,"changed_result":bad,
                "guard":rejection(lambda:verify(lp,bad))}
    original,variables,names=fixture(name)
    capture("input",{"problem":original,"variables":variables,"rows":names})
    if name in ("changed_floor_equation_rejected","changed_global_slack_rejected"):
        rows=[list(row) for row in original.matrix]
        if name=="changed_floor_equation_rejected":rows[1][0]+=F(1,32)
        else:rows[-1][-1]=F(1)
        changed=Problem(tuple(tuple(r) for r in rows),original.rhs,original.objective)
        return {"original_problem":original,"changed_problem":changed,
                "guard":rejection(lambda:reduce_floor_problem(changed,variables,names))}
    if name=="cyclic_flow_rejected":
        return {"original_problem":original,
                "guard":rejection(lambda:reduce_floor_problem(original,variables,names))}
    reduced=reduce_floor_problem(original,variables,names)
    capture("reduced_input",{"problem":reduced.reduced})
    result=solve(reduced.reduced);capture("solver",result)
    lifted=reduced.lift_result(result);capture("lifted_witness",lifted)
    old=lifted["original_result"];frozen=legacy_check(original,variables,names,old,legacy,types)
    expected={"floor_only_STOP":F(3,16),"continuous_count16_gap":F(9,20),
              "reversed_public_state_order":F(1,4)}
    if name in expected:
        need(old["status"]=="optimal" and old["objective"]==expected[name],"Exact occupation hand optimum")
    else:
        need(name=="hard_failure_infeasible" and old["status"]=="infeasible","Hard zero failure impossible")
    extra={}
    if name=="floor_only_STOP":
        need(lifted["policy"]["rows"][0]["count16"]==(1,1,1,1,12),"Exact STOP floor vertex")
    if name=="continuous_count16_gap":
        need(lifted["policy"]["rows"][0]["probabilities"][0]==F(2,5)
             and lifted["policy"]["all_rows_on_count16_grid"] is False,"No silent count rounding")
        candidates=[]
        for a in range(1,13):
            for b in range(1,13):
                for c in range(1,13):
                    for d in range(1,13):
                        e=16-a-b-c-d
                        if 1<=e<=12 and F(a,16)>=F(2,5):
                            candidates.append((F(1,4)+F(a,32),(a,b,c,d,e)))
        integer_value=min(v for v,_ in candidates)
        need(integer_value==F(15,32) and integer_value-old["objective"]==F(3,160),
             "Complete synthetic count16 comparison has the hand-derived positive gap")
        extra={"continuous_value":F(9,20),"count16_value":integer_value,"positive_gap":F(3,160),
               "complete_feasible_count_vectors":tuple(candidates),
               "no_actual_neural_policy_or_exponential_objective_claim":True}
    if name=="reversed_public_state_order":
        need(reduced.states==("a_child","z_root") and reduced.horizon_bound==2,
             "Preserve key order while independently checking topology")
    return {"original_problem":original,"variables":variables,"rows":names,
            "reduced_problem":reduced.reduced,"result":result,"lifted":lifted,
            "unchanged_legacy_check":frozen,"extra":extra}
