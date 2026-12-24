"""Fixed synthetic regressions for the new API; not the old 11-case or Native test runner."""
import copy
import interval_math as im
from entropic_solver import backup, evaluate
from finite_fixtures import build_fixture
from mp1_graph import ACTIONS, Q32, TERMINAL, canonical, digest_bytes, require, state_id, to_word, validate_graph
from fixed_policy import admit_fixed_policy, evaluate_fixed_policy
from policy_bounds import check_policy_improvement, old_policy_critic_bound

CASE_NAMES = (
    "fixed_policy_vs_optimal_API", "optimal_residual_is_not_old_policy_residual",
    "bad_successor_defeats_root_advantage", "unvisited_critic_error",
    "terminal_critic_error", "statewise_positive_reference_improvement",
    "different_policy_native_IDs", "node_order_root_decrease",
    "integer_joint_mixture_not_average_CE", "explicit_external_operator_errors",
    "terminal_model_error_propagation", "incomplete_or_invalid_inputs",
    "different_eta_rejected", "incomplete_semantic_domain_rejected",
    "general_driver_rejected", "different_input_contract_rejected",
)
NEGATIVE_CONTROLS = (
    "missing_operator_bounds", "missing_critic_state", "missing_action_weight",
    "zero_policy_mass", "boolean_policy_weight", "oversized_bound", "unknown_bound_scope",
)


CURRENT = {}

def start_case(name):
    CURRENT.clear()
    CURRENT.update(name=name,graphs=[],policies=[],operations=[])

def observe(kind,value):
    CURRENT[kind].append(value)
    require(len(CURRENT[kind])<=64,"FINITE_CASE_OBSERVATION_CAP")
    return value

def node(graph, sid):
    return next(n for n in graph["nodes"] if n["state_id"] == sid)

def action(graph, sid, aid):
    return next(a for a in node(graph,sid)["actions"] if a["action_id"] == aid)

def child(graph, sid, aid=ACTIONS[1]):
    atoms=action(graph,sid,aid)["atoms"]
    require(len(atoms)==1 and atoms[0]["next_state_id"] != TERMINAL,"FIXED_SINGLE_CHILD")
    return atoms[0]["next_state_id"]

def reward(graph, sid, aid, raw):
    atoms=action(graph,sid,aid)["atoms"]
    require(len(atoms)==1 and type(raw) is int,"FIXED_SINGLE_REWARD")
    atoms[0]["reward_raw"]=raw

def fresh(policy="Adaptive"):
    graph,_=build_fixture(kind="gain",policy=policy,plan=[])
    return observe("graphs",graph)

def flat():
    graph=fresh()
    for n in graph["nodes"]:
        for a in n["actions"]:
            require(len(a["atoms"])==1,"DETERMINISTIC_NEW_SYNTHETIC_FIXTURE")
            a["atoms"][0]["reward_raw"]=0
    return graph

def policy(graph, name, selections=None, mixtures=None):
    selections,mixtures=selections or {},mixtures or {}
    weights={}
    for n in graph["nodes"]:
        sid=n["state_id"];ids=[a["action_id"] for a in n["actions"]]
        selected=selections.get(sid,ids[0])
        weights[sid]={aid:int(aid==selected) for aid in ids}
        if sid in mixtures:
            weights[sid]={aid:mixtures[sid].get(aid,0) for aid in ids}
    return observe("policies",dict(schema="hepta.fixed-policy.v1",policy_id=name,
                graph_sha256=digest_bytes(canonical(graph)),weights=weights))

def zeros(graph):
    return {sid:0 for sid in [TERMINAL]+[n["state_id"] for n in graph["nodes"]]}

def emit_critic(graph):
    result={TERMINAL:im.ZERO}
    for n in graph["nodes"]:
        a=action(graph,n["state_id"],ACTIONS[0])
        require(len(a["atoms"])==1,"ONE_EMIT_REWARD")
        result[n["state_id"]]=im.Interval.ratio(a["atoms"][0]["reward_raw"],Q32)
    return result

def run_value(graph,pi,budget,critic=None):
    trace=[];event=observe("operations",dict(function="evaluate_fixed_policy",policy_id=pi["policy_id"],
        critic=critic,trace=trace))
    result=evaluate_fixed_policy(graph,pi,budget,trace,critic)
    event["result"]=result
    return dict(result=result,trace=trace)

