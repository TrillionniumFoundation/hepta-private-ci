"""Frozen five-step joint-risk diagnostic for three archived stem sizes. No dispatch."""
import argparse
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np

from tools.hcsn.roi_guard_20261228.model import read, update, select, need
from tools.hcsn.roi_guard_20261228.paired import joint
from tools.hcsn.roi_guard_20261228.tree import cost_index, draw

DERIVATION = '70ac266fab72f6dc3f9a83e88a2349f952a53649dce16f85824737e2b9a262eb'
PLAN = 'a8fca623e98819447ca7adb3e731d6960925d5ada96c603a0aa0a48def9b7e8e'
SAMPLE = (256, 4096, 65536, 1048576)
EPS = 1e-10
SEED = 20261228


def sha(b):
    return sha256(b).hexdigest()


def upstream(file):
    need(file.name == 'dirichlet_joint.py' and sha(file.read_bytes()) == DERIVATION, 'wrong C2c')
    spec = importlib.util.spec_from_file_location('checked_c2c', file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def opportunities(inputs):
    _, base, ema, *_, dense = inputs
    for w, t in zip(*np.nonzero(base[:, :44] != ema[:, :44]), strict=True):
        yield 'ema', int(w), int(t), int(ema[w, t]), int(base[w, t])
    for w, acts in enumerate(dense):
        ids = np.flatnonzero(acts != base[w])
        if len(ids) and ids[0] < 44:
            t = int(ids[0])
            yield 'dense', w, t, int(acts[t]), int(base[w, t])


def support_arrays(data, w, t, candidate, original):
    """Enumerate all feasible paired leaves, without seeing any multinomial counts."""
    states, _, _, means, _, fees, allowed, _ = data
    need(0 <= t < 44 and 0 <= w < 24 and candidate != original, 'intervention')
    a, b = np.array([candidate]), np.array([original])
    sa = sb = states[w:w+1, t]
    rates = np.rint(means[w]*100).astype(np.int64)
    prices = cost_index(fees[w])
    hits = np.zeros((1, 2), np.int64)
    bill = hits.copy()
    weight = np.ones(1, dtype=object)
    for step in range(5):
        j = t+step
        n = len(weight)
        if step:
            a = select(qa, fees[w,j], allowed[w,j])
            b = select(qb, fees[w,j], allowed[w,j])
        legal = np.r_[True, allowed[w,j]]
        need((legal[a] & legal[b]).all(), 'illegal action')
        p = np.broadcast_to(rates[j], (n,4))
        cost = np.broadcast_to(prices[j], (n,4))
        branch = joint(draw(p,a), draw(p,b), a == b)
        need(np.all(branch >= 0) and np.all(branch.sum(axis=1) == 10000), 'support')
        source, outcome = np.nonzero(branch)
        weight = weight[source] * branch[source, outcome].astype(object)
        bill = (bill + np.stack([draw(cost,a), draw(cost,b)], axis=1))[source]
        ya, yb = outcome//2, outcome%2
        hits = hits[source] + np.stack([ya, yb], axis=1)
        if step < 4:
            sa, qa = update(sa[source], a[source], ya)
            sb, qb = update(sb[source], b[source], yb)
    need(sum(weight) == 10000**5 and min(weight) > 0, 'missing mass')
    raw = hits.astype('<i8').tobytes() + bill.astype('<i8').tobytes()
    return hits, bill, np.asarray(weight/(10000**5), dtype=float), sha(raw)


def support(data, w, t, candidate, original):
    hits, bill, chance, binding = support_arrays(data, w, t, candidate, original)
    return hits.astype(float), np.ldexp(bill.astype(float), -58), chance, binding


def upper(y, p, radius):
    """Dual upper bounds for E_q[y] on D(p || q) <= r, including unseen atoms."""
    need(y.ndim == 2 and p.shape == (y.shape[1],) and np.isfinite(y).all(), 'payoff')
    need(np.isfinite(p).all() and p.min() >= 0 and abs(p.sum()-1) < 1e-12, 'empirical')
    need(0 <= radius < 100 and max(abs(y.max()),abs(y.min())) < 1000, 'scale')
    if radius == 0:
        return y @ p
    # Any strictly positive distance works. Discretization can forgo valid switches.
    peak = np.max(y, axis=1)
    span = np.ptp(y, axis=1)
    seen = p > 0
    gaps = peak[:,None] - y[:,seen]
    distances = np.maximum(span, 1e-8)[:,None] * np.exp2(np.arange(-18., 9., .5))
    logged = np.log(distances[:,:,None] + gaps[:,None,:])
    excess = np.exp(logged @ p[seen] - radius)
    bound = np.minimum(peak, peak + np.min(distances-excess, axis=1))
    need(np.all(np.isfinite(bound)) and np.all(bound >= y @ p - 1e-10), 'dual bound')
    return bound


def envelope(hits, fees, overhead=0.):
    """At eta=1, upper bound A's exponential cost minus B's over all prices."""
    need(hits.ndim == 2 and hits.shape[1] == 2 and fees.shape == hits.shape and
         np.isfinite(hits).all() and np.isfinite(fees).all() and
         0 <= fees.min() and fees.max() <= 3 and 0 <= hits.min() and hits.max() <= 5 and
         0 <= overhead <= 1, 'profile')
    x = np.linspace(1.,2.,17)[:,None,None]
    values = np.exp(-hits + x*fees + np.array([overhead, 0.]))
    left, right = values[:-1], values[1:]
    # f'' = c_A^2 exp(-A) - c_B^2 exp(-B) >= -m on this subinterval.
    m = np.maximum(0., right[:,:,1]*fees[:,1]**2 - left[:,:,0]*fees[:,0]**2)
    extra = m/(8*16**2)
    a = np.concatenate([left[:,:,0]+extra, right[:,:,0]+extra])
    b = np.concatenate([-left[:,:,1], -right[:,:,1]])
    return a, b


def screens(a, b, p, radius):
    empirical = float(np.max((a+b) @ p))
    separate = float(np.max(upper(a,p,radius)+upper(b,p,radius)))
    shared = float(np.max(upper(a+b,p,radius)))
    return dict(empirical=empirical, separate=separate, paired=min(separate, shared))


def evaluate(data, who, rng, c2):
    key, w, t, candidate, original = who
    hits, fees, truth, binding = support(data, w, t, candidate, original)
    a,b = envelope(hits,fees)
    grid = np.linspace(1.,2.,257)[:,None,None]
    cost = np.exp(-hits+grid*fees)
    # This reference uses hidden simulator state. The tested gates never see it.
    differences = (cost[:,:,0]-cost[:,:,1]) @ truth
    mean = (truth @ hits, truth @ fees)
    expect = [float((mean[0][0]-mean[0][1])-k*(mean[1][0]-mean[1][1])) for k in (1,2)]
    ref = dict(expected_both=min(expect)>0, expected=expect, grid_maximum=float(max(differences)),
               endpoints=float(max(differences[0],differences[-1])),
               envelope=float(max((a+b) @ truth)))
    need(ref['envelope'] >= ref['grid_maximum']-1e-10, 'bad curvature bound')
    prev = 0
    counts = np.zeros(len(truth), np.int64)
    trials = []
    for n in SAMPLE:
        counts += rng.multinomial(n-prev, truth)
        prev = n
        p = counts / n
        radius = c2.dirichlet_kl_radius(counts, row_count=160, alpha=.05, beta=.5)
        scores = screens(a,b,p,radius)
        missed = c2.reverse_kl(p, truth) > radius + 1e-10
        if not missed:
            need(scores['paired'] >= ref['envelope']-1e-10, 'admission unsound')
        trials.append(dict(n=n, zero=int((counts==0).sum()), missed=bool(missed),
                           counts=sha(counts.astype('<i8').tobytes()), radius=float(radius), **scores))
    return dict(kind=key, world=w, time=t, candidate=candidate, baseline=original,
                leaves=len(truth), support=binding, oracle=ref, estimates=trials)


def summary(rows):
    def reference(test):
        return sum(bool(test(r['oracle'])) for r in rows)
    counts = []
    for i, n in enumerate(SAMPLE):
        data = [r['estimates'][i] for r in rows]
        tests = {}
        for method in ['empirical', 'separate', 'paired']:
            passed = [r for r in rows if r['estimates'][i][method] < -EPS]
            tests[method] = dict(passed=len(passed),
                grid_failure=sum(r['oracle']['grid_maximum'] >= 0 for r in passed),
                envelope_failure=sum(r['oracle']['envelope'] >= 0 for r in passed),
                forfeited=sum(r['oracle']['envelope'] < -EPS and r['estimates'][i][method] >= -EPS
                              for r in rows))
        counts.append(dict(samples=n, zero=sum(t['zero'] for t in data),
                           missed=sum(t['missed'] for t in data), screens=tests))
    return dict(rows=len(rows), leaves=sum(r['leaves'] for r in rows),
                nominal_and_double_mean=reference(lambda r:r['expected_both']),
                endpoints=reference(lambda r:r['endpoints'] < -EPS),
                grid=reference(lambda r:r['grid_maximum'] < -EPS),
                envelope=reference(lambda r:r['envelope'] < -EPS),
                mean_but_fails_risk=reference(lambda r:r['expected_both'] and r['grid_maximum'] >= 0),
                counts=counts)


def run(closed, source, protocol):
    need(sha(protocol.read_bytes()) == PLAN, 'protocol')
    inputs = read(closed)
    choices = list(opportunities(inputs))
    need(Counter(x[0] for x in choices) == {'ema':156, 'dense':4}, 'context population')
    c2 = upstream(source)
    rng = np.random.Generator(np.random.PCG64(SEED))
    rows = [evaluate(inputs, case, rng, c2) for case in choices]
    stats = {name:summary([r for r in rows if r['kind'] == name]) for name in ['ema','dense']}
    need(stats['ema']['nominal_and_double_mean'] == 64, 'previous count')
    return dict(seed=SEED, protocol=PLAN, c2c=DERIVATION, numpy=np.__version__, estimates=stats), rows


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ('closed', 'source', 'protocol', 'folder'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    report, rows = run(args.closed, args.source, args.protocol)
    args.folder.mkdir(parents=True)
    (args.folder/'SUMMARY.json').write_text(json.dumps(report, sort_keys=True, allow_nan=False, indent=2)+'\n')
    (args.folder/'ROWS.jsonl').write_text(''.join(json.dumps(x, sort_keys=True, allow_nan=False)+'\n' for x in rows))

