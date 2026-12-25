"""Independent raw-menu reference: no Oracle/safe/viable/solve imports or calls."""
from fractions import Fraction as F
from itertools import product


def evaluate_assignment(profile, assignment):
    root = profile.nodes[profile.root]
    zero = tuple(F(0) for _ in root.budget)
    pending = [(root.key, F(1), F(0), zero, ())]
    leaves, used = [], set()
    while pending:
        key, weight, net, paid, history = pending.pop()
        node = profile.nodes[key]
        if node.remaining < 0 or any(x < 0 for x in node.budget):
            return dict(feasible=False, reason='negative remaining resource', failed_node=key)
        if node.committed:
            if node.mask != 3 or node.actions:
                return dict(feasible=False, reason='unsettled terminal', failed_node=key)
            # A committed payload is frozen until the same root-relative deadline.
            value = net+profile.beta**root.remaining*node.payoff
            leaves.append(dict(probability=weight, value=value, charges=paid, path=history))
            continue
        name = assignment.get(key)
        chosen = [a for a in node.actions if a.name == name]
        if len(chosen) != 1:
            return dict(feasible=False, reason='raw empty or invalid menu', failed_node=key)
        action = chosen[0]
        if action.stop and node.mask != 3:
            return dict(feasible=False, reason='STOP before complete', failed_node=key)
        used.add(key)
        for outcome in action.outcomes:
            if outcome.probability <= 0:
                continue
            if outcome.duration > node.remaining:
                return dict(feasible=False, reason='duration overrun', failed_node=key)
            if any(cost > available for cost, available in zip(outcome.charge, node.budget)):
                return dict(feasible=False, reason='positive receipt overspend', failed_node=key)
            child = profile.nodes[outcome.child]
            assert child.remaining == node.remaining-outcome.duration
            assert child.budget == tuple(b-c for b, c in zip(node.budget, outcome.charge))
            assert child.committed == action.stop
            pending.append((child.key, weight*outcome.probability,
                net+profile.beta**(root.remaining-node.remaining)*outcome.flow,
                tuple(x+y for x, y in zip(paid, outcome.charge)),
                history+((key, name, outcome.receipt),)))
    assert sum((x['probability'] for x in leaves), F(0)) == 1
    value = sum((x['probability']*x['value'] for x in leaves), F(0))
    return dict(feasible=True, value=value, policy=tuple(sorted((k, assignment[k]) for k in used)),
                leaves=leaves, expected_charge=tuple(sum((x['probability']*x['charges'][i]
                    for x in leaves), F(0)) for i in range(len(zero))))


def enumerate_all(profile):
    nodes = sorted((n for n in profile.nodes.values() if not n.committed), key=lambda n: n.key)
    # None is only the single empty-menu sentinel; reaching it rejects the policy.
    # No completion/safety pruning: even unreachable and unaffordable choices enter.
    menus = [tuple(a.name for a in n.actions) or (None,) for n in nodes]
    count = 1
    for menu in menus:
        count *= len(menu)
    assert count <= 65536, 'predeclared finite reference budget'
    records, best, best_rows = [], None, []
    for ordinal, choices in enumerate(product(*menus)):
        assignment = dict(zip((n.key for n in nodes), choices))
        row = evaluate_assignment(profile, assignment)
        row.update(ordinal=ordinal, assignment=tuple(sorted(assignment.items())))
        records.append(row)
        if row['feasible']:
            if best is None or row['value'] > best:
                best, best_rows = row['value'], [ordinal]
            elif row['value'] == best:
                best_rows.append(ordinal)
    assert len(records) == count
    policies = tuple(sorted({records[i]['policy'] for i in best_rows}))
    return dict(value=best, raw_assignments=count,
                feasible_assignments=sum(r['feasible'] for r in records),
                maximizing_assignment_ordinals=tuple(best_rows), maximizing_reachable_policies=policies,
                records=records,
                scope='all raw public-history assignments, including off-path choices; no DP safety filter')
