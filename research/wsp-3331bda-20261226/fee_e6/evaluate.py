"""Closed-loop evaluation. The independent environment is read after all plans are sealed."""
from shared import (HERE, BASE, CTX, OWN, E6, MODEL, SEEDS, READOUT, GATES, TERMINAL, children,
                    feature, proxy, risk, F, defaultdict, Counter, codec, digest, pins, context,
                    json, np, worlds, tests, tail_atom)
from scipy.sparse import csr_matrix
from hashlib import sha256

BRANCHES = ('e6','suffix','all_paths',*GATES,'analytic','bank','fee50_suffix','analytic_suffix',
            *READOUT,'q150_drop','fee50_drop')
FIELDS = ('mean','pooled_CVaR95','calls','J','F_eta')
COMPARE = [('fee50','e6'),('fee50','h49'),('fee50','proxy50'),('fee50','fee50_adam'),
           ('fee50','fee50_drop'),('analytic','e6'),('bank','e6'),('fee50_suffix','suffix'),
           ('analytic_suffix','suffix'),('suffix','e6'),('all_paths','e6'),('q150','q147'),
           ('q150','q150_adam'),('q150','e6'),('q150','q150_drop')]


def load():
    checkpoint = json.loads((HERE/'trained.json').read_text())
    assert checkpoint['source'] == pins('train.py') and checkpoint['base'] == codec.pin(E6)
    assert digest(checkpoint['params']) == checkpoint['parameter_hash']
    weights = {k:np.array(x) for k,x in checkpoint['params'].items()}
    actors = {}
    for label in READOUT:
        raw, receipt = codec.apply(E6,weights[label][:,:49],F(5,8))
        assert receipt['edited']['sha256'] == checkpoint['stats'][label]['saved_digest']
        assert codec.restore(raw,E6,receipt) == E6
        data = codec.decode(raw)
        data.pop('nominal_raw')
        actors[label] = CTX.deploy['NumpyPolicy'](data)
    return F(checkpoint['eta']), weights, actors


def plan(p, eta, weights, actors):
    original, readout, suffix, aliases = {}, {}, {}, {}
    def base(s):
        key = context.canonical(s)
        if key in original:
            return original[key]
        mass, bank, pub = BASE.represent(p,s)
        h = np.tanh(BASE.network['w1'] @ np.r_[pub,mass,bank] + BASE.network['b1'])
        out = BASE.network['w2'] @ h + BASE.network['b2']
        q = BASE.predict(p,s)['q']
        assert np.array_equal(q[1:4],out[:3])
        a = int(np.argmax(np.where(CTX.legal(p,s),q,-np.inf)))
        assert a != 0
        original[key] = a, q[a], np.r_[h,1.], float(bank[7])
        return original[key]

    def expand(s):
        key = context.canonical(s)
        if key in suffix:
            return suffix[key]
        a, *_ = base(s)
        if a in TERMINAL:
            suffix[key] = (s,{a})
        else:
            children_data = [expand(k) for k in children(p,s,a)]
            targets = set.union(*(row[1] for row in children_data))
            frozen = children_data[0][0] if len(children_data)==1 else None
            suffix[key] = frozen, targets
        return suffix[key]

    def pick(s, fee, name):
        key = context.canonical(s)
        if name in READOUT or name == 'q150_drop':
            label = 'q150' if name == 'q150_drop' else name
            if (key,label) not in readout:
                q = np.array(actors[label].predict(p,s)['q'])
                assert BASE.predict(p,s)['q'][4:] == list(q[4:])
                readout[key,label] = q
            q = readout[key,label].copy()
            if name in ('q150','q150_adam'):
                q[1:4] += weights[name][:,49]*feature(fee,eta)
            a = int(np.argmax(np.where(CTX.legal(p,s),q,-np.inf)))
            assert a != 0
            return a
        terminal, targets = expand(s)
        if name == 'all_paths' and len(targets)==1:
            return next(iter(targets))
        future = name in ('suffix','analytic_suffix','fee50_suffix') and terminal is not None
        a, score, h, b = base(terminal if future else s)
        if a not in TERMINAL or name in ('suffix','all_paths','e6'):
            return a
        if name in ('analytic','analytic_suffix','bank'):
            shift = float(risk.terms(fee,eta)[1])
            if name == 'bank':
                score = 2*b-1 if a==5 else 1-2*b
        else:
            row = 'fee50' if name in ('fee50_suffix','fee50_drop') else name
            if row != 'h49':
                raw = proxy(p,s) if row == 'proxy50' else fee
                h = np.r_[h, 0. if name=='fee50_drop' else feature(raw,eta)]
            shift = float(np.clip(weights[row] @ h,0.,5/7))
        return a if score > shift else 0

    plans = {}
    for name in BRANCHES:
        table, blind = {}, {}
        def visit(s, fee):
            assert abs(float(fee)-s['charges']) < 1e-12
            key = context.canonical(s)
            erased = context.canonical({**s,'charges':0})
            assert key not in table and erased not in blind
            a = pick(s,fee,name)
            table[key] = blind[erased] = a
            if a not in TERMINAL:
                for child in children(p,s,a):
                    visit(child,fee+F(child['charges']-s['charges']))
        visit(CTX.initial(p),F(0))
        plans[name] = table
    return plans


