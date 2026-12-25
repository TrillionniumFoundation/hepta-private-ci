"""Predeclared finite CE checks. Executed only after the entry identity gate."""
from decimal import Decimal as D
from fractions import Fraction as F
from ce_math import WORK, Dual, VALUE_TOL, FD_TOL, LIMIT_TOL, ce_dual, dec, exp, ln
from ce_tree import graph, solve
from ce_family import THETA_POINTS, family, clock_profile, clock_path_laws
from saved_reference import load_saved, all_policy_reference, path_ce, witness_leaves

PLAN = {"cases": 75, "checks": 381, "saved_profiles": 28, "saved_risk_cases": 56,
        "saved_policy_rows": 4470, "saved_feasible_moments": 4448,
        "saved_infeasible_risk_cases": 16, "family_cases": 9, "family_fd": 54,
        "limit_cases": 3, "clock_cases": 2, "score_cases": 2, "hidden_cases": 1,
        "tie_cases": 2, "family_direct_evaluations": 120,
        "family_recursive_evaluations": 9, "bellman_roots": 118,
        "bellman_nodes_upper_bound": 950, "model_calls": 0, "optimizer_updates": 0}
FD_STEPS = (D("1e-5"), D("5e-6"))
LIMIT_GAMMA = D("1e-20")

def saved_checks(input_path, check, emit_policy, ln2):
    profiles, policies = load_saved(input_path)
    for profile in profiles:
        g = graph(profile)
        rows = policies[profile["name"]]
        for label, gamma in (("ln2", ln2), ("2ln2", 2*ln2)):
            local = solve(g, gamma, "dynamic")
            absolute = solve(g, gamma, "absolute")
            reference = all_policy_reference(rows, gamma, label, emit_policy)
            key = "saved/"+profile["name"]+"/"+label
            check.case(key, dict(gamma=gamma, dynamic=local, absolute=absolute,
                                path_optimum=reference, saved_raw_count=len(rows)))
            check.exact(key+"/feasible", (local is None, absolute is None),
                        (reference is None, reference is None))
            if reference is not None:
                check.close(key+"/absolute", local[0], absolute[0], VALUE_TOL)
                check.close(key+"/path_optimum", local[0], reference, VALUE_TOL)
                leaves = witness_leaves(rows, local[1])
                check.exact(key+"/witness_in_inventory", leaves is not None, True)
                value, _ = path_ce(leaves, gamma)
                check.close(key+"/same_witness", local[0], value, VALUE_TOL)

def parts(leaves, gamma):
    if gamma == 0:
        direct = [sum(p.v*y.g[j] for p, y in leaves) for j in range(3)]
        score = [sum(y.v*p.g[j] for p, y in leaves) for j in range(3)]
    else:
        numerators = [p.v*exp(-gamma*y.v) for p, y in leaves]
        total = sum(numerators)
        weights = [x/total for x in numerators]
        direct = [sum(w*y.g[j] for w, (_, y) in zip(weights, leaves)) for j in range(3)]
        score = [-sum(w*p.g[j]/p.v for w, (p, _) in zip(weights, leaves))/gamma
                 for j in range(3)]
    return direct, score

def family_checks(check, ln2):
    mean_reference = {}
    for i, theta in enumerate(THETA_POINTS):
        for label, gamma in (("zero", D(0)), ("ln2", ln2), ("2ln2", 2*ln2)):
            direct, leaves = family(theta, gamma, "direct")
            recursive, _ = family(theta, gamma, "recursive")
            pathwise, score = parts(leaves, gamma)
            key = "gradient/"+str(i)+"/"+label
            check.case(key, dict(theta=theta, gamma=gamma, direct=direct,
                                recursive=recursive, pathwise=pathwise, score=score,
                                leaves=[dict(probability=p, return_value=y) for p, y in leaves],
                                fd_steps=FD_STEPS, hard_budget=3,
                                segment_durations=[1, 1, 1], segment_hard_charges=[1, 1, 1]))
            check.close(key+"/value", direct.v, recursive.v, VALUE_TOL)
            for j in range(3):
                check.close(key+"/recursive_gradient/"+str(j), direct.g[j], recursive.g[j], VALUE_TOL)
                check.close(key+"/score_pathwise/"+str(j), direct.g[j], pathwise[j]+score[j], VALUE_TOL)
                for h in FD_STEPS:
                    plus, minus = list(map(dec, theta)), list(map(dec, theta))
                    plus[j] += h
                    minus[j] -= h
                    a = family(plus, gamma, "direct")[0].v
                    b = family(minus, gamma, "direct")[0].v
                    check.close(key+"/fd/"+str(j)+"/"+str(h), (a-b)/(2*h), direct.g[j], FD_TOL)
            if gamma == 0:
                mean_reference[i] = direct
    for i, theta in enumerate(THETA_POINTS):
        near, leaves = family(theta, LIMIT_GAMMA, "direct")
        mean = mean_reference[i]
        key = "gamma_limit/"+str(i)
        check.case(key, dict(theta=theta, gamma=LIMIT_GAMMA, near=near, affine=mean))
        check.close(key+"/value", near.v, mean.v, LIMIT_TOL)
        for j in range(3):
            check.close(key+"/gradient/"+str(j), near.g[j], mean.g[j], LIMIT_TOL)

