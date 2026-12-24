"""Eleven fixed rational checks for the policy/critic bridge; no graph, model or LP input."""
CASE_NAMES = (
    "local_input_gain_global_mixture_loss", "root_advantage_bad_successor",
    "unvisited_critic_error", "implicit_Z_noncomparison",
    "implicit_monotone_amplification", "old_residual_amplification",
    "risk_weight_is_not_physical_probability", "strict_child_not_strict_root",
    "two_round_finite_policy_improvement", "optimal_backup_is_not_old_policy_value",
    "policy_qualified_id_alignment",
)

def need(ok, message):
    if not ok:
        raise ValueError(message)

def vec(q, *values):
    return tuple(q.number(value) for value in values)

def strings(values):
    return [str(value) for value in values]

def affine(q, reward, matrix, values):
    need(len(reward) == len(matrix) == len(values) == 2, "fixed_two_control_states")
    need(all(len(row) == 2 for row in matrix), "fixed_two_by_two_matrix")
    return tuple(q.add(r, q.dot(row, values)) for r, row in zip(reward, matrix, strict=True))

def local_global(q):
    zero, one, two, delta = vec(q, "0", "1", "2", "1/16")
    old, new = (zero, two), (delta, q.add(two, -q.mul(two, delta)))
    probabilities = vec(q, "1/2", "1/2")
    old_global, new_global = q.dot(probabilities, old), q.dot(probabilities, new)
    gain, prediction = q.add(new[0], -old[0]), delta
    armijo = q.div(prediction, q.number("4"))
    need(gain == q.number("1/16") and gain > zero and gain >= armijo
         and old_global == one and new_global == q.number("31/32"), "local_gain_global_loss")
    metrics = dict(quality=one, pixel_error=zero, physical_cost=two)
    return dict(old_input_values=strings(old), new_input_values=strings(new),
        old_global=str(old_global), new_global=str(new_global), local_gain=str(gain),
        armijo_rhs=str(armijo), unchanged_local_metrics={k:str(v) for k,v in metrics.items()},
        global_driver="physical expectation; deterministic local CE agrees",
        local_other_three_gates=True, global_improvement=False)

def bad_successor(q):
    old_reward, new_reward = vec(q, "0", "2"), vec(q, "1", "-4")
    P0, P1 = (vec(q, "0", "0"), vec(q, "0", "0")), (vec(q, "0", "1"), vec(q, "0", "0"))
    old_value, new_value = old_reward, vec(q, "-3", "-4")
    need(affine(q, old_reward, P0, old_value) == old_value
         and affine(q, new_reward, P1, new_value) == new_value, "true_fixed_policy_values")
    one_step = affine(q, new_reward, P1, old_value)
    advantage = tuple(q.add(x, -y) for x,y in zip(one_step, old_value, strict=True))
    child_deficit = q.number("6")
    root_lower = q.add(advantage[0], -child_deficit)
    old_cost, new_cost = q.number("2"), q.add(q.number("1"), q.number("1"))
    need(advantage == vec(q, "3", "-6") and root_lower == new_value[0]
         and old_cost == new_cost, "root_only_advantage_is_insufficient_and_bound_tight")
    return dict(P0=[strings(row) for row in P0], P1=[strings(row) for row in P1],
        reward0=strings(old_reward), reward1=strings(new_reward), old_value=strings(old_value),
        new_value=strings(new_value), advantage=strings(advantage), root_lower=str(root_lower),
        old_root_cost=str(old_cost), new_root_cost=str(new_cost))

