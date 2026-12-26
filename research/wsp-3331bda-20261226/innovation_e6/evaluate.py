"""Independent evaluation starts only after both full panels have been sealed."""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from edits import (HERE, MODEL, OWN, CTX, BASE, Counter, ARMS, LOG_FIELDS, example,
                   fit, worlds, codec, context, sha256, leaf, F, np, json, time)
from plans import plan, initialize
from experiment import E6, LAWS

TRAIN = 53419987261
TEST = 53419987262
BOOT = 53419987263
PROTOCOL = '5ce5373faa5e28b7c40d2b4deb267be1a546c52b25317582e0f070f636dcbe17'


def digest(value):
    return sha256(context.canonical(value).encode()).hexdigest()


def stress(p):
    return dict(p, failure_probability=.4, latency_price=.03, repair_price=.1,
                read_price=[v*1.5 for v in p['read_price']], read_delay=[2]*6)


def signature(p):
    return digest({k: p[k] for k in worlds.DOMAIN})


def load_law():
    global SECOND
    SECOND = context.load_independent(codec.decode(E6)['nominal_raw'], 31)


def score(data):
    p, rows, *_ = data
    out = {}
    for name, env in zip(LAWS, (OWN, SECOND), strict=True):
        oracle = CTX.Oracle(p, env, MODEL['confusion'])
        scored = []
        for path, record in rows:
            s, fee, prob, target = leaf(p, path, oracle)
            assert fee == record[0][2]
            if name == LAWS[0]:
                pred = BASE.predict(p, s)
                assert abs(float(target)-pred['bank'][7]) < 2.e-13
            if prob:
                scored.append((record, prob, target, path))
        assert sum(r[1] for r in scored) == 1
        out[name] = scored
    return out


def add(xs):
    """Pairwise rational sum limits intermediate denominator work."""
    xs = list(xs)
    while len(xs) > 1:
        xs = [xs[i]+xs[i+1] for i in range(0, len(xs)-1, 2)] + (xs[-1:] if len(xs)%2 else [])
    return xs[0] if xs else F(0)


def distribution(rows, k):
    cdf = defaultdict(F)
    avg = count = correct = F(0)
    for record, prob, posterior, _ in rows:
        label, n, fee = record[k]
        assert label in (4, 5) and 1 <= n <= 7
        success = posterior if label == 5 else 1-posterior
        cdf[1-fee] += prob*success
        cdf[-1-fee] += prob*(1-success)
        count += n*prob
        avg += prob*(2*success-1-fee)
        correct += prob*success
    assert sum(cdf.values()) == 1
    return dict(cdf), avg, count, correct


def compare(base, other):
    if base == other:
        return True, True, True, True
    x, mu, calls, _ = base
    y, m, n, _ = other
    mass = gap = F(0)
    fosd = stoploss = True
    prev = None
    for value in sorted(x.keys() | y.keys()):
        if prev is not None:
            gap += (value-prev)*mass
            stoploss &= gap <= 0
        mass += y.get(value, 0)-x.get(value, 0)
        fosd &= mass <= 0
        prev = value
    assert mass == 0 and gap == mu-m
    return m >= mu, n <= calls, stoploss, fosd


def aggregate(dists):
    n = len(dists)
    mu, count, hit = (add(d[k] for d in dists)/n for k in (1, 2, 3))
    tail = defaultdict(list)
    for dist, *_ in dists:
        for r, m in dist.items():
            tail[r].append(m)
    remain = F(n, 20)
    terms = []
    for r in sorted(tail):
        p = add(tail[r])
        if p >= remain:
            terms.append(-r*remain)
            remain = 0
            break
        terms.append(-r*p)
        remain -= p
    assert remain == 0
    cvar = add(terms)*20/n
    return dict(mean=mu, CVaR95=cvar, calls=count, J=mu-cvar/4-count/100, accuracy=hit)


def bootstrap(dists, resamples, truth):
    """Recompute pooled discrete tail on each paired world resample."""
    atoms = sorted({r for d in dists for r in d[0]})
    index = {r: j for j, r in enumerate(atoms)}
    mass = np.zeros((len(dists), len(atoms)))
    score = np.zeros(len(dists))
    for i, (d, avg, calls, _) in enumerate(dists):
        for r, m in d.items():
            mass[i, index[r]] = float(m)
        score[i] = float(avg-calls/100)
    values = np.asarray(atoms, dtype=float)
    def measure(w):
        cum = np.cumsum(w@mass, axis=1)
        np.minimum(cum, .05, out=cum)
        return w@score + 5*(cum[:,:-1]@(values[:-1]-values[1:])+.05*values[-1])
    assert abs(float(truth['J'])-measure(np.full((1, len(dists)), 1/len(dists)))[0]) < 1.e-11
    return np.concatenate([measure(w) for w in np.array_split(resamples, 8)])


def verdict(x, ref):
    better = x['mean'] >= ref['mean'] and x['calls'] <= ref['calls'] and x['CVaR95'] <= ref['CVaR95']
    delta = {k: float(x[k]-ref[k]) for k in x}
    return dict(delta=delta, verdict='pass' if better and x['J'] > ref['J']
                else 'tie' if all(x[k] == ref[k] for k in LOG_FIELDS) else 'fail')


