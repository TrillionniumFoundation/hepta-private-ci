"""Controlled E6 blind dispatch. Synthetic corruption and held-out scoring live here."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

from operators import np, check, route, ratios, SUPERVISED, METHODS
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT/'e6_protect'))
import pairs as e
import evaluate as ev
sys.path.insert(0, str(ROOT/'e6_uncertainty'))
import exact

FIT = 2012168400
FAULT, TEST, COUNT = 2012168450, 2012168490, 512
TAGS = ('healthy', 'spike1', 'spike2', 'row1', 'row2', 'scale', 'bias', 'sign', 'both1', 'both2')
MODES = ('fault', 'no_shift')
SEAL, LOG, FITS, RESULTS = [HERE/name for name in ('seal.json','routes.json','fits.json','results.json')]
FILES = [HERE/name for name in ('PROTOCOL.md','operators.py','experiment.py')]
FILES.extend([ROOT/'e6_protect'/name for name in ('pairs.py','evaluate.py')])
FILES.extend([ROOT/'e6_uncertainty/exact.py', e.PINS, e.FILE])


def bytes_of(w):
    return e.pack({k: v.tolist() for k, v in w.items()})


def data(seed):
    rng = np.random.default_rng(seed+20)
    x, mask = [], []
    for p in e.worlds.sample(seed, 96, 'fwsp'):
        for s in e.path(p, rng):
            x.append(e.view(e.BASE, p, s))
            mask.append(e.CTX.legal(p, s))
    return np.stack(x), np.array(mask)


def faults():
    rng = np.random.default_rng(FAULT)
    clean = e.NET
    one, zero = np.ones(48), np.zeros(48)
    items = {'healthy': (clean, one, zero)}
    for i, k in enumerate(('w1','w2'), start=1):
        base = clean[k]
        pool = np.argwhere(abs(base) >= np.median(abs(base)))
        row, col = pool[int(rng.integers(len(pool)))]
        v = base.copy()
        v[row, col] = np.copysign(32., v[row, col])
        spike = {**clean, k:v}
        u = base.copy()
        u[int(rng.integers(len(base)))] *= 64
        items[f'spike{i}'] = spike, one, zero
        items[f'row{i}'] = {**clean, k:u}, one, zero
        items[f'both{i}'] = spike, one*.35, zero
    items['scale'] = clean, one*.35, zero
    items['bias'] = clean, one, rng.choice((-.25,.25), size=48)
    items['sign'] = clean, np.where(np.arange(48)%2,1.,-1.), zero
    return {k:items[k] for k in TAGS}


def hidden(w, x):
    return np.tanh(x @ w['w1'].T + w['b1'])


def raw(w, h):
    return h @ w['w2'].T + w['b2']


def choices(out, mask):
    b = np.tanh(out[:, 3]*.5)
    q = np.column_stack((np.zeros(len(b)), out[:, :3], -b, b))
    return np.where(mask,q,-np.inf).argmax(1)


def application(w, gain, offset):
    return {**w, 'w2': w['w2'] * gain, 'b2': w['b2'] + w['w2'] @ offset}


def compile_all():
    samples = [data(FIT+i) for i in range(5)]
    diag, ref, keep, target, unshifted = samples
    sets = [set(row.tobytes() for row in d[0]) for d in samples]
    # Public calendars could theoretically repeat. Require distinct feature rows across splits.
    check(not any(a & b for i,a in enumerate(sets) for b in sets[:i]), 'shared features')
    teacher = [raw(e.NET, hidden(e.NET, d[0])) for d in samples]
    ref_features = hidden(e.NET, ref[0])
    reference = ref_features.mean(0), ref_features.std(0)
    labels = [choices(t, s[1]) for t,s in zip(teacher,samples,strict=True)]
    archive = ratios(e.NET)
    logs, fits, models, faults_in, digests = {}, {}, {}, {}, {}
    for tag, (damaged, gain, off) in faults().items():
        baseline = bytes_of(damaged)
        faults_in[tag] = e.sha(baseline+gain.tobytes()+off.tobytes())

        def diagnostic(w):
            return hidden(w, diag[0])*gain+off

        def retention(w):
            return hidden(w, keep[0])

        def validate(w):
            pred = raw(w, hidden(w,target[0])*gain+off)
            ret = raw(w, hidden(w,unshifted[0]))
            return (choices(pred, target[1]) == labels[3],
                    choices(ret, unshifted[1]) == labels[4])

        for name in METHODS:
            supervised = name in SUPERVISED
            w, info = route(damaged, name, diagnostic, reference, validate,
                            anchor=archive if name=='anchor' else None,
                            labels=teacher[0] if supervised else None,
                            keep=retention if supervised else None,
                            masks=(diag[1],keep[1]) if supervised else None)
            encoded = bytes_of(w)
            reloaded = {k:np.array(v) for k,v in e.json.loads(encoded).items()}
            check(encoded == bytes_of(reloaded) and bytes_of(damaged) == baseline,
                  'serialization or parent mutation')
            check(info['accepted'] or baseline == encoded, 'rollback')
            check(info['final'] == validate(reloaded)[0].mean(), 'reloaded metric')
            check(name != 'strict' or not info['lost_total'], 'strict gate')
            key = tag+'/'+name
            info.update(writes=sum(int(np.count_nonzero(w[k]!=damaged[k])) for k in damaged),
                        changed_layers=[k for k in w if not np.array_equal(w[k],damaged[k])])
            if 'solve' in info:
                fits[key] = info.pop('solve')
            logs[key] = info
            digests[key] = e.sha(encoded)
            for mode in MODES:
                model = application(reloaded,gain,off) if mode == 'fault' else reloaded
                if mode == 'fault':
                    expected = raw(reloaded, diagnostic(reloaded))
                    check(np.max(abs(expected-raw(model,hidden(model,diag[0])))) < 1e-11,
                          'folded diagnostic')
                models[tag,name,mode] = model
    record = dict(seed=FIT, fault=FAULT, held_out=TEST, n=COUNT,
                  model=e.PIN, anchors=archive.tolist(), faults=faults_in,
                  samples=[e.sha(x.tobytes()+m.tobytes()+t.tobytes())
                           for (x,m),t in zip(samples,teacher,strict=True)],
                  sources={p.relative_to(ROOT).as_posix(): e.sha(p.read_bytes()) for p in FILES},
                  edits=digests, routes=e.sha(e.pack(logs)), fits=e.sha(e.pack(fits)))
    return models, {SEAL:e.pack(record)+b'\n', LOG:e.pack(logs)+b'\n', FITS:e.pack(fits)+b'\n'}


def actors(models):
    bank, lookup = {}, {}
    for arm, w in models.items():
        key = e.sha(bytes_of(w))
        lookup[arm] = key
        if key not in bank:
            model = {**e.MODEL, 'network': {k:v.tolist() for k,v in w.items()}}
            actor = e.Actor(e.json.loads(e.pack(model)))
            check(bytes_of(actor.network) == bytes_of(w), 'detached actor')
            bank[key] = actor
    return bank, lookup


def plans_for(t, bank):
    def policy(actor):
        graph = {}
        def visit(k):
            if k in graph:
                return
            if k not in t.raw:
                t.raw[k] = e.view(e.BASE, t.p, t.states[k])
            q = e.read(actor, t.p, t.states[k], t.raw[k])
            graph[k] = a = e.action(q, t.mask[k])
            if a not in e.STOP:
                for child in t.children(k, a):
                    visit(child)
        visit(t.root)
        return tuple(sorted(graph.items()))
    return {key:policy(actor) for key,actor in bank.items()}


def score(models):
    bank, lookup = actors(models)
    totals = {k:[exact.Bucket(),exact.Bucket()] for k in bank}
    diff, heldout, cross = Counter(), Counter(), Counter()
    lost, fixed = Counter(), Counter()
    n, graph = 0, sha256()
    laws = ev.load_scoring()
    clean = lookup['healthy','raw','fault']
    for p in e.worlds.sample(TEST, COUNT,'fwsp-held-out'):
        t = ev.Plans(p,{})
        plans = plans_for(t, bank)
        graph.update(e.pack([plans[k] for k in sorted(plans)]))
        unique = list(dict.fromkeys(plans.values()))
        n += len(unique)
        for li, law in enumerate(laws):
            oracle = e.CTX.Oracle(p,law,e.MODEL['confusion'])
            values = {plan:exact.Bucket().put(*ev.payoff(t,oracle,plan)) for plan in unique}
            for key, plan in plans.items():
                totals[key][li].append(values[plan])
        for arm, key in lookup.items():
            tag, name, mode = arm
            rawkey = lookup[tag,'raw',mode]
            diff[arm] += int(plans[key] != plans[rawkey])
            heldout[arm] += int(plans[key] != plans[clean])
            lost[arm] += int(plans[rawkey] == plans[clean] != plans[key])
            fixed[arm] += int(plans[rawkey] != plans[clean] == plans[key])
            if name in ('nag','nagsoft'):
                ref = 'o4' if name=='nag' else 'soft'
                cross[arm] += int(plans[key] != plans[lookup[tag,ref,mode]])
    keys = list(bank)
    tab = exact.Table([[b.law() for b in totals[k]] for k in keys])
    curves = {k:tab.pure(i) for i,k in enumerate(keys)}
    rows = {}
    for arm,key in lookup.items():
        tag, name, mode = arm
        base = curves[lookup[tag,'raw',mode]]
        c = curves[key]
        if not diff[arm]:
            check((c.lines,c.starts) == (base.lines,base.starts), 'paired equality')
            base = c
        gap = exact.gap_box(c, base, tab.error)
        row = dict(J=[float(c(p)) for p in (0,1)], gain=[float(c(p)-base(p)) for p in (0,1)],
                   worst=gap['box'], p=gap['p'], raw_changed=diff[arm], clean_diff=heldout[arm],
                   newly_broken=lost[arm], restored=fixed[arm])
        if name in ('nag','nagsoft'):
            row['vs_direct'] = cross[arm]
        rows['/'.join(arm)] = row
    return dict(seal=e.sha(SEAL.read_bytes()), graph=graph.hexdigest(), scale=exact.S,
                n=COUNT, arms=len(lookup), plans=len(lookup)*COUNT, unique=n,
                loaded=len(keys), max_error=str(tab.error), laws=ev.LAWS, rows=rows)


def save(path, b, allowed):
    check(len(b) < 90000, 'file bound '+str(len(b)))
    if allowed and not path.exists():
        with path.open('xb') as f:
            f.write(b)
    check(path.read_bytes() == b, 'mismatch '+path.name)
    print(path.name, len(b), e.sha(b), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command',choices=('seal','score','verify'))
    cmd = p.parse_args().command
    models, docs = compile_all()
    for key,b in docs.items():
        save(key, b, cmd == 'seal')
    if cmd != 'seal':
        save(RESULTS, e.pack(score(models))+b'\n', cmd == 'score')


if __name__ == '__main__':
    main()
