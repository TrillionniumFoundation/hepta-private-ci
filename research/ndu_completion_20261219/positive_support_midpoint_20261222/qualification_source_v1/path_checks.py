"""Exact path checks on four declared depth-two kernels; no RNG or model."""
from fractions import Fraction as F
from itertools import product
from grid_cases import compile_call, domination, reference, tv


def path_cases():
    biased = ((15 / 16, 1 / 16), 4)
    half = ((0.5, 0.5), 4)
    quarter = ((0.25, 0.75), 4)
    stop = ((0.75, 0.25), 2)
    triple = ((0.5, 0.25, 0.25), 8)
    rare = ((1.0, 2.0 ** -80), 1 << 52)
    return (
        ("independent", biased, biased, biased, F(81, 256)),
        ("adaptive", half, biased, quarter, F(3, 32)),
        ("paid_stop_shape", stop, None, triple, F(1, 4)),
        ("rare_depth_two", rare, rare, rare,
         (1 - F(1, (1 << 80) + 1)) ** 2 - (1 - F(1, 1 << 52)) ** 2),
    )


def two_path_routes(nodes):
    """Candidate recursive multiplication versus separate explicit depth-two loops."""
    candidate = {}
    def walk(history, target, proposal):
        if history not in nodes:
            candidate[history] = (target, proposal)
            return
        node = nodes[history]
        for index, (p, q) in enumerate(zip(node["p"], node["q"])):
            walk(history + (index,), target * p, proposal * q)
    walk((), F(1), F(1))
    independent = {}
    root = nodes[()]
    for first, (p0, q0) in enumerate(zip(root["reference_p"], root["reference_q"])):
        child = nodes.get((first,))
        if child is None:
            independent[(first,)] = (p0, q0)
        else:
            for second, (p1, q1) in enumerate(zip(child["reference_p"], child["reference_q"])):
                independent[(first, second)] = (p0 * p1, q0 * q1)
    return candidate, independent


def ce_moments(p, q, payoff, delta):
    """gamma=log(2), integer payoffs: exponentiated CE comparison is rational."""
    moment_p = sum((mass * F(2) ** -value for mass, value in zip(p, payoff)), F(0))
    moment_q = sum((mass * F(2) ** -value for mass, value in zip(q, payoff)), F(0))
    span = max(payoff) - min(payoff)
    ratio = max(moment_p / moment_q, moment_q / moment_p)
    upper = 1 + delta * (F(2) ** span - 1)
    return ratio <= upper, {"moment_p": moment_p, "moment_q": moment_q,
                            "ratio": ratio, "ratio_upper": upper, "span": span,
                            "gamma": "log(2)", "payoff": payoff}


