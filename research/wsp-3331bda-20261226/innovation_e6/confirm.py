"""One-word local readout patches on a fresh panel, planned by online blocks."""
from __future__ import annotations
import gzip
from concurrent.futures import ProcessPoolExecutor
from edits import (MODEL, BASE, CTX, HERE, NONE, FAIL, LABELS, MARGIN, F, Counter,
                   np, time, action, next_state, tree, codec, context, worlds,
                   json, sha256)
from plans import replay, comparable
import evaluate as ev
from scipy.stats import beta

PUBLIC = gzip.compress(codec.canonical(MODEL), mtime=0)
assert 'nominal_raw' not in codec.decode(PUBLIC)
MODES = ('suffix', 'scalar', 'decoder')
SEED = 53419987271
CONFIRM = '0e56b60e2d8b9bac5339ee57f702389321261390c5af6e8e879f794670e3fe28'


def scalar(p, s, target):
    pred = BASE.predict(p, s)
    if action(p, s, pred) == target:
        return None
    q = pred['q']
    legal = CTX.legal(p, s)
    assert target in (1, 2) and legal[target]
    other = max(q[a] for a in range(6) if a != target and legal[a])
    delta = np.zeros((3,49))
    delta[target-1,48] = other+MARGIN-q[target]
    after, receipt = codec.apply(PUBLIC, delta, F(5,8))
    try:
        if receipt['changed_saved_coordinates'] != 1:
            raise ValueError('word count')
        saved = CTX.deploy['NumpyPolicy'](codec.decode(after))
        new = saved.predict(p, s)
        if action(p, s, new) != target:
            raise ValueError('post-round action')
        assert all(new['q'][a] == q[a] for a in range(6) if a != target)
        assert F(receipt['actual_norm_squared']) <= F(25,64)
        return target, receipt['edited']['sha256'], receipt['actual_norm_squared']
    finally:
        assert codec.restore(after, PUBLIC, receipt) == PUBLIC


def next_block(p, state, mode, audit, counts):
    """Return a terminal or the next action block. No future event is supplied."""
    assert mode in MODES
    s = state
    block = []
    while True:
        a = action(p, s, BASE.predict(p, s))
        if a in LABELS:
            return (a,)
        assert a in (1,2,3)
        block.append(a)
        if CTX.due_request(p,s,a) is not None:
            break
        s = next_state(p,s,a,NONE)
    original = tuple(block)
    if mode == 'suffix' or original[-2:] not in ((1,2),(2,1)):
        return original
    i = state['tick']+len(block)-2
    if p['read_delay'][i:i+2] != [2,1]:
        return original
    old = i + int(block[-1] == 2)
    alt = i + int(block[-1] == 1)
    if p['read_price'][alt] >= p['read_price'][old]:
        return original
    prefix = [(x,NONE) for x in block[:-2]]
    t, _ = replay(p, state, prefix)
    if not CTX.legal(p,t)[2]:
        return original
    earlier, later = block[-1], block[-2]
    for e in (FAIL,0,1):
        u, fee = replay(p,t,[(later,NONE),(earlier,e)])
        v, fee2 = replay(p,t,[(earlier,NONE),(later,e)])
        assert comparable(u) == comparable(v) and fee2 < fee
        assert BASE.predict(p,u) == BASE.predict(p,v)
    if mode == 'scalar':
        counts['opportunities'] += 1
        try:
            staged = [scalar(p,t,earlier)]
            staged.append(scalar(p,next_state(p,t,earlier,NONE),later))
        except ValueError:
            counts['fallback'] += 1
            return original
        assert staged[0] is not None
        counts['earlier' if alt < old else 'later'] += 1
        for record in staged:
            if record:
                audit.append(record)
                counts['patches'] += 1
    return original[:-2]+(earlier,later)


def stream_tree(p, mode):
    start = time.process_time()
    plans, counts, audit = {}, Counter(), []
    def walk(s, path, observed):
        block = next_block(p, s, mode, audit, counts)
        if block[0] in LABELS:
            assert len(block) == 1 and observed not in plans
            plans[observed] = (path,block[0])
            return
        unchanged = tuple((x,NONE) for x in block[:-1])
        pre, _ = replay(p, s, unchanged)
        a = block[-1]
        due = CTX.due_request(p,pre,a)
        assert due is not None
        for e in (FAIL,0,1):
            walk(next_state(p,pre,a,e),path+unchanged+((a,e),),observed+((due,e),))
    walk(CTX.initial(p), (), ())
    return plans, audit, counts, time.process_time()-start


