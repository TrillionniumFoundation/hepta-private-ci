"""Old-policy residual envelopes and explicitly aligned finite entropic improvement gates."""
import interval_math as im
from mp1_graph import TERMINAL, canonical, digest_bytes, require
from fixed_policy import (_evaluate_admitted, admit_fixed_policy, selected_successors,
                          units, value_table, work)
from policy_alignment import _align_admitted

def error_table(values, admission, scope, budget):
    require(scope in ("reference_graph","external_entropic_L1_bounds_assumed"), "BOUND_SCOPE_REQUIRED")
    require(type(values) is dict
            and set(values) == set(admission["index"]["nodes"])|{TERMINAL},
            "OPERATOR_BOUNDS_REQUIRED")
    for value in values.values():
        require(units(value,budget) >= 0, "OPERATOR_BOUND_NONNEGATIVE")
    if scope == "reference_graph":
        require(all(value == 0 for value in values.values()), "REFERENCE_OPERATOR_BRIDGE_IS_ZERO")
    return digest_bytes(canonical(values))

def _successor_max(admission, sid, table, budget, mapping=None):
    work(budget,"successor_bound_maxima")
    children=selected_successors(admission,sid)
    require(children,"NONEMPTY_SELECTED_LAW")
    return max(table[child if mapping is None else mapping[child]] for child in children)

def _old_bound(admission, critic, backup_result, errors, scope, budget):
    require(backup_result["quantity"] == "fixed_policy_backup"
            and backup_result["graph_sha256"] == admission["graph_sha256"]
            and backup_result["policy_sha256"] == admission["policy_sha256"],
            "OLD_FIXED_POLICY_BACKUP_REQUIRED")
    value_table(critic,admission["index"],budget)
    error_id=error_table(errors,admission,scope,budget)
    residuals,bounds={},{}
    terminal_residual=critic[TERMINAL]-im.ZERO
    terminal_upper=units(max(abs(terminal_residual.lo),abs(terminal_residual.hi))
                         +errors[TERMINAL],budget)
    residuals[TERMINAL]=dict(interval=terminal_residual.record(),
                            true_absolute_upper_units=terminal_upper)
    bounds[TERMINAL]=terminal_upper
    for sid in admission["index"]["order"]:
        work(budget,"old_residual_states")
        residual=critic[sid]-backup_result["values"][sid]
        upper=units(max(abs(residual.lo),abs(residual.hi))+errors[sid],budget)
        child_bound=_successor_max(admission,sid,bounds,budget)
        bounds[sid]=units(upper+child_bound,budget)
        residuals[sid]=dict(interval=residual.record(),true_absolute_upper_units=upper,
                           selected_child_max_units=child_bound)
    return dict(schema="hepta.fixed-policy.critic-bound.v1",
        quantity="old_fixed_policy_critic_absolute_error_upper",
        graph_sha256=admission["graph_sha256"],policy_sha256=admission["policy_sha256"],
        operator_error_sha256=error_id,bound_scope=scope,denominator_power=im.BITS,
        residuals=residuals,D_units=bounds,
        comparison_basis="fixed eta entropic monotonicity and continuation sup-Lipschitz 1",
        true_backend_bound_verified=False,shared_parameter_realization_verified=False)

def old_policy_critic_bound(graph, policy, critic, operator_error_upper, bound_scope, budget, trace):
    """Bounds are explicit. None/missing entries are unresolved, never an implicit zero."""
    admission=admit_fixed_policy(graph,policy,budget)
    error_table(operator_error_upper,admission,bound_scope,budget)
    result=_evaluate_admitted(graph,policy,admission,budget,trace,fixed_values=critic)
    return _old_bound(admission,critic,result,operator_error_upper,bound_scope,budget)