def unvisited(q):
    old_reward, new_reward, old_value = vec(q, "0", "-4"), vec(q, "1", "-4"), vec(q, "0", "-4")
    P0, P1 = (vec(q, "0", "0"), vec(q, "0", "0")), (vec(q, "0", "1"), vec(q, "0", "0"))
    critic, true_new = vec(q, "0", "2"), vec(q, "-3", "-4")
    old_backup = affine(q, old_reward, P0, critic)
    residual = tuple(abs(q.add(x, -y)) for x,y in zip(critic, old_backup, strict=True))
    new_backup = affine(q, new_reward, P1, critic)
    estimated = q.add(new_backup[0], -old_backup[0])
    D = residual
    lower = q.add(estimated, -q.add(q.dot(P0[0], D), q.dot(P1[0], D)))
    need(residual == vec(q, "0", "6") and estimated == q.number("3")
         and lower == q.number("-3")
         and affine(q, new_reward, P1, true_new) == true_new, "new_visited_state_needs_old_policy_critic_bound")
    return dict(old_value=strings(old_value), critic=strings(critic), true_new_value=strings(true_new),
        old_residual=strings(residual), critic_error_bound=strings(D),
        estimated_root_difference=str(estimated), true_root_difference=str(true_new[0]),
        rigorous_root_lower=str(lower), behavior_root_residual=str(residual[0]))

def implicit_coefficients(q, alpha, beta):
    one, half = vec(q, "1", "1/2")
    denominator = q.add(one, -alpha)
    need(denominator > 0, "unique_fixed_linear_implicit_step")
    return tuple(q.div(q.mul(half, q.add(one, sign)), denominator) for sign in (beta, -beta))

def noncomparison(q):
    coefficients = implicit_coefficients(q, q.number("0"), q.number("2"))
    old, new = vec(q, "0", "0"), vec(q, "0", "1")
    old_u, new_u = q.dot(coefficients, old), q.dot(coefficients, new)
    need(coefficients == vec(q, "3/2", "-1/2") and new_u < old_u
         and all(a <= b for a,b in zip(old, new, strict=True)), "Z_comparison_counterexample")
    return dict(alpha="0", beta="2", h="1", probabilities=["1/2","1/2"],
        centered_increments=["1","-1"], covariance="1", derivative_row=strings(coefficients),
        old_continuation=strings(old), new_continuation=strings(new), old_u=str(old_u),
        new_u=str(new_u), unique_solution=True, coordinate_comparison=False)

def implicit_monotone(q):
    alpha, beta = vec(q, "1/2", "1/2")
    coefficients = implicit_coefficients(q, alpha, beta)
    values, shifted = vec(q, "0", "1"), vec(q, "1", "2")
    u, shifted_u = q.dot(coefficients, values), q.dot(coefficients, shifted)
    mu, z = q.dot(vec(q, "1/2", "1/2"), values), q.dot(vec(q, "1/2", "-1/2"), values)
    driver = q.add(q.mul(alpha, u), q.mul(beta, z))
    residual = q.add(u, -q.add(mu, driver))
    L = q.total(coefficients)
    need(coefficients == vec(q, "3/2", "1/2") and residual == 0 and all(x >= 0 for x in coefficients)
         and q.add(shifted_u, -u) == L == q.number("2"), "monotone_implicit_step_not_contraction")
    return dict(alpha=str(alpha), beta=str(beta), h="1", derivative_row=strings(coefficients),
        continuation=strings(values), u=str(u), residual=str(residual), sup_norm_L=str(L),
        shifted_u=str(shifted_u), contraction=False)

def residual_amplification(q):
    epsilon = q.number("1/16")
    matrix = (vec(q, "0", "2"), vec(q, "0", "0"))
    true_value, reward = vec(q, "0", "0"), vec(q, "0", "0")
    critic = (q.mul(q.number("2"), epsilon), epsilon)
    backup = affine(q, reward, matrix, critic)
    residual = tuple(abs(q.add(x, -y)) for x,y in zip(critic, backup, strict=True))
    D = (q.add(residual[0], q.mul(q.number("2"), residual[1])), residual[1])
    actual_error = tuple(abs(q.add(x, -y)) for x,y in zip(critic, true_value, strict=True))
    need(residual == (q.number("0"), epsilon) and D == actual_error
         and D[0] == q.number("1/8"), "residual_requires_noncontractive_propagation")
    return dict(utility_influence_matrix=[strings(row) for row in matrix], physical_matrix_claimed=False,
        critic=strings(critic), residual=strings(residual), error_bound=strings(D),
        actual_error=strings(actual_error))