def diagnose(all_rows, boot):
    refs = ('e6', 'suffix')
    ix = {name: ARMS.index(name) for name in ARMS}
    metrics, baseline, draws = {}, {}, {}
    output = {}
    for name in ARMS:
        j = ix[name]
        dist = [distribution(rows, j) for rows in all_rows]
        if name in refs:
            baseline[name] = dist
        x = metrics[name] = aggregate(dist)
        report = output[name] = dict(metrics={k: float(v) for k,v in x.items()})
        for ref in refs:
            if ref not in baseline:
                continue
            counter = Counter()
            witness = None
            worst = F(0)
            for i, (a, b) in enumerate(zip(baseline[ref], dist, strict=True)):
                mu, n, stoploss, fosd = compare(a, b)
                counter['mean_drop'] += int(not mu)
                counter['mean_gain'] += int(b[1] > a[1])
                counter['calls_up'] += int(not n)
                counter['stoploss_fail'] += int(not stoploss)
                counter['cdf_fail'] += int(not fosd)
                counter['strong_fail'] += int(not (mu and n and stoploss))
                worst = min(worst, b[1]-a[1])
                if not mu and witness is None:
                    witness = dict(world=i, delta_mean=float(b[1]-a[1]))
                    for record, prob, posterior, path in all_rows[i]:
                        old, new = record[ix[ref]][0], record[j][0]
                        if old != new:
                            gain = (2*posterior-1)*(new-old)
                            if gain < 0:
                                witness.update(path=path, exposure=float(prob),
                                               posterior=float(posterior), old=old, new=new,
                                               delta_conditional_net=float(2*gain+record[ix[ref]][2]-record[j][2]))
                                break
            report['vs_'+ref] = dict(verdict(x, metrics[ref]), world_counts=dict(counter),
                                      worst_mean=float(worst), first_loss=witness)
        if name in ('suffix', 'schedule', 'consensus', 'direct', 'adam'):
            draws[name] = bootstrap(dist, boot, x)
        if name in ('suffix', 'full_subtree', 'schedule_raw', 'schedule', 'schedule_decode'):
            assert report['vs_e6']['world_counts']['cdf_fail'] == 0
            if name != 'schedule_raw':
                assert report['vs_suffix']['world_counts']['cdf_fail'] == 0
    for a,b in [('schedule','suffix'), ('consensus','suffix'), ('direct','adam')]:
        output[a]['boot_J_vs_'+b] = np.quantile(draws[a]-draws[b], [.025,.975]).tolist()
    return output


def analysis(data):
    scores, which, repeats = data
    rows = [record[which] for record in scores]
    n = len(rows)
    rng = np.random.default_rng(BOOT)
    weights = rng.multinomial(n, np.full(n, 1/n), size=repeats)/n
    return diagnose(rows, weights)


def run(smoke=False, workers=3):
    start = time.perf_counter()
    sources = {name: sha256((HERE/name).read_bytes()).hexdigest() for name in
               ('PROTOCOL.md', 'edits.py', 'plans.py', 'evaluate.py')}
    assert sources['PROTOCOL.md'] == PROTOCOL
    fit_seed, n_fit, test_seed, n_test, repeats = ((82211511, 24, 82211512, 48, 128)
        if smoke else (TRAIN, 512, TEST, 2048, 2048))
    train = worlds.sample(fit_seed, n_fit, 'innovation_train')
    test = worlds.sample(test_seed, n_test, 'innovation_iid')
    panels = {'iid': test, 'stress': list(map(stress, test))}
    pilot = worlds.sample(249552884, 512, 'pilot')
    seen = [signature(p) for group in (pilot, train, *panels.values()) for p in group]
    assert len(seen) == len(set(seen))
    with ProcessPoolExecutor(workers) as pool:
        examples = list(pool.map(example, train, chunksize=12))
    edits, info = fit(examples)
    plan_sets = {}
    with ProcessPoolExecutor(workers, initializer=initialize, initargs=(edits,)) as pool:
        for group, sample in panels.items():
            plan_sets[group] = list(pool.map(plan, sample, chunksize=12))
    digests = {group: digest([r[2] for r in rows]) for group, rows in plan_sets.items()}
    lock = digest([sources, ARMS, digests, {k: info[k]['receipt'] for k in edits}])
    print('Sealed', lock, file=__import__('sys').stderr, flush=True)
    panels_out = {}
    for group, recs in plan_sets.items():
        counts = sum((r[3] for r in recs), Counter())
        if group == 'stress':
            assert counts['cheaper_pairs'] == 0
        panels_out[group] = dict(plan_sha256=digests[group], counts=dict(counts),
                                 plan_cpu_s=sum(r[4] for r in recs))
    with ProcessPoolExecutor(workers, initializer=load_law) as pool:
        for group, recs in plan_sets.items():
            scored = list(pool.map(score, recs, chunksize=16))
            tasks = [(scored, law, repeats) for law in LAWS]
            for law, result in zip(LAWS, pool.map(analysis, tasks), strict=True):
                panels_out[group][law] = result
    return dict(smoke=smoke, workers=workers, train=[fit_seed, n_fit],
                test=[test_seed, n_test], boot=[BOOT, repeats],
                archive=codec.pin(E6), sources=sources, fit=info, seal=lock,
                panels=panels_out, wall_s=time.perf_counter()-start, adopted=False)


if __name__ == '__main__':
    arg = argparse.ArgumentParser()
    arg.add_argument('--smoke', action='store_true')
    arg.add_argument('--workers', type=int, default=3)
    args = arg.parse_args()
    print(json.dumps(run(args.smoke, args.workers), sort_keys=True, indent=2, allow_nan=False))
