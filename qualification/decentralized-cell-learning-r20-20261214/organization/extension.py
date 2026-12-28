"""Post-main tests. Fixed budget, optional shared dictionary, transferred topology."""
import csv, gzip, hashlib, json, sys
from collections import Counter, defaultdict
import run as r
from run import np, d, X, Y, y, SEEDS, HERE, N
from partition import parse

CAP, TOTAL = 318, 636
P = r.R13/'organic'/'split.json.gz'
assert hashlib.sha256(P.read_bytes()).hexdigest()=='f5b262b35052ff4433d4b75863e1a54d0d67acb1b6743a77ed305ece504d9283'
with gzip.open(P) as f:
    records = json.load(f)
domain = np.full(N, -1)
names = ['airline', 'retail']
for name, _, _, _, _, b, n, fold in records:
    assert (domain[b:b+n] == -1).all() and (d.fold[b:b+n] == fold).all()
    domain[b:b+n] = names.index(name)
assert domain.min() == 0
for h in range(5):
    with np.load(P.parent/f'acct{h}.npz') as a:
        assert np.array_equal(X[a['rows']], np.unpackbits(a['flags'], axis=1)[:,:61])

def groups(tree, tr, te):
    if tree is None:
        yield tr, te
        return
    j, left, right = tree
    a, b = r.partition(tr, j)
    c, e = r.partition(te, j)
    yield from groups(left, a, c)
    yield from groups(right, b, e)

def dictionary(train, width):
    assert width >= 62
    if width == 62:
        return np.arange(62)
    x = X[train].astype(float)
    c = np.empty((d.P, 27))
    c[:62] = r.A[train].T @ Y[train]
    for j in range(27):
        rows = x[y[train] == j]
        c[62:, j] = (rows.T @ rows)[d.A,d.B]
    return d.choose(c, width-62)

def uniform(k, shared):
    q, rem = divmod(TOTAL-shared, k)
    return [q+int(i < rem) for i in range(k)]

def allocate(sizes, mode):
    n = len(sizes)
    if mode == 'proportional':
        # Discrete apportionment by the next largest average, capped.
        widths = [62]*n
        for _ in range(TOTAL-62*n):
            i = max((i for i in range(n) if widths[i] < CAP),
                    key=lambda i:sizes[i]/(widths[i]-61))
            widths[i] += 1
        return 0, widths
    if mode == 'maxshared':
        shared = max(t for t in range(62, CAP)
                     if t + max(uniform(n,t)) <= CAP and min(uniform(n,t)) >= 62)
    elif mode == 'affine':
        shared = 62
    else:
        assert mode == 'uniform'
        shared = 0
    return shared, uniform(n,shared)

def budget(tree, tr, te, mode, check=False):
    pieces = list(groups(tree, tr, te))
    shared, widths = allocate([len(a) for a,b in pieces], mode)
    assert sum(widths) + shared == TOTAL
    assert max(widths) + shared <= CAP and min(widths) >= 62
    features = dictionary(tr, shared) if shared else None
    # Eliminate local variables. Only the shared Schur terms need aggregation
    # after freezing the gates and selecting the two types of dictionaries.
    Q = 4*np.eye(shared)
    B = np.zeros((shared,27))
    locals_ = []
    active = 0
    if check:
        gram = 4*np.eye(TOTAL)
        cross = np.zeros((TOTAL,27))
        start = shared
    for (a,b), width in zip(pieces, widths):
        ids = dictionary(a,width)
        u = d.feat(X[a],ids)
        v = d.feat(X[a],features) if shared else np.empty((len(a),0))
        C = v.T @ u
        F = u.T @ Y[a]
        G = u.T @ u
        R = r.ridge(G, np.hstack([F, C.T]))
        Q += v.T @ v - C @ R[:,27:]
        B += v.T @ Y[a] - C @ R[:,:27]
        locals_.append((b, ids, R))
        active += len(b)*(width+shared)
        if check:
            ix = np.r_[0:shared,start:start+width]
            z = np.hstack((v,u))
            gram[np.ix_(ix,ix)] += z.T@z
            cross[ix] += z.T@Y[a]
            start += width
    W = np.linalg.solve(Q,B) if shared else B
    weights = [W]
    out = np.zeros((N,27))
    if shared:
        out[te] = d.feat(X[te],features)@W
    for b, ids, R in locals_:
        w = R[:,:27] - R[:,27:]@W
        weights.append(w)
        out[b] += d.feat(X[b],ids)@w
    if check:
        assert start == TOTAL
        assert abs(np.linalg.solve(gram,cross)-np.vstack(weights)).max()<1e-9
    return out[te], active, [shared] + widths

