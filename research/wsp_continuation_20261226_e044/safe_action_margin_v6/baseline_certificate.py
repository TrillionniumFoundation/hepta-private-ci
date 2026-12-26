"""Exact finite-law baseline improvement contract; no model or optimizer imports.

World format: keys[(physical_id, exact_fee)], masks[physical][action],
edges[augmented][action] -> (probability, augmented_child, edge_fee), posterior,
baseline[augmented]. Physical actions: STOP=0, WAIT=1, READ=2, REPAIR=3,
SUBMIT_0=4, SUBMIT_1=5. Every action is one inclusive call.
"""
from collections import defaultdict
from fractions import Fraction as F

TAIL = F(1, 20)
RISK = F(1, 4)
COST = F(1, 100)
HINGE = RISK / TAIL


def terminal_atoms(fee, posterior, action):
    assert F(0) <= posterior <= F(1)
    if action == 0:
        return ((-fee, F(1)),)
    assert action in (4, 5)
    correct = posterior if action == 5 else 1-posterior
    return ((1-fee, correct), (-1-fee, 1-correct))


def utility(reward, eta):
    return reward - HINGE * max(-reward-eta, F(0))


def validate_world(world):
    keys = world['keys']
    assert keys and keys[0] == (0, F(0))
    assert len(keys) == len(world['edges']) == len(world['baseline'])
    assert len(set(keys)) == len(keys)
    assert len(world['masks']) == len(world['posterior'])
    for n, (physical, fee) in enumerate(keys):
        assert isinstance(fee, F)
        mask = world['masks'][physical]
        assert len(mask) == 6 and mask[world['baseline'][n]]
        assert isinstance(world['posterior'][physical], F)
        for action in (1, 2, 3):
            row = world['edges'][n][action]
            if not mask[action]:
                assert row is None
                continue
            assert row and sum((p for p, _, _ in row), F(0)) == 1
            for probability, child, edge_fee in row:
                assert isinstance(probability, F) and probability >= 0
                assert isinstance(edge_fee, F) and child > n
                assert keys[child][1] == fee+edge_fee


def distribution(world, actions):
    """Candidate occupancy and complete payoff PMF, retaining zero occupancy."""
    assert len(actions) == len(world['keys'])
    occupation = [F(0)] * len(actions)
    occupation[0] = F(1)
    payoff = defaultdict(F)
    calls = F(0)
    for n, ((physical, fee), action) in enumerate(zip(world['keys'], actions)):
        assert world['masks'][physical][action]
        mass = occupation[n]
        calls += mass
        if action in (0, 4, 5):
            for reward, probability in terminal_atoms(fee, world['posterior'][physical], action):
                payoff[reward] += mass*probability
        else:
            for probability, child, _ in world['edges'][n][action]:
                occupation[child] += mass*probability
    payoff = dict(sorted((r, p) for r, p in payoff.items() if p))
    assert sum(payoff.values(), F(0)) == 1
    assert all(p >= 0 for p in payoff.values())
    return {'payoff': payoff, 'calls': calls, 'occupancy': occupation}


def pool(distributions, weights=None):
    assert distributions
    if weights is None:
        weights = [F(1, len(distributions))] * len(distributions)
    assert len(weights) == len(distributions)
    assert all(isinstance(w, F) and w >= 0 for w in weights)
    assert sum(weights, F(0)) == 1
    payoff = defaultdict(F)
    calls = F(0)
    for distribution, weight in zip(distributions, weights):
        calls += weight * distribution['calls']
        for reward, probability in distribution['payoff'].items():
            payoff[reward] += weight*probability
    return {'payoff': dict(sorted((r,p) for r,p in payoff.items() if p)), 'calls': calls}


def eta_optimizer(payoff):
    """Smallest loss atom whose CDF reaches 1-tail, with exact atom handling."""
    assert payoff and sum(payoff.values(), F(0)) == 1
    cumulative = F(0)
    for reward in sorted(payoff, reverse=True):
        cumulative += payoff[reward]
        if cumulative >= 1-TAIL:
            return -reward
    raise AssertionError('incomplete PMF')


