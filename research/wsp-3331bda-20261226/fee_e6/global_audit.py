"""Off-policy aliases, reachability and a common pooled eta certificate."""
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
from shared import (HERE, F, CTX, BASE, OWN, MODEL, E6, codec, context, tests, graph,
                    attached, policy_rows, json, digest, pins, np, Counter, defaultdict, r,
                    risk, worlds, tail_atom, o)
import sys


def occupancy(g, actions):
    mass = defaultdict(F, {0:F(1)})
    for n, a in enumerate(actions):
        if n not in mass or a not in (1,2,3):
            continue
        for p, j, cost in g.aug['edges'][n][a]:
            if p:
                mass[j] += mass[n]*p
    assert sum(v for n,v in mass.items() if actions[n] in (0,4,5)) == 1
    return mass


def build(p, law):
    states, data, post, aug = graph(p,law)
    g = attached(states,data,post,aug)
    policy = []
    for s in states:
        scores = BASE.predict(p,s)['q']
        policy.append(int(np.argmax(np.where(CTX.legal(p,s), scores, -np.inf))))
    g.baseline = bytes(policy[i] for i,c in aug['keys'])
    assert set(g.baseline) <= {1,2,3,4,5}
    fee_hidden = [context.canonical({**s,'charges':0}) for s in states]
    g.key = [fee_hidden[i] for i,c in aug['keys']]
    g.active = {0}
    groups = defaultdict(list)
    for n, (i,c) in enumerate(aug['keys']):
        if n not in g.active:
            continue
        groups[g.key[n]].append(n)
        for a in (1,2,3):
            for w, j, _ in aug['edges'][n][a] or []:
                if w:
                    g.active.add(j)
    # Ignore sub-picounit differences between sums of binary64 edge fees.
    g.groups = [v for v in groups.values() if len(v)>1 and
                max(aug['keys'][j][1] for j in v)-min(aug['keys'][j][1] for j in v)>F(1,10**12)]
    g.erased = {n for group in g.groups for n in group}
    g.original = occupancy(g,g.baseline)
    return g


def check_replay(g, actions, mass):
    # No learned weights: lookup with the same non-charge public information.
    lookup = {g.key[n]:actions[n] for n in mass}
    assert len(lookup) == len(mass)
    restored = bytes(lookup.get(k,4) for k in g.key)
    assert occupancy(g, restored) == mass
    assert all(restored[n] == actions[n] for n in mass)
    return len(lookup)


def erase(g, eta, mandatory):
    """Ignore sunk cost at one node, then include every actual future edge fee."""
    @lru_cache(None)
    def compute(n, offset):
        i, fee = g.aug['keys'][n]
        c = fee-offset
        assert c>=0
        u = lambda x: x - 5*max(-x-eta, F(0))
        high, low, p = u(1-c), u(-1-c), g.p[i]
        q = {4:(1-p)*high+p*low, 5:p*high+(1-p)*low}
        if not mandatory:
            q[0] = u(-c)
        for a in (1,2,3):
            edges = g.aug['edges'][n][a]
            if edges:
                q[a] = sum(w*(max(compute(j,offset).values())-F(1,100))
                           for w,j,cost in edges if w)
        return q
    return lambda n: compute(n,g.aug['keys'][n][1])


def analyze_at(panel, eta, mandatory, witness_actions=None):
    total = defaultdict(int)
    weights = defaultdict(F)
    for ix,g in enumerate(panel):
        rows, policy, value = policy_rows(g,eta,mandatory)
        reached = occupancy(g,policy)
        if witness_actions is not None:
            assert witness_actions[ix] == policy
            assert value == risk.support_value(g.score(policy),eta)-eta/4
        count = 0
        conflicts = set()
        for group in g.groups:
            winners = [set(k for k,v in rows[n].items() if v == max(rows[n].values())) for n in group]
            if not set.intersection(*winners):
                count += 1
                conflicts.update(group)
        total['conflicting_groups'] += count
        total['worlds_with_conflict'] += int(count>0)
        zero = erase(g, eta, mandatory) if witness_actions is not None else None
        for tag, act, mass in [('e6',g.baseline,g.original),('optimal',policy,reached)]:
            total[tag+'_visible_replay_nodes'] += check_replay(g,act,mass)
            total[tag+'_conflict_nodes'] += len(set(mass)&conflicts)
            total[tag+'_alias_nodes'] += len(set(mass)&g.erased)
            weights[tag+'_expected_conflict_visits'] += sum(mass[n] for n in set(mass)&conflicts)
            if zero:
                for n,w in mass.items():
                    a = policy[n]
                    q = zero(n)
                    without = min(q,key=lambda k:(-q[k],k))
                    loss = rows[n][a] - rows[n][without]
                    assert loss >= 0
                    changed = int(loss>F(1,10**12))
                    total[tag+'_zero_cost_suboptimal_nodes'] += changed
                    weights[tag+'_expected_zero_cost_errors'] += w*changed
                    weights[tag+'_sum_conditional_regret'] += w*loss
    return dict(eta=str(eta), **total, **{k:float(v/len(panel)) for k,v in weights.items()})