def sample(z, rng):
    vals = [z[domain[z] == j] for j in range(2)]
    k = min(map(len, vals))
    assert k > 0
    return [np.sort(rng.choice(a,k,replace=False)) for a in vals]

def process():
    trees = {(int(z['fold']),int(z['seed'])):z for z in csv.DictReader((HERE/'folds.csv').open())}
    base = json.loads((HERE/'results.json').read_text())
    digest = hashlib.sha256()
    test = defaultdict(lambda:np.full((len(SEEDS), N, 4),np.nan))
    transfer = defaultdict(lambda:np.full((len(SEEDS), N, 4),np.nan))
    costs = Counter()
    roots = [Counter(),Counter()]
    leaves = [Counter(),Counter()]
    log = []
    for f, blocks, te in d.splits(True):
        tr = np.sort(np.concatenate(blocks))
        pool = dictionary(tr,TOTAL)
        a = d.feat(X[tr],pool)
        full = d.feat(X[te],pool) @ r.ridge(a.T@a,a.T@Y[tr])
        wsp = d.scores(d.rebuild(tr),te)
        fixed = d.scores(d.rebuild(tr,0),te)
        for i,s in enumerate(SEEDS):
            tree = parse(trees[f,s]['learned'])
            bal = parse(trees[f,s]['balanced'])
            row = {'fold':f,'seed':s}
            for label, z, mode in [('root',(tree[0],None,None),'uniform'),
                                   ('uniform',tree,'uniform'),('proportional',tree,'proportional'),
                                   ('affine',tree,'affine'),('maxshared',tree,'maxshared'),
                                   ('bal_uniform',bal,'uniform'),('bal_maxshared',bal,'maxshared')]:
                pred, active, widths = budget(z,tr,te,mode,check=True)
                test[label][i,te] = r.evals(pred,te)
                digest.update(pred.argmax(1).astype('u1').tobytes())
                costs[label] += active
                row[label] = ' '.join(map(str,widths))
                if label == 'root':
                    assert abs(wsp-pred).max()<1e-9
                    assert np.array_equal(pred.argmax(1),wsp.argmax(1))
            for label, out, width in [('wsp',wsp,CAP),('pool',full,TOTAL)]:
                test[label][i,te] = r.evals(out,te)
                costs[label] += width*len(te)
            fit, cal = r.divide(tr,f,s)
            rng = np.random.default_rng(97931*f+s)
            growth, validation = sample(fit,rng), sample(cal,rng)
            row['fit_each'] = len(growth[0])
            row['cal_each'] = len(validation[0])
            for j in range(2):
                a,b = growth[j], validation[j]
                z,_ = r.prune(r.grow(a), a,b,2)
                roots[j][z[0] if z else -1] += 1
                leaves[j][r.count(z)] += 1
                row[names[j]] = r.topology(z)
                out = r.readout(z,tr,te)[0]
                digest.update(out.argmax(1).astype('u1').tobytes())
                metrics = r.evals(out,te)
                for match in (True, False):
                    ix = (domain[te]==j)==match
                    transfer['same' if match else 'other'][i,te[ix]] = metrics[ix]
            transfer['mixed'][i,te] = r.evals(r.readout(tree,tr,te)[0],te)
            transfer['pre47'][i,te] = r.evals(fixed,te)
            log.append(row)
        print(f,flush=True,file=sys.stderr)
    assert all(np.isfinite(x).all() for x in list(test.values())+list(transfer.values()))
    def report(scores, primary):
        # Pair each comparison to one declared reference at fixed predictions.
        all_metrics = r.contrasts(scores,primary)
        for name,v in scores.items():
            all_metrics[name]['domain'] = {dom:r.summarize(v.mean(0)[domain==i]) for i,dom in enumerate(names)}
        return all_metrics
    a,b = report(test,'wsp'), report(transfer,'same')
    assert base['metrics']['learned']['mean']==b['mixed']['mean']
    assert base['metrics']['wsp']['mean']==a['root']['mean']==a['wsp']['mean']
    result = dict(budget=a,transfer=b,active={k:round(v/N/len(SEEDS),4) for k,v in costs.items()},
                  domain_rows=dict(zip(names,np.bincount(domain).tolist())), roots=roots,leaves=leaves,
                  extension_sha256=hashlib.sha256((HERE/'extension.md').read_bytes()).hexdigest(),
                  prediction_digest=digest.hexdigest())
    return {'extension.json':json.dumps(result,indent=2,sort_keys=True)+'\n','allocation.csv':r.dump(log)}

if __name__ == '__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name, text in process().items():
        if '--write' in sys.argv:(HERE/name).write_text(text)
        else:assert (HERE/name).read_text()==text,name
    print('verified all budget and transfer arms')