def generate(p):
    variants, cpu = {}, {}
    for mode in MODES:
        variants[mode], patches, c, cpu[mode] = stream_tree(p,mode)
        if mode == 'scalar':
            records, counts = patches, c
    frozen = [[(obs, trace) for obs,trace in sorted(v.items())] for v in variants.values()]
    rows, gain, seen = [], [], set()
    for path,s,label,_ in tree(p):
        obs = tuple((i+1,e) for i,(_,e) in enumerate(path) if e != NONE)
        assert obs not in seen
        seen.add(obs)
        ref = path[:obs[-1][0]] if obs else ()
        assert variants['suffix'][obs] == (ref,label)
        fields = [(label,len(path)+1,replay(p,CTX.initial(p),path)[1])]
        for mode in MODES:
            trace, chosen = variants[mode][obs]
            assert chosen == label and len(trace) == len(ref)
            _, paid = replay(p,CTX.initial(p),trace)
            fields.append((chosen,len(trace)+1,paid))
        assert fields[0][2] >= fields[1][2] >= fields[2][2] >= fields[3][2]
        gain.append(fields[1][2]-fields[2][2])
        rows.append((path, tuple(fields)))
    assert all(set(v) == seen for v in variants.values())
    counts['at_least_003_on_every_branch'] = int(min(gain) >= F(3,100))
    counts['any_gain'] = int(max(gain) > 0)
    counts['paths'] = len(rows)
    counts['decoder_mismatch'] = int(variants['scalar'] != variants['decoder'])
    max_norm_sq = max((F(r[2]) for r in records), default=F(0))
    return p, rows, ev.digest([p,frozen,records]), counts, cpu, max_norm_sq


def calculate(scored):
    out = {}
    for name in ev.LAWS:
        by_law = [row[name] for row in scored]
        aggregate = {}
        for j, arm in enumerate(('e6',*MODES)):
            dists = [ev.distribution(case,j) for case in by_law]
            if arm == 'suffix':
                ref = dists
            if j > 1:
                assert all(all(ev.compare(x,y)) for x,y in zip(ref,dists,strict=True))
            aggregate[arm] = ev.aggregate(dists)
        out[name] = {arm:dict(metrics={k:float(y) for k,y in v.items()},
                              vs_suffix=ev.verdict(v,aggregate['suffix']))
                     for arm,v in aggregate.items()}
    return out


def main():
    sources = {file:sha256((HERE/file).read_bytes()).hexdigest()
               for file in ('confirm.py','CONFIRM.md','edits.py','plans.py','evaluate.py')}
    assert sources['CONFIRM.md'] == CONFIRM
    n = 2048
    rows = worlds.sample(SEED,n,'confirm')
    old = [w for seed,count in ((249552884,512),(ev.TRAIN,512),(ev.TEST,2048))
           for w in worlds.sample(seed,count,'previous')]
    assert len(set(map(ev.signature, rows+old))) == len(rows)+len(old)
    with ProcessPoolExecutor(3) as pool:
        plans = list(pool.map(generate,rows,chunksize=8))
    seal = ev.digest([sources, [x[2] for x in plans]])
    counts = sum((x[3] for x in plans),Counter())
    cpu = {m:sum(x[4][m] for x in plans) for m in MODES}
    k = counts['at_least_003_on_every_branch']
    lower = float(beta.ppf(.05,k,n-k+1)) if k else 0.
    with ProcessPoolExecutor(3, initializer=ev.load_law) as pool:
        results = calculate(list(pool.map(ev.score,plans,chunksize=12)))
    print(json.dumps(dict(sources=sources, seed=SEED, n=n, seal=seal,
                          base=codec.pin(PUBLIC), counts=dict(counts), cpu_s=cpu,
                          max_norm=float(np.sqrt(float(max(x[5] for x in plans)))),
                          cp_lower95=lower, J_lower95=.03*lower,
                          results=results, adopted=False),indent=2,sort_keys=True))


if __name__ == '__main__':
    main()