def score(p, plans, law, train_eta):
    evaluator = CTX.Oracle(p,law,MODEL['confusion'])
    cache, posterior = {}, {}

    def transitions(s, key, a):
        if (key,a) in cache:
            return cache[key,a]
        cs = children(p,s,a)
        weights = [F(1)]
        if len(cs)==3:
            t = s['tick']
            obs = evaluator.belief(s) @ evaluator.transitions[t] @ evaluator.emissions[t]
            f = p['failure_probability']
            prob = [F(f),*(F(float((1-f)*x)) for x in obs)]
            assert abs(float(sum(prob))-1) < 1e-11
            weights = [x/sum(prob) for x in prob]
        cache[key,a] = [(child,w,F(child['charges']-s['charges']))
                        for child,w in zip(cs,weights,strict=True) if w]
        return cache[key,a]

    def evaluate(table):
        ret = defaultdict(F)
        extras = defaultdict(F)
        def walk(s, w, fee):
            key = context.canonical(s)
            a = table[key]
            assert CTX.legal(p,s)[a]
            extras['calls'] += w
            if a not in TERMINAL:
                for child,prob,cost in transitions(s,key,a):
                    walk(child,w*prob,fee+cost)
                return
            extras['fees'] += w*fee
            if feature(fee,train_eta) > 0:
                extras['cost_active'] += w
            if a == 0:
                ret[-fee] += w
                extras['abstain'] += w
                return
            if key not in posterior:
                posterior[key] = F(evaluator.posterior(s))
            correct = posterior[key] if a==5 else 1-posterior[key]
            ret[1-fee] += w*correct
            ret[-1-fee] += w*(1-correct)
            extras['submit'] += w
            extras['wrong'] += w*(1-correct)
        walk(CTX.initial(p),F(1),F(0))
        assert sum(ret.values()) == 1 and extras['submit'] + extras['abstain'] == 1
        mean = sum(r*w for r,w in ret.items())
        assert mean == extras['submit']-2*extras['wrong']-extras['fees']
        for key in ('wrong','cost_active'):
            extras[key] += F(0)
        return dict(payoff=dict(ret),mean=mean,**extras)
    rows = {k:evaluate(table) for k,table in plans.items()}
    for label in ('e6','suffix','all_paths',*READOUT,'q150_drop'):
        assert rows[label]['submit'] == 1
    for k in (*GATES,'analytic','bank','fee50_drop','fee50_suffix','analytic_suffix'):
        parent = rows['suffix' if k.endswith('_suffix') else 'e6']
        assert all(parent[x] == rows[k][x] for x in ('calls','fees','cost_active'))
        assert rows[k]['wrong'] <= parent['wrong']
    return rows


def resamples(rows, draws, J):
    reward = sorted({r for row in rows for r in row['payoff']})
    idx = {r:i for i,r in enumerate(reward)}
    values, columns, pointer = [], [], [0]
    for x in rows:
        for v, q in x['payoff'].items():
            values.append(float(q)); columns.append(idx[v])
        pointer.append(len(values))
    M = csr_matrix((values,columns,pointer),shape=(len(rows),len(reward)))
    r = np.array(reward,dtype=float)
    calls = np.array([float(x['calls']) for x in rows])
    def target(w):
        mass = (M.T @ w.T).T
        take = np.minimum(mass,np.maximum(0.,.05-(mass.cumsum(1)-mass)))
        return mass @ r + 5*(take @ r) - (w @ calls)/100
    assert abs(target(np.full((1,len(rows)),1/len(rows)))[0] - J) < 1e-11
    return np.concatenate([target(w) for w in np.array_split(draws,32)])


def aggregate(records, eta, draws):
    scores, boot = {}, {}
    for k in BRANCHES:
        group = [r[k] for r in records]
        weighted = worlds.pool(group,eta)
        var = tail_atom(group)
        score0 = {field:float(weighted[field]) for field in FIELDS}
        for field in ('fees','submit','abstain','wrong','cost_active'):
            score0[field] = float(sum(x[field] for x in group)/len(group))
        score0.update(eta=float(var), error_given_submit=(score0['wrong']/score0['submit']
                      if score0['submit'] else None),
                      worlds_mean_down=sum(row[k]['mean']+F(1,10**12) < row['e6']['mean'] for row in records),
                      worlds_abstaining=sum(bool(x['abstain']) for x in group))
        if k in ('suffix','all_paths'):
            assert score0['worlds_mean_down']==0
        scores[k] = score0
        if any(k in pair for pair in COMPARE):
            boot[k] = resamples(group,draws,score0['J'])
    deltas = {a+'-'+b:dict(delta=scores[a]['J']-scores[b]['J'],
              paired_95=np.quantile(boot[a]-boot[b],[.025,.975]).tolist()) for a,b in COMPARE}
    return dict(metrics=scores, comparisons=deltas)


def main():
    eta, coefs, actors = load()
    panels = tests()
    plans, seal, results = {}, {}, {}
    for k, cases in panels.items():
        plans[k] = [plan(p,eta,coefs,actors) for p in cases]
        seal[k] = {name:digest([row[name] for row in plans[k]]) for name in BRANCHES}
    # All public-world decisions now sealed. No evaluation-side parameter is used in plan().
    nominal = context.load_independent(codec.decode(E6)['nominal_raw'],31)
    for k,cases in panels.items():
        n = len(cases)
        draws = np.random.default_rng(SEEDS['bootstrap']).multinomial(n,[1/n]*n,size=2048)/n
        results[k] = dict(worlds=digest(cases),first32=digest(cases[:32]), n=n, plans=seal[k])
        for law_name, law in [('learned',OWN),('independent',nominal)]:
            records = [score(p,table,law,eta) for p,table in zip(cases,plans[k],strict=True)]
            results[k][law_name] = aggregate(records,eta,draws)
        assert seal[k] == {name:digest([row[name] for row in plans[k]]) for name in BRANCHES}
    print(json.dumps(dict(sources=pins('trained.json','evaluate.py'), eta=str(eta), seeds=SEEDS,
                          panels=results, adopted=False, bootstrap=2048),sort_keys=True,
                     separators=(',',':'),allow_nan=False))


if __name__ == '__main__':
    main()