def clock_checks(check, ln2):
    gamma = 16*ln2
    g = graph(clock_profile())
    local, absolute, wrong = solve(g, gamma), solve(g, gamma, "absolute"), solve(g, gamma, "wrong")
    laws = clock_path_laws()
    direct_values = [path_ce(x["leaves"], gamma)[0] for x in laws]
    ratios = {}
    for t in (1, 2):
        scale = dec(F(1, 2)**(3-t))
        ratios[t] = (dec(F(1, 4))+dec(F(3, 4))*exp(-gamma*scale))/exp(-gamma*scale/2)
    key = "clock/random_duration_wrong_local_gamma"
    check.case(key, dict(gamma=gamma, dynamic=local, absolute=absolute, wrong=wrong,
                        full_path_laws=laws, full_path_values=direct_values, wrong_ratios=ratios))
    check.close(key+"/absolute", local[0], absolute[0], VALUE_TOL)
    check.close(key+"/full_path_max", local[0], max(direct_values), VALUE_TOL)
    check.close(key+"/closed_moment", local[0], -ln(dec(F(7, 16)))/gamma, VALUE_TOL)
    for t in (1, 2):
        check.exact(key+"/correct_action/"+str(t), local[1]["at_"+str(t)], "risky")
        check.exact(key+"/wrong_action/"+str(t), wrong[1]["at_"+str(t)], "safe")
        check.close(key+"/wrong_ratio/"+str(t), ratios[t], dec(F(19, 16) if t == 1 else F(259, 64)), VALUE_TOL)
    check.close(key+"/correct_risky_safe_moment_ratio", dec(F(7, 16))/dec(F(1, 2)), dec(F(7, 8)), VALUE_TOL)
    gamma = 2*ln2
    g = graph(clock_profile(F(1), F(3, 5)))
    local, absolute, affine = solve(g, gamma), solve(g, gamma, "absolute"), solve(g, D(0))
    ratio = (dec(F(2, 5))+dec(F(3, 5))*exp(-gamma))/exp(-gamma/2)
    key = "clock/ce_and_affine_choose_differently"
    check.case(key, dict(gamma=gamma, ce=local, absolute=absolute, affine=affine, risky_safe_moment_ratio=ratio))
    for t in (1, 2):
        check.exact(key+"/ce_action/"+str(t), local[1]["at_"+str(t)], "safe")
        check.exact(key+"/affine_action/"+str(t), affine[1]["at_"+str(t)], "risky")
    check.close(key+"/ce_value", local[0], D("0.5"), VALUE_TOL)
    check.close(key+"/affine_value", affine[0], D("0.6"), VALUE_TOL)
    check.close(key+"/risky_safe_moment_ratio", ratio, D("1.1"), VALUE_TOL)
    check.close(key+"/absolute", local[0], absolute[0], VALUE_TOL)

def closed_checks(check, ln2):
    for p in (F(1, 3), F(2, 3)):
        probability = Dual(p, (1, 0, 0))
        leaves = [(probability, Dual(1)), (1-probability, Dual(0))]
        value = ce_dual(leaves, ln2)
        direct, score = parts(leaves, ln2)
        expected = 1/((2-dec(p))*ln2)
        key = "physical_score/"+str(p)
        check.case(key, dict(p=p, value=value, pathwise=direct, score=score, closed_gradient=expected))
        check.close(key+"/closed_gradient", value.g[0], expected, VALUE_TOL)
        check.exact(key+"/pathwise_only_zero", direct[0], D(0))
        check.exact(key+"/score_omission_wrong", value.g[0] > 0, True)
    a_atoms = ((F(1, 2), 0, 0), (F(1, 2), 1, 1))
    b_atoms = ((F(1, 2), 0, 1), (F(1, 2), 1, 0))
    joint_a = sum(p*F(2)**(cost-payoff) for p, cost, payoff in a_atoms)
    joint_b = sum(p*F(2)**(cost-payoff) for p, cost, payoff in b_atoms)
    product = sum(p*F(2)**cost for p, cost, _ in a_atoms)*sum(p*F(2)**(-payoff) for p, _, payoff in a_atoms)
    key = "hidden_cost/joint_not_marginal"
    check.case(key, dict(a_atoms=a_atoms, b_atoms=b_atoms, moment_a=joint_a,
                        moment_b=joint_b, wrong_product=product))
    check.exact(key+"/a", joint_a, F(1))
    check.exact(key+"/b", joint_b, F(5, 4))
    check.exact(key+"/wrong_product", product, F(9, 8))
    check.exact(key+"/product_wrong_for_both", product != joint_a and product != joint_b, True)
    for point in (F(1, 4), F(0)):
        theta = Dual(point, (1, 0, 0))
        branches = [ce_dual([(Dual(1), y)], ln2) for y in (theta, -theta)]
        best = max(x.v for x in branches)
        key = "policy_envelope/"+str(point)
        check.case(key, dict(point=point, branches=branches, optimum=best))
        if point:
            check.close(key+"/value", best, dec(F(1, 4)), VALUE_TOL)
            check.close(key+"/strict_gap", branches[0].v-branches[1].v, dec(F(1, 2)), VALUE_TOL)
            check.close(key+"/stable_gradient", branches[0].g[0], D(1), VALUE_TOL)
        else:
            check.exact(key+"/tie_value", best, D(0))
            check.exact(key+"/active_policies", sum(x.v == best for x in branches), 2)
            for direction in (1, -1):
                tangent = max(x.g[0]*direction for x in branches)
                check.close(key+"/direction/"+str(direction), tangent, D(1), VALUE_TOL)
            check.exact(key+"/chosen_ordinary_gradient_not_direction_minus", branches[0].g[0]*-1 != D(1), True)

def run_all(input_path, check, emit_policy):
    ln2 = ln(D(2))
    saved_checks(input_path, check, emit_policy, ln2)
    family_checks(check, ln2)
    clock_checks(check, ln2)
    closed_checks(check, ln2)
    return dict(WORK)
