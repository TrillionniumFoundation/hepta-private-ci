"""Post hoc: check capacity and actual decisions on every structural fee conflict."""
from collections import defaultdict, Counter
from shared import (json, np, F, HERE, BASE, CTX, OWN, E6, tests, codec, pins, context,
                    risk, feature, proxy, policy_rows, READOUT, GATES, digest)
from evaluate import load
from global_audit import build


def choices(p, state, cost, truth, eta, weights, actors):
    mass, bank, public = BASE.represent(p,state)
    h = np.r_[np.tanh(BASE.network['w1'] @ np.r_[public,mass,bank] + BASE.network['b1']),1.]
    q = BASE.predict(p,state)['q']
    mask = CTX.legal(p,state)
    pick = lambda v: int(np.argmax(np.where(mask,v,-np.inf)))
    a, terminal = pick(q), (4 if q[4] >= q[5] else 5)
    assert a != 0
    supports = dict(gate_possible={a}, readout_possible={terminal, *(k for k in (1,2,3) if mask[k])})
    pred = {k:a for k in (*GATES,'analytic','bank','law_gate','e6')}
    if a in (4,5):
        if q[a] <= 5/7:
            supports['gate_possible'].add(0)
        for name in GATES:
            z = feature(proxy(p,state) if name=='proxy50' else cost,eta)
            y = weights[name] @ (h if name == 'h49' else np.r_[h,z])
            pred[name] = a if q[a] > np.clip(y,0.,5/7) else 0
        shift = risk.terms(cost,eta)[1]
        pred['analytic'] = a if q[a] > float(shift) else 0
        for name,prob in [('bank',F(bank[7])),('law_gate',truth)]:
            margin = 2*prob-1 if a==5 else 1-2*prob
            pred[name] = a if margin > shift else 0
    for label in READOUT:
        vec = np.array(actors[label].predict(p,state)['q'])
        if label in ('q150', 'q150_adam'):
            vec[1:4] += weights[label][:,49]*feature(cost,eta)
        pred[label] = pick(vec)
    return h, supports, pred


def analyze_group(p, g, eta, params, actors):
    rows, _, _ = policy_rows(g,eta,False)
    mandatory, _, _ = policy_rows(g,eta,True)
    winners = lambda r: {a for a,v in r.items() if v==max(r.values())}
    for mode, ref in [('full',rows),('must_submit',mandatory)]:
        for group in g.groups:
            options = [winners(ref[n]) for n in group]
            if set.intersection(*options):
                continue
            stage = 'terminal' if g.tick[group[0]]==6 else 'earlier'
            knots, gate, readout = defaultdict(list), [], []
            outputs = defaultdict(list)
            first = None
            for n, good in zip(group, options):
                i, fee = g.aug['keys'][n]
                # Stored state charge and formal edge sum can differ in their
                # last bit. The entire w1 charge column is zero in every actor.
                s = json.loads(g.key[n])
                s['charges'] = float(fee)
                h, support, pred = choices(p,s,fee,g.p[i],eta,params,actors)
                if first is not None:
                    assert np.array_equal(h,first)
                first = h
                knots[feature(fee,eta)].append(good)
                gate.append(bool(support['gate_possible'] & good))
                readout.append(bool(support['readout_possible'] & good))
                for label,a in pred.items():
                    outputs[label].append(a in good)
            collapsed = any(not set.intersection(*v) for v in knots.values())
            hits = {k:int(all(v)) for k,v in outputs.items()}
            assert hits['e6']==hits['h49']==hits['proxy50']==hits['q147']==hits['q147_adam']==0
            if collapsed:
                assert not any(hits[k] for k in ('q150','q150_adam','fee50','fee50_adam'))
            yield mode, stage, dict(conflicts=1, hinge_collisions=int(collapsed),
                gate_possible=int(all(gate)), readout_possible=int(all(readout)), **hits)


def run():
    eta, weights, actors = load()
    source = json.loads((HERE/'global.json').read_text())
    panels = {}
    for panel, cases in tests().items():
        cases = cases[:32]
        assert digest(cases) == source['first32'][panel]
        panels[panel] = {}
        for label, law in [('learned',OWN),
                           ('independent',context.load_independent(codec.decode(E6)['nominal_raw'],31))]:
            counts = {mode:dict(terminal=Counter(),earlier=Counter()) for mode in ('full','must_submit')}
            for p in cases:
                g = build(p,law)
                for mode,stage,row in analyze_group(p,g,eta,weights,actors):
                    counts[mode][stage].update(row)
            for mode in counts:
                expected = source['panels'][panel][label][mode]['thresholds']['train']['conflicting_groups']
                assert sum(t['conflicts'] for t in counts[mode].values()) == expected
            panels[panel][label] = counts
    return dict(source=pins('global.json','resolution.py','trained.json'), panels=panels,
                eta=str(eta), post_hoc=True)


if __name__ == '__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