def _check_policy_improvement(graph0,policy0,graph1,policy1,critic0,errors0,errors1,
                             bound_scope,budget,trace):
    """Pairwise policy comparison only; no greedy/optimal-policy-iteration assertion."""
    require(type(trace) is dict and not trace,"FRESH_COMPARISON_TRACE")
    trace.update(old_backup=[],new_backup=[],status="admitting")
    old=admit_fixed_policy(graph0,policy0,budget)
    new=admit_fixed_policy(graph1,policy1,budget)
    aligned=_align_admitted(graph0,old,graph1,new,budget)
    old_critic_id=value_table(critic0,old["index"],budget)
    old_error_id=error_table(errors0,old,bound_scope,budget)
    new_error_id=error_table(errors1,new,bound_scope,budget)
    critic1={new_id:critic0[old_id] for old_id,new_id in aligned["old_to_new"].items()}
    backup0=_evaluate_admitted(graph0,policy0,old,budget,trace["old_backup"],critic0)
    backup1=_evaluate_admitted(graph1,policy1,new,budget,trace["new_backup"],critic1)
    critic_bound=_old_bound(old,critic0,backup0,errors0,bound_scope,budget)
    D=critic_bound["D_units"]
    terminal_advantage=units(-errors0[TERMINAL]-errors1[TERMINAL],budget)
    advantages={TERMINAL:terminal_advantage}
    E={TERMINAL:max(0,-terminal_advantage)}
    rows={}
    for old_id in old["index"]["order"]:
        work(budget,"aligned_advantage_states")
        new_id=aligned["old_to_new"][old_id]
        old_child=_successor_max(old,old_id,D,budget)
        new_child=_successor_max(new,new_id,D,budget,aligned["new_to_old"])
        left,right=backup1["values"][new_id],backup0["values"][old_id]
        lower=units(left.lo-right.hi-errors1[new_id]-errors0[old_id]-new_child-old_child,budget)
        advantages[old_id]=lower
        deficit=max(0,-lower)
        downstream=_successor_max(new,new_id,E,budget,aligned["new_to_old"])
        E[old_id]=units(deficit+downstream,budget)
        rows[old_id]=dict(semantic_key=aligned["old_semantic_keys"][old_id],
            old_native_id=old_id,new_native_id=new_id,
            old_backup=right.record(),new_backup=left.record(),
            old_operator_error_upper_units=errors0[old_id],
            new_operator_error_upper_units=errors1[new_id],
            old_critic_child_max_units=old_child,new_critic_child_max_units=new_child,
            advantage_lower_units=lower,epsilon_units=deficit,
            new_policy_downstream_deficit_units=downstream,
            value_change_lower_units=units(lower-downstream,budget),E_units=E[old_id])
    root=graph0["root_state_id"]
    require(value_table(critic0,old["index"],budget)==old_critic_id
            and error_table(errors0,old,bound_scope,budget)==old_error_id
            and error_table(errors1,new,bound_scope,budget)==new_error_id,
            "COMPARISON_INPUT_CHANGED")
    require(digest_bytes(canonical(graph0))==old["graph_sha256"]
            and digest_bytes(canonical(graph1))==new["graph_sha256"]
            and digest_bytes(canonical(policy0))==old["policy_sha256"]
            and digest_bytes(canonical(policy1))==new["policy_sha256"],
            "COMPARISON_GRAPH_POLICY_CHANGED")
    trace["status"]="bounded"
    budget.check()
    return dict(schema="hepta.fixed-policy.improvement-check.v1",
        quantity="aligned_fixed_policy_advantage_lower_bounds",bound_scope=bound_scope,
        denominator_power=im.BITS,alignment=aligned,old_critic_bound=critic_bound,states=rows,
        terminal_advantage_lower_units=terminal_advantage,
        statewise_sufficient_gate=all(value>=0 for value in advantages.values()),
        root_native_id=root,root_gain_lower_units=rows[root]["value_change_lower_units"],
        root_strict_sufficient_gate=rows[root]["value_change_lower_units"]>0,
        E_units=E,all_semantic_states_checked=True,
        registered_graph_path_budgets_validated=True,
        physical_mean_MAC_nonincrease_verified=False,quality_pixel_gates_verified=False,
        actual_five_endpoint_gates_verified=False,actual_backend_verified=False,
        shared_parameter_realization_verified=False,general_recursive_driver_implemented=False,
        policy_iteration_optimality_claimed=False,global_original_goal_closed=False)

def check_policy_improvement(graph0,policy0,graph1,policy1,critic0,errors0,errors1,
                             bound_scope,budget,trace):
    try:
        return _check_policy_improvement(graph0,policy0,graph1,policy1,critic0,errors0,errors1,
                                         bound_scope,budget,trace)
    except Exception as error:
        if type(trace) is dict:
            trace.update(status="unresolved_error",error_type=type(error).__name__,error=str(error))
        raise
