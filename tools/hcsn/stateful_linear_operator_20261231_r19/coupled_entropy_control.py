"""Bounded coupled count-potential control built from the same single-cell kernel.

The passive Brownian cells are independent. The optimal joint count law and
feedback retain cross-cell costs, current counts and physical refractory ages.
"""

import itertools
import math

import entropy_control as control
from count_potential import CountPotential, output_real, weighted_exact


FIELDS = {"id", "time", "temperature", "terminal_cost", "cells", "hit_costs", "pair_costs"}
CELL_FIELDS = {"beta", "diffusion", "reset", "refractory", "kind", "coordinate", "count"}


def finite_sum(values):
    values = list(values)
    if not all(math.isfinite(value) for value in values):
        raise ArithmeticError("nonfinite cost or mixture term")
    result = math.fsum(values)
    if not math.isfinite(result):
        raise ArithmeticError("finite sum is not representable")
    return result


def evaluate_coupled_control(case, *, max_joint_states=4096):
    if type(case) is not dict or set(case) != FIELDS:
        raise ValueError("exact coupled-control fields required")
    if type(case["id"]) is not str or not 1 <= len(case["id"]) <= 100:
        raise ValueError("bounded nonempty id required")
    if type(max_joint_states) is not int or not 1 <= max_joint_states <= 4096:
        raise ValueError("max_joint_states must be an integer in [1,4096]")
    cells = case["cells"]
    if type(cells) is not list or not 1 <= len(cells) <= 4:
        raise ValueError("one to four cells required")
    size = len(cells)
    for cell in cells:
        if type(cell) is not dict or set(cell) != CELL_FIELDS:
            raise ValueError("exact physical-cell fields required")
        if type(cell["count"]) is not int or not 0 <= cell["count"] <= 64:
            raise ValueError("existing counts must be integers in [0,64]")
    if type(case["hit_costs"]) is not list or len(case["hit_costs"]) != size:
        raise ValueError("one hit cost per cell required")
    costs = [control.core.real(value, "hit_cost") for value in case["hit_costs"]]
    pairs = case["pair_costs"]
    if type(pairs) is not list or len(pairs) > size*(size-1)//2:
        raise ValueError("bounded pair-cost list required")
    pair_values = []
    for row in pairs:
        if (type(row) is not list or len(row) != 3 or type(row[0]) is not int
                or type(row[1]) is not int or not 0 <= row[0] < row[1] < size):
            raise ValueError("pair indices must satisfy 0 <= i < j < cell count")
        pair_values.append((row[0], row[1], control.core.real(row[2], "pair_cost")))
    indices = [(i, j) for i, j, _ in pair_values]
    if indices != sorted(set(indices)):
        raise ValueError("pair indices must be unique and sorted")
    temperature = control.core.real(case["temperature"], "temperature")
    terminal = control.core.real(case["terminal_cost"], "terminal_cost")
    horizon = control.core.real(case["time"], "time")
    prior = [cell["count"] for cell in cells]
    potential = CountPotential(costs, pair_values, prior, temperature)
    cache = {}

    def evaluate(index, hit_cost):
        key = (index, hit_cost)
        if key not in cache:
            physical = {k: v for k, v in cells[index].items() if k != "count"}
            physical.update(id=case["id"]+f":cell{index}", time=horizon,
                temperature=temperature, terminal_cost=0.0, hit_cost=hit_cost)
            cache[key] = control.evaluate_control(physical, max_terms=8)
        return cache[key]

    passive_cells = [evaluate(i, 0.0) for i in range(size)]
    bounds = [row["complete_event_bound"] for row in passive_cells]
    dimensions = [number+1 for number in bounds]
    if math.prod(dimensions) > max_joint_states:
        raise ValueError("complete joint count grid exceeds the fixed budget")
    probabilities = [[row["passive"] for row in result["counts"]] for result in passive_cells]
    axes = [range(length) for length in dimensions]
    grid = list(itertools.product(*axes))
    parameter_order = [f"kappa:{i}" for i in range(size)]+[f"J:{i}:{j}" for i, j, _ in pair_values]
    parameters = costs+[value for _, _, value in pair_values]

    def features(counts):
        return list(counts)+[prior[i]*counts[j]+prior[j]*counts[i]+counts[i]*counts[j]
                             for i, j, _ in pair_values]

    def cost_delta(counts):
        return potential.delta(counts)

    feature_rows = [features(counts) for counts in grid]
    exact_cost_rows = [cost_delta(counts) for counts in grid]
    cost_rows = [output_real(value) for value in exact_cost_rows]
    ratios = [potential.ratio(value) for value in exact_cost_rows]
    span = potential.admit_span(min(exact_cost_rows), max(exact_cost_rows))
    passive = []
    for counts in grid:
        factors = [probabilities[i][n] for i, n in enumerate(counts)]
        value = math.prod(factors)
        if all(factor > 0 for factor in factors) and value <= 0:
            raise ArithmeticError("positive joint passive probability underflowed")
        passive.append(value)
    if span <= .25:
        log_psi = math.log1p(finite_sum(p*math.expm1(-r) for p, r in zip(passive, ratios)))
    else:
        shift = max(-r for p, r in zip(passive, ratios) if p > 0)
        log_psi = shift+math.log(finite_sum(p*math.exp(-r-shift) for p, r in zip(passive, ratios)))
    psi = math.exp(log_psi)
    etas = [-r-log_psi for r in ratios]
    optimal = [p*math.exp(eta) for p, eta in zip(passive, etas)]
    if any(p > 0 and q <= 0 for p, q in zip(passive, optimal)):
        raise ArithmeticError("positive optimal joint probability underflowed")
    kl = finite_sum(p*control.entropy_kernel(eta) for p, eta in zip(passive, etas))
    reverse_kl = finite_sum(q*control.entropy_kernel(-eta) for q, eta in zip(optimal, etas))
    energy, regret = temperature*kl, temperature*reverse_kl
    if any(p > 0 and r != 0 for p, r in zip(passive, ratios)) and min(kl, reverse_kl, energy, regret) <= 0:
        raise ArithmeticError("strictly positive joint entropy or energy underflowed")
    passive_means = [finite_sum(p*n[i] for p, n in zip(passive, grid)) for i in range(size)]
    means = [finite_sum(q*n[i] for q, n in zip(optimal, grid)) for i in range(size)]
    covariance = [[finite_sum(q*(n[i]-means[i])*(n[j]-means[j]) for q, n in zip(optimal, grid))
                   for j in range(size)] for i in range(size)]
    gradient = [finite_sum(q*row[j] for q, row in zip(optimal, feature_rows))
                for j in range(len(parameters))]
    hessian = [[-finite_sum(q*(row[i]-gradient[i])*(row[j]-gradient[j])
                for q, row in zip(optimal, feature_rows))/temperature
                for j in range(len(parameters))] for i in range(len(parameters))]
    components, time_ratios = [], []
    conditional_components = 0
    for index in range(size):
        others = [j for j in range(size) if j != index]
        rows = []
        for values in itertools.product(*(axes[j] for j in others)):
            configuration = [0]*size
            for j, value in zip(others, values):
                configuration[j] = value
            passive_other = math.prod(probabilities[j][configuration[j]] for j in others)
            if passive_other == 0:
                continue
            effective_cost = output_real(potential.effective_hit(index, configuration))
            child = evaluate(index, effective_cost)
            weight = math.exp(math.log(passive_other)-potential.ratio(cost_delta(configuration))
                              +child["log_psi"]-log_psi)
            if not math.isfinite(weight) or weight <= 0:
                raise ArithmeticError("positive conditional weight is not representable")
            active = cells[index]["kind"] == "active"
            rows.append((weight, child["psi_T"]/child["psi"],
                child["psi_x"]/child["psi"] if active else 0.0,
                child["psi_xx"]/child["psi"] if active else 0.0))
        conditional_components += len(rows)
        mass = finite_sum(row[0] for row in rows)
        if abs(mass-1) > 2e-10:
            raise ArithmeticError("conditional mixture mass failed the fixed gate")
        rt, rx, rxx = [finite_sum(row[0]*row[j] for row in rows) for j in (1, 2, 3)]
        time_ratios.append(rt)
        active = cells[index]["kind"] == "active"
        diffusion = float(cells[index]["diffusion"])
        vx, vxx, vz = -temperature*rx, -temperature*(rxx-rx*rx), -temperature*rt
        components.append(dict(kind=cells[index]["kind"], prior_count=prior[index],
            psi_x=psi*rx if active else None, psi_xx=psi*rxx if active else None,
            psi_z=None if active else psi*rt, V_x=vx if active else None,
            V_xx=vxx if active else None, V_z=None if active else vz,
            u_star=2*diffusion*rx if active else 0.0,
            Z=math.sqrt(2*diffusion)*vx if active else 0.0,
            conditional_weight_sum=mass, conditional_components=len(rows)))
    rt = finite_sum(time_ratios)
    psi_T, value_T = psi*rt, -temperature*rt
    linear_terms, hjb_terms = [psi_T], [value_T]
    for i, row in enumerate(components):
        if row["kind"] == "active":
            beta, diffusion = float(cells[i]["beta"]), float(cells[i]["diffusion"])
            linear_terms += [beta*row["psi_x"], -diffusion*row["psi_xx"]]
            hjb_terms += [beta*row["V_x"], -diffusion*row["V_xx"],
                          diffusion/temperature*row["V_x"]**2]
        else:
            linear_terms.append(-row["psi_z"])
            hjb_terms.append(-row["V_z"])
    value = terminal-temperature*log_psi
    baseline = terminal+weighted_exact(exact_cost_rows, passive)
    objective = terminal+weighted_exact(exact_cost_rows, optimal)+energy
    result = dict(id=case["id"], complete_event_bounds=bounds,
        joint=[dict(counts=list(n), passive=p, optimal=q, cost=c)
               for n, p, q, c in zip(grid, passive, optimal, cost_rows)],
        psi=psi, log_psi=log_psi, value=value, baseline=baseline,
        kl=kl, energy_cost=energy, objective=objective, passive_regret=regret,
        passive_means=passive_means, optimal_means=means, optimal_covariance=covariance,
        cells=components, psi_T=psi_T, V_T=value_T,
        linear_residual=finite_sum(linear_terms), hjb_residual=finite_sum(hjb_terms),
        cost_parameter_order=parameter_order, cost_gradient=gradient, cost_hessian=hessian,
        counters=dict(control_evaluations=len(cache), joint_rows=len(grid),
            exact_joint_cost_rows=len(exact_cost_rows),
            positive_joint_rows=sum(p > 0 for p in passive),
            conditional_components=conditional_components,
            cdf_queries=sum(row["counters"]["cdf_queries"] for row in cache.values()),
            survival_queries=sum(row["counters"]["survival_queries"] for row in cache.values()),
            derivative_terms=sum(row["counters"]["derivative_terms"] for row in cache.values()),
            time_steps=0, sampled_paths=0, policy_iterations=0, dense_solves=0))

    def finite_tree(item):
        if isinstance(item, float):
            return math.isfinite(item)
        if isinstance(item, dict):
            return all(finite_tree(value) for value in item.values())
        if isinstance(item, list):
            return all(finite_tree(value) for value in item)
        return True

    if not finite_tree(result) or min(kl, reverse_kl, energy, regret) < 0:
        raise ArithmeticError("coupled output or entropy is invalid")
    if abs(math.fsum(passive)-1) > 2e-10 or abs(math.fsum(optimal)-1) > 2e-10:
        raise ArithmeticError("complete joint probability mass failed the fixed gate")
    return result
