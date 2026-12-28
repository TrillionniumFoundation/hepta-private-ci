"""Fee-augmented fixed-eta risk DP and binary PMF; exact rational semantics."""
from collections import defaultdict
from fractions import Fraction as F

LAMBDA = F(5)
COST = F(1, 100)


def bounded(value):
    assert abs(value.numerator).bit_length() <= 16384
    assert value.denominator.bit_length() <= 16384
    return value


def terms(fee, eta, multiplier=LAMBDA):
    assert 0 <= fee <= 2 and -1 <= eta <= 3 and 0 <= multiplier <= 5
    hm, h0, hp = (max(fee+z-eta, F(0)) for z in (-1, 0, 1))
    scale = 1+multiplier*(hp-hm)/2
    rho = multiplier*((hm+hp)/2-h0)
    shift = rho/scale
    baseline = -fee-multiplier*h0
    assert 1 <= scale <= 6 and 0 <= shift <= F(5, 7)
    return scale, shift, baseline


def augment(law, states, counts):
    fees = [set() for _ in states]
    fees[0].add(F(0))
    entries = 1
    bad_edges = 0
    maximum_edge_residual = F(0)
    for i in range(law['n']):
        for action in (1, 2, 3):
            if not law['masks'][i][action]:
                continue
            for probability, child, edge_fee in law['edges'][i][action]:
                assert child > i and states[child]['tick'] == states[i]['tick']+1
                epsilon = edge_fee-(F(states[child]['charges'])-F(states[i]['charges']))
                bad_edges += epsilon != 0
                maximum_edge_residual = max(maximum_edge_residual, abs(epsilon))
                for fee in fees[i]:
                    next_fee = bounded(fee+edge_fee)
                    assert 0 <= next_fee <= 2
                    if next_fee not in fees[child]:
                        fees[child].add(next_fee)
                        entries += 1
                        assert entries <= 32768
                    counts['formal_fee_edge_visits'] += 1
    assert all(fees), 'original full graph has a structurally unreachable state'
    keys = [(i, fee) for i, values in enumerate(fees) for fee in sorted(values)]
    index = {key:i for i,key in enumerate(keys)}
    assert len(keys) == entries and keys[0] == (0, F(0))
    counts['augmented_states'] += entries
    assert counts['augmented_states'] <= 524288
    rows = rebind(law, keys, index)
    return dict(keys=keys, index=index, edges=rows,
        audit=dict(physical_states=law['n'], augmented_states=entries,
            physical_states_with_multiple_fees=sum(len(x)>1 for x in fees),
            maximum_fees_per_state=max(map(len, fees)),
            fee_word_edges_with_nonzero_charge_residual=bad_edges,
            maximum_edge_charge_residual=str(maximum_edge_residual),
            augmented_fee_different_from_saved_charges=sum(fee != F(states[i]['charges']) for i,fee in keys),
            maximum_canonical_fee=str(max(fee for _,fee in keys))))


def rebind(law, keys, index):
    rows = []
    for n, (i, fee) in enumerate(keys):
        edges = [None]*6
        for action in (1, 2, 3):
            if law['masks'][i][action]:
                edges[action] = [(p,index[(j,fee+cost)],cost)
                                 for p,j,cost in law['edges'][i][action]]
                assert all(child > n for _,child,_ in edges[action])
        rows.append(edges)
    return rows


def teacher(law, posterior, augmented, eta, counts):
    """V includes the current and all future calls; target uses E[V_next]."""
    keys, edges = augmented['keys'], augmented['edges']
    values = [F(0)]*len(keys)
    targets = [None]*len(keys)
    actions = bytearray(len(keys))
    for n in range(len(keys)-1, -1, -1):
        i, fee = keys[n]
        scale, shift, baseline = terms(fee, eta)
        p = posterior[i]
        assert 0 <= p <= 1
        plus = 1-fee-LAMBDA*max(fee-1-eta, F(0))
        minus = -1-fee-LAMBDA*max(fee+1-eta, F(0))
        row = [baseline-COST, None, None, None,
               (1-p)*plus+p*minus-COST, p*plus+(1-p)*minus-COST]
        target = [None]*3
        for action in (1, 2, 3):
            if law['masks'][i][action]:
                expected = bounded(sum((probability*values[child]
                    for probability,child,_ in edges[n][action]), F(0)))
                assert -24 <= expected <= 1
                row[action] = expected-COST
                target[action-1] = bounded((expected-baseline)/scale)
                counts['teacher_continuation_values'] += 1
        selected = 0
        for action in range(1, 6):
            if law['masks'][i][action] and row[action] > row[selected]:
                selected = action
        assert law['masks'][i][selected]
        assert (row[4]-row[0])/scale == -(2*p-1)-shift
        assert (row[5]-row[0])/scale == +(2*p-1)-shift
        values[n], actions[n], targets[n] = bounded(row[selected]), selected, target
        counts['teacher_Bellman_states'] += 1
    counts['teacher_DPs'] += 1
    return bytes(actions), targets, values[0]


def policy_pmf(law, posterior, augmented, actions, counts):
    keys = augmented['keys']
    edges = rebind(law, keys, augmented['index'])
    assert len(actions) == len(keys)
    occupancy = [F(0)]*len(keys)
    occupancy[0] = F(1)
    payoff = defaultdict(F)
    calls = fees = completion = F(0)
    for n, ((i,fee), action) in enumerate(zip(keys,actions)):
        assert law['masks'][i][action]
        mass = occupancy[n]
        if not mass:
            continue
        calls = bounded(calls+mass)
        if action == 0:
            payoff[-fee] = bounded(payoff[-fee]+mass)
        elif action in (4,5):
            correct = posterior[i] if action == 5 else 1-posterior[i]
            payoff[1-fee] = bounded(payoff[1-fee]+mass*correct)
            payoff[-1-fee] = bounded(payoff[-1-fee]+mass*(1-correct))
            completion += mass
        else:
            for probability, child, cost in edges[n][action]:
                occupancy[child] = bounded(occupancy[child]+mass*probability)
                fees = bounded(fees+mass*probability*cost)
                counts['PMF_selected_edges'] += 1
        counts['PMF_positive_states'] += 1
    payoff = {r:p for r,p in payoff.items() if p}
    assert sum(payoff.values(), F(0)) == 1 and 1 <= calls <= 7
    assert all(-3 <= r <= 1 for r in payoff)
    mean = bounded(sum((r*p for r,p in payoff.items()), F(0)))
    counts['complete_binary_PMFs'] += 1
    return dict(payoff=payoff, mean=mean, calls=calls, fees=fees, completion=completion)


def support_value(pmf, eta):
    hinge = bounded(sum((p*max(-r-eta,F(0)) for r,p in pmf['payoff'].items()), F(0)))
    return bounded(pmf['mean']-LAMBDA*hinge-COST*pmf['calls'])