def metrics(distribution, eta=None):
    payoff = distribution['payoff']
    optimal_eta = eta_optimizer(payoff)
    mean = sum((r*p for r,p in payoff.items()), F(0))
    hinge = sum((p*max(-r-optimal_eta,F(0)) for r,p in payoff.items()), F(0))
    cvar = optimal_eta+hinge/TAIL
    if eta is None:
        eta = optimal_eta
    support = sum((p*utility(r,eta) for r,p in payoff.items()), F(0))-COST*distribution['calls']-RISK*eta
    j = mean-RISK*cvar-COST*distribution['calls']
    assert j >= support
    return dict(mean=mean, cvar=cvar, calls=distribution['calls'], J=j,
                eta=eta, optimal_eta=optimal_eta, support=support, eta_gap=j-support)


def baseline_values(world, eta):
    """Q follows the baseline after its first action, not an optimal teacher."""
    size = len(world['keys'])
    values, rows = [F(0)]*size, [None]*size
    for n in range(size-1, -1, -1):
        physical, fee = world['keys'][n]
        row = [None]*6
        for action, legal in enumerate(world['masks'][physical]):
            if not legal:
                continue
            if action in (0, 4, 5):
                row[action] = sum((probability*utility(reward,eta) for reward, probability
                    in terminal_atoms(fee, world['posterior'][physical], action)), F(0))-COST
            else:
                row[action] = sum((probability*values[child] for probability, child, _
                    in world['edges'][n][action]), F(0))-COST
        values[n] = row[world['baseline'][n]]
        rows[n] = row
    advantage = [[None if q is None else q-values[n] for q in row] for n,row in enumerate(rows)]
    assert all(row[world['baseline'][n]] == 0 for n,row in enumerate(advantage))
    return {'values': values, 'Q': rows, 'advantage': advantage, 'eta': eta}


def certify(worlds, actions, baselines, weights=None, require_all_states=False):
    """Recompute actual candidate PMFs and the exact support-difference identity.

    Caller supplies actions from its actual Actor. This function proves no
    model/Actor identity; it never turns planning scores into actual actions.
    """
    assert len(worlds) == len(actions) == len(baselines) and worlds
    if weights is None:
        weights = [F(1,len(worlds))]*len(worlds)
    assert len(weights) == len(worlds) and sum(weights,F(0)) == 1
    assert all(isinstance(w,F) and w>=0 for w in weights)
    base_distributions = [distribution(w,w['baseline']) for w in worlds]
    base_pool = pool(base_distributions,weights)
    eta = eta_optimizer(base_pool['payoff'])
    assert all(v['eta']==eta for v in baselines), 'must use pooled baseline eta'
    base_metrics = metrics(base_pool,eta)
    assert base_metrics['eta_gap']==0
    candidate_distributions = [distribution(w,a) for w,a in zip(worlds,actions)]
    candidate_metrics = metrics(pool(candidate_distributions,weights),eta)
    total_gain = F(0)
    unsafe_all, unsafe_reachable = [], []
    for wi,(world, chosen, baseline, candidate, old) in enumerate(zip(
            worlds,actions,baselines,candidate_distributions,base_distributions)):
        old_value = metrics(old,eta)['support']+RISK*eta
        assert old_value == baseline['values'][0]
        gain = F(0)
        for n,(action,mass) in enumerate(zip(chosen,candidate['occupancy'])):
            advantage = baseline['advantage'][n][action]
            assert advantage is not None
            gain += mass*advantage
            if advantage < 0:
                unsafe_all.append((wi,n,action,str(advantage)))
                if mass:
                    unsafe_reachable.append((wi,n,action,str(advantage),str(mass)))
        assert gain == metrics(candidate,eta)['support']-metrics(old,eta)['support']
        total_gain += weights[wi]*gain
    assert total_gain == candidate_metrics['support']-base_metrics['support']
    actual_gain = candidate_metrics['J']-base_metrics['J']
    assert actual_gain-total_gain == candidate_metrics['eta_gap']
    safe = not (unsafe_all if require_all_states else unsafe_reachable)
    if safe:
        assert total_gain >= 0 and actual_gain >= total_gain
    return dict(eta=eta,baseline=base_metrics,candidate=candidate_metrics,
                support_gain=total_gain,actual_J_gain=actual_gain,
                candidate_eta_gap=candidate_metrics['eta_gap'],
                unsafe_all=unsafe_all,unsafe_reachable=unsafe_reachable,
                safe=safe,strict_support_improvement=safe and total_gain>0,
                certificate_scope='fixed finite mixed worlds, fixed law, supplied actual actions')