def refine(panel, mandatory, lower, cells):
    """Refine broad objective-optimal cells to say more about eta itself."""
    env = o.Envelope(panel, mandatory)
    stack, surviving = list(cells), []
    split = 0
    while stack:
        lo, hi, bound = stack.pop()
        if F(bound, env.denom) < lower:
            continue
        if hi-lo <= 10000 or split >= 4096:
            surviving.append((lo,hi))
            continue
        mid = (lo+hi)//2
        split += 1
        stack.extend((l,h,env.upper(l,h)) for l,h in ((lo,mid),(mid,hi)))
    assert surviving
    return dict(extra_splits=split, cells=len(surviving),
                outer=[min(x[0] for x in surviving)/o.S, max(x[1] for x in surviving)/o.S])


def receding_policy(g,eta,mandatory):
    """Replan after every event as if past fees had not been paid."""
    zero = erase(g,eta,mandatory)
    actions = bytearray([4]*len(g.tick))
    pending = {0}
    for n in range(len(g.tick)):
        if n not in pending:
            continue
        q = zero(n)
        a = actions[n] = min(q,key=lambda k:(-q[k],k))
        if a in (1,2,3):
            pending.update(j for w,j,c in g.aug['edges'][n][a] if w)
    mass = occupancy(g, actions)
    assert set(mass) == pending
    check_replay(g,actions,mass)
    return bytes(actions)


def erase_experiment(panel,eta,mandatory,acts):
    altered = [receding_policy(g,eta,mandatory) for g in panel]
    original = [g.score(a) for g,a in zip(panel,acts)]
    counter = [g.score(a) for g,a in zip(panel,altered)]
    def metrics(rows):
        pool = worlds.pool(rows,eta)
        return dict(submit=float(sum(row['completion'] for row in rows)/len(rows)),
                    **{k:float(pool[k]) for k in ('J','mean','pooled_CVaR95','calls','F_eta')})
    for a,b in zip(original,counter):
        assert risk.support_value(a,eta) >= risk.support_value(b,eta)
    return dict(witness=metrics(original), receding=metrics(counter),
                worlds_changed=sum(any(a[n]!=b[n] for n in occupancy(g,a))
                                   for g,a,b in zip(panel,acts,altered)))

def audit_block(args):
    name, public, train_eta = args
    results = {}
    for lawname, law in [('learned',OWN),('independent',context.load_independent(
            codec.decode(E6)['nominal_raw'],31))]:
        panel = [build(p,law) for p in public]
        outcome = results[lawname] = dict(augmented=sum(len(g.tick) for g in panel),
            reachable=sum(len(g.active) for g in panel), alias_groups=sum(len(g.groups) for g in panel),
            aliased_nodes=sum(len(g.erased) for g in panel),
            e6_realized_eta=str(tail_atom([g.score(g.baseline) for g in panel])))
        for mode, mandatory in [('full',False),('must_submit',True)]:
            cert, acts, eta = r.upper_certificate(panel,mandatory)
            threshold = dict(witness=eta, below=eta-F(1,100), above=eta+F(1,100),
                             train=train_eta, fixed=F(1))
            # Keep compact intervals rather than signing any model files.
            cells = cert.pop('cells')
            cert['cell_digest'] = digest(cells)
            cert['left'], cert['right'] = cells[0][0], cells[-1][1]
            lower = F(cert['j_lower_trillionths'], 10**12)
            live = [(l,h) for l,h,b in cells if F(b,cert['bound_denominator']) >= lower]
            assert live
            cert['eta_global_outer'] = [min(x[0] for x in live)/o.S,max(x[1] for x in live)/o.S]
            items = {label:analyze_at(panel,t,mandatory,acts if label=='witness' else None)
                     for label,t in threshold.items()}
            cert['eta_refined'] = refine(panel,mandatory,lower,cells)
            outcome[mode] = dict(certificate=cert, thresholds=items,
                    erase_experiment=erase_experiment(panel,eta,mandatory,acts))
    return name, results


def main():
    assert not sys.argv[1:]
    fitted = json.loads((HERE/'trained.json').read_text())
    assert fitted['source'] == pins('train.py')
    train_eta = F(fitted['eta'])
    samples = tests()
    args = [(k,p[:32],train_eta) for k,p in samples.items()]
    with ProcessPoolExecutor(2) as pool:
        blocks = dict(pool.map(audit_block,args))
    print(json.dumps(dict(source=pins('global_audit.py'), training_eta=str(train_eta),
        first32={k:digest(p[:32]) for k,p in samples.items()}, panels=blocks, privileged=True),
        indent=2,sort_keys=True,allow_nan=False))


if __name__ == '__main__':
    main()