def physical_probability(q):
    physical, tilt, costs = vec(q, "1/2", "1/2"), vec(q, "3/4", "1/4"), vec(q, "0", "4")
    budget = q.number("1")
    true_cost, tilted_cost = q.dot(physical, costs), q.dot(tilt, costs)
    need(q.total(physical) == q.total(tilt) == 1 and true_cost == q.number("2")
         and tilted_cost == budget and true_cost > budget, "utility_weights_cannot_admit_physical_budget")
    return dict(physical_probabilities=strings(physical), utility_weights=strings(tilt),
        costs=strings(costs), budget=str(budget), true_expected_cost=str(true_cost),
        utility_weighted_cost=str(tilted_cost), physical_budget_pass=False, mistaken_tilt_pass=True)

def strict_child(q):
    old, new, p = vec(q, "0", "0"), vec(q, "1", "0"), vec(q, "1/2", "1/2")
    values = []
    for continuation in (old, new):
        mu = q.dot(p, continuation)
        z = q.dot(vec(q, "1/2", "-1/2"), continuation)
        value = q.add(mu, -abs(z))
        need(value == min(continuation), "min_driver_identity")
        values.append(value)
    need(new[0] > old[0] and values[0] == values[1] == 0 and all(x > 0 for x in p),
         "strict_child_physical_reach_does_not_force_strict_root")
    return dict(old_continuation=strings(old), new_continuation=strings(new),
        physical_probabilities=strings(p), old_root=str(values[0]), new_root=str(values[1]),
        strict_child=True, strict_root=False)

def finite_greedy(q):
    zero, one, two = vec(q, "0", "1", "2")
    value0 = (zero, zero)
    root_Q0, child_Q0 = (zero, value0[1]), (zero, one)
    need(root_Q0[0] == root_Q0[1] and child_Q0[1] > child_Q0[0], "first_round_declared_tie_stop")
    value1 = (zero, one)
    root_Q1 = (zero, value1[1])
    value2 = (q.add(zero, value1[1]), one)
    all_policy_values = tuple((q.add(zero,child) if follow else zero, child)
                              for follow in (False,True) for child in (zero,one))
    advantage1 = tuple(q.add(x,-y) for x,y in zip(value1,value0,strict=True))
    advantage2 = tuple(q.add(x,-y) for x,y in zip(value2,value1,strict=True))
    optimum = tuple(max(v[index] for v in all_policy_values) for index in range(2))
    stop_cost, continue_cost = two, q.add(one, one)
    need(root_Q1[1] > root_Q1[0] and value2 == optimum == (one,one)
         and all(a <= b <= c for a,b,c in zip(value0, value1, value2, strict=True))
         and advantage1 == (zero,one) and advantage2 == (one,zero)
         and stop_cost == continue_cost, "two_round_exact_finite_policy_improvement")
    return dict(depth=2, value0=strings(value0), value1=strings(value1), value2=strings(value2),
        root_Q0=strings(root_Q0), child_Q0=strings(child_Q0), root_Q1=strings(root_Q1),
        first_policy_advantage=strings(advantage1), second_policy_advantage=strings(advantage2),
        complete_rectangular_policy_values=[strings(v) for v in all_policy_values],
        optimum=strings(optimum), root_stop_cost=str(stop_cost), root_continue_cost=str(continue_cost),
        first_round_root_tie_choice="retain stop", shared_network_realization_claimed=False)