def compare(g0,p0,g1,p1,critic,budget,e0=None,e1=None,scope="reference_graph"):
    for graph in (g0,g1):
        if not any(graph is old for old in CURRENT["graphs"]):observe("graphs",graph)
    require(scope=="reference_graph" or (e0 is not None and e1 is not None),"EXPLICIT_EXTERNAL_TEST_BOUNDS")
    trace={};event=observe("operations",dict(function="check_policy_improvement",old_policy_id=p0["policy_id"],
        new_policy_id=p1["policy_id"],critic=critic,errors0=e0,errors1=e1,scope=scope,trace=trace))
    result=check_policy_improvement(g0,p0,g1,p1,critic,zeros(g0) if e0 is None else e0,
        zeros(g1) if e1 is None else e1,scope,budget,trace)
    event["result"]=result
    return dict(result=result,trace=trace)

def trap():
    graph=flat();root=graph["root_state_id"]
    reward(graph,root,ACTIONS[0],Q32//16)
    for n in graph["nodes"]:
        if n["rank"]==2:
            for a in n["actions"]:
                if a["action_id"]!=ACTIONS[0]:
                    a["atoms"][0]["reward_raw"]=10*Q32//16
    critic={TERMINAL:im.ZERO}
    critic.update({n["state_id"]:im.Interval.ratio(0 if n["rank"]==1 else 10,16)
                   for n in graph["nodes"]})
    return graph,critic

def fixed_vs_optimal(budget):
    graph,critic=trap();root=graph["root_state_id"];pi=policy(graph,"old.emit")
    fixed=run_value(graph,pi,budget);frozen=run_value(graph,pi,budget,critic)
    index=validate_graph(graph,budget.limits);optimal_trace=[];frozen_optimal_trace=[]
    observe("operations",dict(function="original_evaluate_optimal",trace=optimal_trace))
    observe("operations",dict(function="original_evaluate_frozen",trace=frozen_optimal_trace))
    optimal=evaluate(graph,index,budget,optimal_trace)
    old_api=evaluate(graph,index,budget,frozen_optimal_trace,fixed_values=critic)
    require(fixed["result"]["values"][root]==frozen["result"]["values"][root]==im.Interval.ratio(1,16)
            and optimal["values"][root]==old_api["values"][root]==im.Interval.ratio(10,16),
            "DISTINCT_CORRECT_FIXED_AND_OPTIMAL_VALUES")
    require((fixed["result"]["quantity"],frozen["result"]["quantity"],optimal["quantity"],old_api["quantity"])
            ==("fixed_policy_value","fixed_policy_backup","optimal_value","frozen_target_math_backup"),
            "DISTINCT_API_QUANTITIES")
    return dict(graph=graph,policy=pi,critic=critic,fixed=fixed,fixed_backup=frozen,
                original_optimal=optimal,original_frozen=old_api,
                original_optimal_trace=optimal_trace,original_frozen_trace=frozen_optimal_trace)

def optimal_trap(budget):
    graph,critic=trap();root=graph["root_state_id"]
    old,new=policy(graph,"old.emit"),policy(graph,"new.root-text",{root:ACTIONS[1]})
    checked=compare(graph,old,graph,new,critic,budget);r=checked["result"]
    actual=run_value(graph,new,budget)
    require(r["old_critic_bound"]["D_units"][root]==9*im.SCALE//16
            and r["root_gain_lower_units"]==-im.SCALE//16
            and not r["statewise_sufficient_gate"] and not r["root_strict_sufficient_gate"]
            and actual["result"]["values"][root]==im.ZERO,"CORRECT_OLD_POLICY_RESIDUAL_TRAP")
    return dict(graph=graph,old_policy=old,new_policy=new,critic=critic,comparison=checked,new_value=actual)

def bad_successor(budget):
    graph=flat();root=graph["root_state_id"];c=child(graph,root)
    reward(graph,root,ACTIONS[1],Q32//16);reward(graph,c,ACTIONS[0],2*Q32//16)
    reward(graph,c,ACTIONS[1],-4*Q32//16)
    old,new=policy(graph,"old.emit"),policy(graph,"new.bad-successor",{root:ACTIONS[1],c:ACTIONS[1]})
    critic=emit_critic(graph);checked=compare(graph,old,graph,new,critic,budget);r=checked["result"]
    actual=run_value(graph,new,budget)
    require(r["states"][root]["advantage_lower_units"]==3*im.SCALE//16
            and r["states"][c]["advantage_lower_units"]==-6*im.SCALE//16
            and r["root_gain_lower_units"]==-3*im.SCALE//16
            and actual["result"]["values"][root]==im.Interval.ratio(-3,16),
            "ROOT_ONLY_ADVANTAGE_REJECTED")
    return dict(graph=graph,old_policy=old,new_policy=new,critic=critic,comparison=checked,new_value=actual)

def unvisited(budget):
    graph=flat();root=graph["root_state_id"];c=child(graph,root)
    reward(graph,root,ACTIONS[1],Q32//16);reward(graph,c,ACTIONS[0],-4*Q32//16)
    old,new=policy(graph,"old.emit"),policy(graph,"new.root-text",{root:ACTIONS[1]})
    critic=emit_critic(graph);critic[c]=im.Interval.ratio(2,16)
    checked=compare(graph,old,graph,new,critic,budget);r=checked["result"]
    require(r["old_critic_bound"]["D_units"][root]==0
            and r["old_critic_bound"]["D_units"][c]==6*im.SCALE//16
            and r["root_gain_lower_units"]==-3*im.SCALE//16,
            "UNVISITED_OLD_POLICY_CRITIC_ERROR_INCLUDED")
    return dict(graph=graph,old_policy=old,new_policy=new,critic=critic,comparison=checked)

def terminal_critic(budget):
    graph=fresh("Clean");root=graph["root_state_id"];pi=policy(graph,"old.clean")
    critic={TERMINAL:im.Interval.ratio(1,16),root:im.Interval.ratio(5,16)};trace=[]
    observe("operations",dict(function="old_policy_critic_bound",critic=critic,trace=trace))
    result=old_policy_critic_bound(graph,pi,critic,zeros(graph),"reference_graph",budget,trace)
    require(result["residuals"][root]["true_absolute_upper_units"]==0
            and result["D_units"][TERMINAL]==result["D_units"][root]==im.SCALE//16,
            "TERMINAL_CRITIC_ERROR_PROPAGATES")
    return dict(graph=graph,policy=pi,critic=critic,critic_bound=result,trace=trace)

def positive(budget):
    graph=fresh();root=graph["root_state_id"]
    old,new=policy(graph,"old.emit"),policy(graph,"new.root-text",{root:ACTIONS[1]})
    critic=emit_critic(graph);checked=compare(graph,old,graph,new,critic,budget);r=checked["result"]
    require(r["statewise_sufficient_gate"] and r["root_strict_sufficient_gate"]
            and r["root_gain_lower_units"]==3*im.SCALE//4
            and not r["shared_parameter_realization_verified"]
            and not r["physical_mean_MAC_nonincrease_verified"]
            and not r["actual_five_endpoint_gates_verified"]
            and not r["policy_iteration_optimality_claimed"],"CONDITIONAL_VALUE_IMPROVEMENT_SCOPE")
    return dict(graph=graph,old_policy=old,new_policy=new,critic=critic,comparison=checked)

def different_ids(budget):
    left,right=fresh("Clean"),fresh("Committed")
    old,new=policy(left,"old.clean"),policy(right,"new.committed-empty")
    checked=compare(left,old,right,new,emit_critic(left),budget);r=checked["result"]
    require(left["root_state_id"]!=right["root_state_id"] and r["alignment"]["complete_bijection"]
            and len(r["alignment"]["pairs"])==1 and r["statewise_sufficient_gate"]
            and r["root_gain_lower_units"]==0,"EXPLICIT_NATIVE_ID_ALIGNMENT")
    return dict(old_graph=left,new_graph=right,old_policy=old,new_policy=new,comparison=checked)

def reorder(budget):
    left=fresh();right=copy.deepcopy(left);right["nodes"].reverse();root=left["root_state_id"]
    old=policy(left,"old.root-text",{root:ACTIONS[1]});new=policy(right,"new.emit")
    old_eval=run_value(left,old,budget)
    checked=compare(left,old,right,new,old_eval["result"]["values"],budget);r=checked["result"]
    require(r["root_gain_lower_units"]==-3*im.SCALE//4 and not r["statewise_sufficient_gate"]
            and right["nodes"][0]["state_id"]!=root,"NODE_ORDER_IS_NOT_SEMANTIC_ALIGNMENT")
    return dict(old_graph=left,new_graph=right,old_policy=old,new_policy=new,
                old_value=old_eval,comparison=checked)

def mixture(budget):
    graph=flat();root=graph["root_state_id"];c=child(graph,root)
    reward(graph,c,ACTIONS[0],Q32//4)
    a=action(graph,root,ACTIONS[1])
    a["atoms"]=[dict(next_state_id=c,reward_raw=0,count=1),
                dict(next_state_id=c,reward_raw=Q32//4,count=2)];a["sample_count"]=3
    pi=policy(graph,"mixed.integer",mixtures={root:{ACTIONS[0]:1,ACTIONS[1]:2}})
    admission=admit_fixed_policy(graph,pi,budget);kernel=admission["kernels"][root]
    counts={(a["next_state_id"],a["reward_raw"]):a["count"] for a in kernel["atoms"]}
    require(kernel["sample_count"]==9 and counts=={(TERMINAL,0):3,(c,0):2,(c,Q32//4):4},
            "EXACT_LCM_INTEGER_JOINT_MIXTURE")
    result=run_value(graph,pi,budget);values=result["result"]["values"]
    manual=dict(action_id="manual.fixed",sample_count=9,atoms=[
        dict(next_state_id=TERMINAL,reward_raw=0,count=3),
        dict(next_state_id=c,reward_raw=0,count=2),
        dict(next_state_id=c,reward_raw=Q32//4,count=4)])
    expected=backup(manual,values,graph["eta_bits_hex"],budget)
    pure_emit=backup(action(graph,root,ACTIONS[0]),values,graph["eta_bits_hex"],budget)
    pure_text=backup(action(graph,root,ACTIONS[1]),values,graph["eta_bits_hex"],budget)
    wrong_average=(pure_emit+pure_text.times(2)).over(3)
    require(values[root]==expected and values[root].hi<wrong_average.lo,
            "JOINT_MIXTURE_CE_DIFFERS_FROM_AVERAGE_ACTION_CE")
    return dict(graph=graph,policy=pi,kernel=kernel,value=result,manual_joint=manual,
                manual_backup=expected,incorrect_average_action_CE=wrong_average)

def external_bounds(budget):
    graph=fresh("Clean");root=graph["root_state_id"];pi=policy(graph,"same.clean")
    e0,e1=zeros(graph),zeros(graph);e0[root]=e1[root]=im.SCALE//16
    checked=compare(graph,pi,graph,pi,emit_critic(graph),budget,e0,e1,
                    "external_entropic_L1_bounds_assumed");r=checked["result"]
    require(r["old_critic_bound"]["D_units"][root]==im.SCALE//16
            and r["root_gain_lower_units"]==-im.SCALE//8 and not r["actual_backend_verified"],
            "BOTH_EXPLICIT_OPERATOR_ERRORS_DEDUCTED")
    return dict(graph=graph,policy=pi,old_errors=e0,new_errors=e1,comparison=checked)

def terminal_model(budget):
    graph=fresh("Clean");root=graph["root_state_id"];pi=policy(graph,"same.clean")
    e0,e1=zeros(graph),zeros(graph);e1[TERMINAL]=im.SCALE//16
    checked=compare(graph,pi,graph,pi,emit_critic(graph),budget,e0,e1,
                    "external_entropic_L1_bounds_assumed");r=checked["result"]
    require(r["terminal_advantage_lower_units"]==-im.SCALE//16
            and r["E_units"][TERMINAL]==im.SCALE//16
            and r["root_gain_lower_units"]==-im.SCALE//16
            and not r["statewise_sufficient_gate"],"TERMINAL_MODEL_ERROR_NOT_DROPPED")
    return dict(graph=graph,policy=pi,old_errors=e0,new_errors=e1,comparison=checked)

def expect_error(function, code):
    try:
        function()
    except Exception as error:
        observed=getattr(error,"code",str(error))
        require(observed==code,"UNEXPECTED_REJECTION_"+str(observed))
        return dict(expected=code,observed=observed,error_type=type(error).__name__)
    raise ValueError("EXPECTED_REJECTION_NOT_OBSERVED_"+code)

def incomplete_inputs(budget):
    graph=fresh("Clean");root=graph["root_state_id"];pi=policy(graph,"baseline.clean")
    critic=emit_critic(graph);out=[];CURRENT["completed_negative_controls"]=out
    for name in NEGATIVE_CONTROLS:
        candidate=copy.deepcopy(pi);hat=dict(critic);e0=zeros(graph);scope="reference_graph"
        if name=="missing_operator_bounds":e0=None;expected="OPERATOR_BOUNDS_REQUIRED"
        elif name=="missing_critic_state":hat.pop(root);expected="COMPLETE_CONTINUATION_TABLE"
        elif name=="missing_action_weight":candidate["weights"][root].pop(ACTIONS[0]);expected="FULL_LEGAL_ACTION_WEIGHT_TABLE"
        elif name=="zero_policy_mass":candidate["weights"][root][ACTIONS[0]]=0;expected="POLICY_TOTAL_WEIGHT"
        elif name=="boolean_policy_weight":candidate["weights"][root][ACTIONS[0]]=True;expected="POLICY_INTEGER_WEIGHT"
        elif name=="oversized_bound":e0[root]=1<<512;scope="external_entropic_L1_bounds_assumed";expected="BOUND_INTEGER_LIMIT"
        elif name=="unknown_bound_scope":scope="general_driver";expected="BOUND_SCOPE_REQUIRED"
        trace={};CURRENT["active_negative_control"]=dict(name=name,candidate=candidate,critic=hat,
            errors=e0,scope=scope,trace=trace)
        def invoke():
            return check_policy_improvement(graph,pi,graph,candidate,hat,e0,zeros(graph),scope,budget,trace)
        observed=expect_error(invoke,expected)
        require(trace.get("status")=="unresolved_error","INCOMPLETE_TRACE_NOT_SUCCESS")
        out.append(dict(name=name,control=observed,trace=trace))
    require([v["name"] for v in out]==list(NEGATIVE_CONTROLS),"ALL_NEGATIVE_CONTROLS")
    return dict(graph=graph,baseline_policy=pi,controls=out)

def different_eta(budget):
    old=fresh("Clean");new=copy.deepcopy(old);new["eta_bits_hex"]=to_word(2.0)
    p0,p1=policy(old,"old.eta-one"),policy(new,"new.eta-two")
    observed=expect_error(lambda:compare(old,p0,new,p1,emit_critic(old),budget),
                          "ALIGNMENT_PHYSICAL_CONTRACT_CHANGED")
    return dict(old_graph=old,new_graph=new,old_policy=p0,new_policy=p1,control=observed)

def partial_domain(budget):
    old,new=fresh(),fresh("Clean");p0,p1=policy(old,"old.full"),policy(new,"new.root-only")
    observed=expect_error(lambda:compare(old,p0,new,p1,emit_critic(old),budget),
                          "ALIGNMENT_COMPLETE_BIJECTION_REQUIRED")
    return dict(old_graph=old,new_graph=new,old_policy=p0,new_policy=p1,control=observed,
                missing_states_filled=False)

def general_driver(budget):
    graph=fresh("Clean");graph["schema"]="hepta.general-recursive-driver.v1"
    pi=policy(graph,"unsupported.general-driver")
    observed=expect_error(lambda:run_value(graph,pi,budget),"FIXED_ENTROPIC_GRAPH_REQUIRED")
    return dict(graph=graph,policy=pi,control=observed,general_driver_evaluated=False)

def rekey(graph):
    old_root=graph["root_state_id"]
    ids={n["state_id"]:state_id(graph["config"],n["snapshot"],graph["context"])
         for n in graph["nodes"]}
    for n in graph["nodes"]:
        n["state_id"]=ids[n["state_id"]]
        for a in n["actions"]:
            for atom in a["atoms"]:
                if atom["next_state_id"]!=TERMINAL:
                    atom["next_state_id"]=ids[atom["next_state_id"]]
            a["atoms"].sort(key=lambda v:(v["next_state_id"],v["reward_raw"]))
    graph["root_state_id"]=ids[old_root]

def different_input(budget):
    old=fresh("Clean");new=copy.deepcopy(old);new["config"]["q_index"]=1;rekey(new)
    p0,p1=policy(old,"old.input-zero"),policy(new,"new.input-one")
    observed=expect_error(lambda:compare(old,p0,new,p1,emit_critic(old),budget),
                          "ALIGNMENT_PHYSICAL_CONTRACT_CHANGED")
    return dict(old_graph=old,new_graph=new,old_policy=p0,new_policy=p1,control=observed,
                population_improvement_inferred=False)

CASE_FUNCTIONS = (
    fixed_vs_optimal, optimal_trap, bad_successor, unvisited, terminal_critic,
    positive, different_ids, reorder, mixture, external_bounds, terminal_model,
    incomplete_inputs, different_eta, partial_domain, general_driver, different_input,
)

def wire(value):
    if type(value) is im.Interval:
        return value.record()
    if type(value) is dict:
        return {key:wire(item) for key,item in value.items()}
    if type(value) in (tuple,list):
        return [wire(item) for item in value]
    if value is None or type(value) in (str,int,bool):
        return value
    raise ValueError("UNEXPECTED_REGRESSION_OUTPUT_TYPE_"+type(value).__name__)
