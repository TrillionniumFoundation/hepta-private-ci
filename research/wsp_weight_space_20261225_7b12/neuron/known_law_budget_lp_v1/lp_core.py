"""Rational sparse occupation coefficients for one already stored finite law.

Preparation source: this file does not solve, replay a policy, or import a
model. A numerical solver may propose dual words; original rational data
determines the certified bound. Input/protocol binding belongs to the caller.
"""
from fractions import Fraction as F

ALPHA, GAMMA, LAMBDA, COST = F(19, 20), F(1, 4), F(5), F(1, 100)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def exact(value):
    need(type(value) is F, 'EXACT_FRACTION_REQUIRED')
    return value


def bitcheck(value, cap=65536):
    exact(value)
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= cap,
         'FRACTION_BIT_LIMIT')
    return value


def construct(nodes, deadline=6):
    need(type(deadline) is int and 0 <= deadline <= 6, 'DEADLINE')
    need(0 < len(nodes) <= 396, 'NODE_COUNT')
    variables, columns, terminals, means = [], [], [], []
    potential = tuple(F(deadline + 1 - n['tick']) for n in nodes)
    edges_seen = 0
    for state, node in enumerate(nodes):
        tick = node['tick']
        need(type(tick) is int and 0 <= tick <= deadline, 'TICK')
        fee, positive = exact(node['fee']), exact(node['positive'])
        need(0 <= fee <= 2 and 0 <= positive <= 1, 'FEE_OR_BELIEF')
        legal = tuple(node['legal'])
        need(all(type(a) is int for a in legal), 'ACTION_TYPE')
        need(legal == tuple(sorted(set(legal))) and {0, 4, 5} <= set(legal), 'LEGAL_ORDER')
        need(set(legal) <= set(range(6)), 'ACTION_RANGE')
        need(set(node['edges']) == set(legal) - {0, 4, 5}, 'ACTION_CLOSURE')
        if tick == deadline:
            need(not node['edges'], 'CONTINUATION_AFTER_DEADLINE')
        for action in legal:
            col = {state: F(1)}
            if action == 0:
                pmf = ((-fee, F(1)),)
            elif action in (4, 5):
                win = 1 - positive if action == 4 else positive
                pmf = ((1 - fee, win), (-1 - fee, 1 - win))
            else:
                branches = tuple(node['edges'][action])
                need(branches, 'EMPTY_CONTINUATION')
                need(sum((exact(p) for p, _ in branches), F()) == 1, 'CHANCE_ROW_SUM')
                for probability, child in branches:
                    need(probability >= 0 and type(child) is int and 0 <= child < len(nodes),
                         'CHANCE_EDGE')
                    need(nodes[child]['tick'] > tick, 'NOT_ACYCLIC_IN_TICK')
                    col[child] = col.get(child, F()) - probability
                    edges_seen += 1
                pmf = ()
            variables.append((state, action))
            columns.append(tuple((i, bitcheck(v)) for i, v in sorted(col.items()) if v))
            terminals.append(pmf)
            means.append(bitcheck(sum((r * p for r, p in pmf), F())))
    nu = (F(1),) + (F(),) * (len(nodes) - 1)
    need(nodes[0]['tick'] == 0, 'ROOT_TICK')
    potential_columns = tuple(bitcheck(sum((v * potential[i] for i, v in col), F()))
                              for col in columns)
    need(all(v >= 1 for v in potential_columns), 'MASS_BOUND_POTENTIAL')
    mass_bound = sum((a * b for a, b in zip(nu, potential)), F())
    need(mass_bound == deadline + 1, 'ROOT_MASS_BOUND')
    return {'variables': tuple(variables), 'columns': tuple(columns), 'nu': nu,
            'terminals': tuple(terminals), 'means': tuple(means),
            'flow_potential': potential, 'potential_columns': potential_columns,
            'occupancy_mass_bound': mass_bound, 'declared_edges': edges_seen,
            'loss_atoms': tuple(sorted({-r for pmf in terminals for r, _ in pmf}))}


def at_eta(graph, eta, budgets):
    exact(eta)
    for name in ('mean', 'risk', 'calls'):
        exact(budgets[name])
    hs = tuple(bitcheck(sum((p * max(-r - eta, F()) for r, p in pmf), F()))
               for pmf in graph['terminals'])
    m = graph['means']
    return {'columns': graph['columns'], 'nu': graph['nu'],
            'A': (tuple(-v for v in m), (F(1),) * len(m), hs),
            'b': (-budgets['mean'], budgets['calls'], (1 - ALPHA) * (budgets['risk'] - eta)),
            'c': tuple(bitcheck(v - LAMBDA * h - COST) for v, h in zip(m, hs)),
            'eta': eta, 'occupancy_mass_bound': graph['occupancy_mass_bound'],
            'potential_columns': graph['potential_columns']}


def dual_upper_sparse(problem, free, nonnegative):
    """Original qualified residual formula, with sparse flow representation.

Requires construct/at_eta on the pinned input. It does not recover a policy.
"""
    need(len(free) == len(problem['nu']) and len(nonnegative) == 3, 'DUAL_SHAPE')
    for value in free:
        bitcheck(value)
    for value in nonnegative:
        need(bitcheck(value) >= 0, 'NEGATIVE_INEQUALITY_DUAL')
    residual, flow_terms, budget_terms = [], 0, 0
    for j, (column, objective) in enumerate(zip(problem['columns'], problem['c'])):
        subtotal = F()
        for i, coefficient in column:
            subtotal = bitcheck(subtotal + coefficient * free[i]);flow_terms += 1
        for row, multiplier in zip(problem['A'], nonnegative):
            if row[j] and multiplier:
                subtotal = bitcheck(subtotal + row[j] * multiplier);budget_terms += 1
        residual.append(bitcheck(objective - subtotal))
    need(len(residual) == len(problem['c']), 'RESIDUAL_COVERAGE')
    maximum = max([F()] + residual)
    raw = F()
    for coefficient, multiplier in zip(problem['nu'], free):
        if coefficient and multiplier:
            raw = bitcheck(raw + coefficient * multiplier)
    for coefficient, multiplier in zip(problem['b'], nonnegative):
        raw = bitcheck(raw + coefficient * multiplier)
    raw = bitcheck(raw - GAMMA * problem['eta'])
    corrected = bitcheck(raw + problem['occupancy_mass_bound'] * maximum)
    need(all(maximum * p >= r for p, r in zip(problem['potential_columns'], residual)),
         'REPAIRED_DUAL_SLACK')
    return {'upper': corrected, 'uncorrected': raw, 'max_positive_residual': maximum,
            'raw_dual_feasible': maximum == 0,
            'constraint_residuals_checked': len(residual),
            'nonzero_flow_multiply_adds': flow_terms,
            'nonzero_budget_multiply_adds': budget_terms,
            'budget_constraints_scanned': 3 * len(residual),
            'all_saved_original_coefficients_checked': True}