def optimal_not_old(q):
    old_reward, new_reward = vec(q, "1", "0"), vec(q, "0", "0")
    P0, P1 = (vec(q, "0", "0"), vec(q, "0", "0")), (vec(q, "0", "1"), vec(q, "0", "0"))
    old_value, new_value, critic = vec(q, "1", "0"), vec(q, "0", "0"), vec(q, "10", "10")
    optimal_backup = (max(q.number("1"), critic[1]), max(q.number("0"), q.number("10")))
    optimal_residual = tuple(abs(q.add(x,-y)) for x,y in zip(critic,optimal_backup,strict=True))
    old_backup, new_backup = affine(q,old_reward,P0,critic), affine(q,new_reward,P1,critic)
    old_residual = tuple(abs(q.add(x,-y)) for x,y in zip(critic,old_backup,strict=True))
    estimated = tuple(q.add(x,-y) for x,y in zip(new_backup,old_backup,strict=True))
    correct_lower = tuple(q.add(a,-q.add(q.dot(row0,old_residual),q.dot(row1,old_residual)))
                          for a,row0,row1 in zip(estimated,P0,P1,strict=True))
    true_delta = tuple(q.add(x,-y) for x,y in zip(new_value,old_value,strict=True))
    need(affine(q,old_reward,P0,old_value)==old_value
         and affine(q,new_reward,P1,new_value)==new_value
         and optimal_residual==vec(q,"0","0") and old_residual==vec(q,"9","10")
         and estimated==vec(q,"9","0") and correct_lower==true_delta==vec(q,"-1","0"),
         "optimal_zero_residual_cannot_certify_old_policy_critic")
    return dict(old_value=strings(old_value), new_value=strings(new_value), critic=strings(critic),
        optimal_backup=strings(optimal_backup), optimal_residual=strings(optimal_residual),
        old_policy_backup=strings(old_backup), old_policy_residual=strings(old_residual),
        estimated_action_difference=strings(estimated), true_difference=strings(true_delta),
        correct_advantage_lower=strings(correct_lower), mistaken_zero_error_gate=True,
        legitimate_improvement_gate=False)

def id_alignment(q):
    old, new_storage = vec(q,"1","3"), vec(q,"4","0")
    permutation = (vec(q,"0","1"),vec(q,"1","0"))
    aligned = tuple(q.dot(row,new_storage) for row in permutation)
    naive = tuple(q.add(x,-y) for x,y in zip(new_storage,old,strict=True))
    correct = tuple(q.add(x,-y) for x,y in zip(aligned,old,strict=True))
    old_by_id = dict(zip(("policy0:r","policy0:c"),old,strict=True))
    new_by_id = dict(zip(("policy1:c","policy1:r"),new_storage,strict=True))
    common_ids = set(old_by_id)&set(new_by_id)
    vacuous = all(new_by_id[s]>=old_by_id[s] for s in common_ids)
    need(not common_ids and vacuous and naive==vec(q,"3","-3")
         and correct==vec(q,"-1","1") and naive[0]>0 and correct[0]<0,
         "policy_qualified_IDs_need_explicit_semantic_alignment")
    return dict(old_order=["r","c"], new_storage_order=["c","r"], old_value=strings(old),
        new_stored_value=strings(new_storage), alignment_matrix=[strings(row) for row in permutation],
        aligned_new_value=strings(aligned), naive_position_delta=strings(naive),
        correct_semantic_delta=strings(correct), raw_ID_intersection_size=len(common_ids),
        mistaken_empty_intersection_pass=vacuous, Native_state_id_computed=False,
        identity_scope="Illustrative policy-qualified labels; actual Native framing is source-bound separately.")

def run(q, progress):
    need(type(progress) is dict and not progress, "fresh_finite_progress")
    progress.update(complete=False, active=None, completed=[])
    functions = (local_global, bad_successor, unvisited, noncomparison, implicit_monotone,
                 residual_amplification, physical_probability, strict_child, finite_greedy,
                 optimal_not_old, id_alignment)
    for name, function in zip(CASE_NAMES, functions, strict=True):
        progress["active"] = name
        before = q.report()["checked_attempted"]
        details = function(q)
        progress["completed"].append(dict(name=name, verified=True, details=details,
            fraction_checks_attempted=q.report()["checked_attempted"]-before))
    progress.update(complete=True, active=None)