def run_paths(log, compile_fn, work):
    first_p = None
    for name, root_kernel, left, right, expected_tv in path_cases():
        work["path_cases"] += 1
        log.begin("path/" + name, {"kernels": (root_kernel, left, right), "expected_tv": expected_tv})
        nodes = {}
        for history, kernel in (((), root_kernel), ((0,), left), ((1,), right)):
            if kernel is None:
                continue
            probability, grid = kernel
            table = compile_call(compile_fn, probability, grid, work)
            ref_p, _, ref_counts = reference(probability, grid, work)
            nodes[history] = {
                "p": tuple(F(x, table["total_weight"]) for x in table["weights"]),
                "q": tuple(F(x, grid) for x in table["counts"]),
                "reference_p": ref_p, "reference_q": tuple(F(x, grid) for x in ref_counts),
                "alpha": domination(sum(x > 0 for x in ref_p), grid),
            }
            work["path_kernel_tables"] += 1
        candidate, independent = two_path_routes(nodes)
        histories = sorted(candidate)
        p = tuple(candidate[h][0] for h in histories)
        q = tuple(candidate[h][1] for h in histories)
        work["path_leaves"] += len(histories)
        log.check("normalized_path_laws", sum(p) == sum(q) == 1 and all(x > 0 for x in p + q),
                  {"histories": histories, "target": p, "proposal": q})
        log.check("independent_path_enumeration", candidate == independent and all(
            node["p"] == node["reference_p"] and node["q"] == node["reference_q"]
            for node in nodes.values()), {"independent": [(h, independent[h]) for h in sorted(independent)]})
        expected_histories = ((0,), (1, 0), (1, 1), (1, 2)) if left is None else (
            (0, 0), (0, 1), (1, 0), (1, 1))
        log.check("absorbed_terminal_shape", tuple(histories) == expected_histories
                  and len(histories) == 4 and max(map(len, histories)) == 2)
        child_alpha = min(nodes.get((i,), {"alpha": F(1)})["alpha"] for i in (0, 1))
        alpha = nodes[()]["alpha"] * child_alpha
        delta = tv(p, q)
        log.check("path_domination", all(b >= alpha * a for a, b in zip(p, q)),
                  {"alpha": alpha, "ratios_p_over_q": tuple(a / b for a, b in zip(p, q))})
        log.check("path_tv_domination_bound", delta == expected_tv and delta <= 1 - alpha,
                  {"tv": delta, "expected": expected_tv, "upper": 1 - alpha})
        eps0 = tv(nodes[()]["p"], nodes[()]["q"])
        eps1 = max((tv(nodes[(i,)]["p"], nodes[(i,)]["q"]) if (i,) in nodes else F(0))
                   for i in (0, 1))
        coupling = 1 - (1 - eps0) * (1 - eps1)
        log.check("conditional_tv_coupling", delta <= coupling,
                  {"local_eps": (eps0, eps1), "upper": coupling})
        payoff, fee_payoff = (0, 1, -1, 2), (-1, -2, -3, -4)
        weights = tuple(a / b for a, b in zip(p, q))
        target_mean = sum((a * g for a, g in zip(p, payoff)), F(0))
        weighted_mean = sum((b * w * g for b, w, g in zip(q, weights, payoff)), F(0))
        proposal_mean = sum((b * g for b, g in zip(q, payoff)), F(0))
        log.check("importance_mean", weighted_mean == target_mean,
                  {"target": target_mean, "weighted": weighted_mean})
        second_q = sum((b * w * w * g * g for b, w, g in zip(q, weights, payoff)), F(0))
        second_p = sum((a * g * g for a, g in zip(p, payoff)), F(0))
        log.check("importance_second_moment", second_q <= second_p / alpha,
                  {"weighted_second": second_q, "target_second": second_p, "upper": second_p / alpha})
        log.check("bounded_mean_error", abs(target_mean - proposal_mean) <= delta * 3,
                  {"difference": target_mean - proposal_mean, "span": 3})
        for label, values in (("ce_reward", payoff), ("ce_fee_payoff", fee_payoff)):
            ok, detail = ce_moments(p, q, values, delta)
            log.check(label, ok, detail)
        if first_p is None:
            first_p = p
    run_interface(log, compile_fn, work)
    log.begin("cost_scope_negative", {"same_law": first_p, "additional_fee": 1})
    before = sum((p * F(2) ** -g for p, g in zip(first_p, (0, 1, -1, 2))), F(0))
    after = sum((p * F(2) ** -(g - 1) for p, g in zip(first_p, (0, 1, -1, 2))), F(0))
    log.check("unchanged_law_does_not_remove_new_fee", after == 2 * before and after / before > 1,
              {"tv_between_same_law": F(0), "moment_ratio": after / before,
               "exact_ce_change": F(-1), "same_payoff_tv_bound_inapplicable": True})


def run_interface(log, compile_fn, work):
    """The declared 10/3/10/3 interface, with all 900 supported finite paths."""
    grid, sizes = 1 << 52, (10, 3, 10, 3)
    log.begin("path/interface_10_3_10_3", {"grid": grid, "sizes": sizes, "rare_weight": "0x1.0000000000000p-80"})
    work["path_cases"] += 1
    targets, proposals, ref_targets, ref_proposals, tables = [], [], [], [], []
    for size in sizes:
        probability = (1.0,) + (2.0 ** -80,) * (size - 1)
        table = compile_call(compile_fn, probability, grid, work)
        p, _, counts = reference(probability, grid, work)
        tables.append(table)
        targets.append(tuple(F(x, table["total_weight"]) for x in table["weights"]))
        proposals.append(tuple(F(x, grid) for x in table["counts"]))
        ref_targets.append(p)
        ref_proposals.append(tuple(F(x, grid) for x in counts))
        work["path_kernel_tables"] += 1
    log.check("interface_coordinate_laws", all(sum(p) == sum(q) == 1 and all(x > 0 for x in p + q)
              for p, q in zip(targets, proposals)), {"p": targets, "q": proposals})
    log.check("interface_reference_counts", targets == ref_targets and proposals == ref_proposals
              and all(t["counts"] == (grid - size + 1,) + (1,) * (size - 1)
                      for t, size in zip(tables, sizes)), {"counts": [t["counts"] for t in tables]})
    histories = tuple(product(*(range(size) for size in sizes)))
    p = tuple(targets[0][a] * targets[1][b] * targets[2][c] * targets[3][d]
              for a, b, c, d in histories)
    q = tuple(proposals[0][a] * proposals[1][b] * proposals[2][c] * proposals[3][d]
              for a, b, c, d in histories)
    ref_p, ref_q = (F(1),), (F(1),)
    for target, proposal in zip(ref_targets, ref_proposals):
        ref_p = tuple(a * b for a in ref_p for b in target)
        ref_q = tuple(a * b for a in ref_q for b in proposal)
    log.check("interface_independent_paths", p == ref_p and q == ref_q,
              {"histories": histories, "p": p, "q": q})
    work["path_leaves"] += len(histories)
    log.check("interface_900_supported_paths", len(histories) == 900 and sum(p) == sum(q) == 1
              and all(x > 0 for x in p + q))
    alpha = (1 - F(10, grid)) ** 2 * (1 - F(3, grid)) ** 2
    delta = tv(p, q)
    log.check("interface_domination", all(b >= alpha * a for a, b in zip(p, q)), {"alpha": alpha})
    log.check("interface_tv_26_over_Q", delta <= 1 - alpha <= F(26, grid),
              {"tv": delta, "domination_upper": 1 - alpha, "union_upper": F(26, grid)})
    log.check("old_11_over_Q_not_inherited", delta == p[0] - q[0] and delta > F(11, grid),
              {"tv": delta, "old_bound": F(11, grid), "first_path_difference": p[0] - q[0]})
    complement, eps = F(1), []
    for target, proposal in zip(targets, proposals):
        local = tv(target, proposal)
        eps.append(local)
        complement *= 1 - local
    log.check("interface_conditional_tv", delta <= 1 - complement, {"eps": eps, "upper": 1 - complement})
    payoff = (0,) + (-1,) * (len(histories) - 1)
    weighted_mean = sum((b * (a / b) * g for a, b, g in zip(p, q, payoff)), F(0))
    target_mean = sum((a * g for a, g in zip(p, payoff)), F(0))
    second = sum((a * a / b * g * g for a, b, g in zip(p, q, payoff)), F(0))
    target_second = sum((a * g * g for a, g in zip(p, payoff)), F(0))
    log.check("interface_importance_identity_and_bound",
              weighted_mean == target_mean and second <= target_second / alpha,
              {"weighted_mean": weighted_mean, "target_mean": target_mean,
               "weighted_second": second, "second_upper": target_second / alpha})
    ok, detail = ce_moments(p, q, payoff, delta)
    log.check("interface_ce_bound", ok, detail)
    cdf_ok, cdf_hex = True, []
    for table in tables:
        cumulative, count, row = 0.0, 0, []
        for mass, allocated in zip(table["mass"], table["counts"]):
            previous = cumulative
            cumulative += mass
            work["interface_float_cdf_additions"] += 1
            count += allocated
            cdf_ok &= cumulative > previous and F.from_float(cumulative) == F(count, grid)
            row.append(cumulative.hex())
        cdf_hex.append(row)
    log.check("compiled_q_float_cdf_exact_positive", cdf_ok, {"cdf_hex": cdf_hex})
