"""Cross-over interventions and replacements on strictly matched held-out rows."""
import hashlib, json, itertools, sys
from collections import Counter, defaultdict
import run as r
from run import np, d, X, Y, SEEDS, HERE, N
from extension import names, domain

LABEL = 47
state = X[:,LABEL].astype(int)
H = np.delete(r.A,LABEL,axis=1)
alias = np.unique(H,axis=0,return_inverse=True)[1]

def separate(tr, te, rng):
    tr = tr[~np.isin(alias[tr],alias[te])]
    owners = np.unique(d.owner[tr])
    rng.shuffle(owners)
    used = [te]
    for chosen in np.array_split(owners,3):
        z = tr[np.isin(d.owner[tr],chosen)]
        for field in [alias,d.prefix]:
            z = z[~np.isin(field[z],field[np.concatenate(used)])]
        for field in [d.owner, alias, d.prefix]:
            assert not np.intersect1d(field[z],field[np.concatenate(used)]).size
        used.append(z)
    return used[1:]

def matched(te):
    z = np.column_stack([domain[te],alias[te]])
    keys, group = np.unique(z,axis=0,return_inverse=True)
    for i,(dom,_) in enumerate(keys):
        a,b = r.partition(te[group == i],LABEL)
        if len(a) and len(b):
            assert np.all(H[a]==H[b[0]]) and np.all(H[b]==H[a[0]])
            yield int(dom), a,b

def solve(z):
    x = H[z]
    return r.ridge(x.T@x, x.T@Y[z])

def process():
    log, count, roots = [], Counter(), Counter()
    vals = defaultdict(lambda:np.zeros((len(SEEDS),2,2,4)))
    digest = hashlib.sha256()
    for f,blocks,te in d.splits(True):
        tr = np.sort(np.concatenate(blocks))
        strata = list(matched(te))
        for j,a,b in strata:
            count[j] += 1
        for i,seed in enumerate(SEEDS):
            rng = np.random.default_rng(29383*f + seed)
            disc, original, replacement = separate(tr,te,rng)
            t = r.grow(disc,level=2) # stop after one split, same gain
            root = t[0] if t else -1
            roots[root] += 1
            sources = r.partition(original,LABEL)+r.partition(replacement,LABEL)
            n = min(512,min(map(len,sources)))//2*2
            assert n >= 2
            rows = [rng.choice(z,n,replace=False) for z in sources]
            mixed = [np.concatenate([z[a:a+n//2] for z in rows[2:]]) for a in (0,n//2)]
            assert np.array_equal(np.sort(np.concatenate(mixed)),np.sort(np.concatenate(rows[2:])))
            a0,a1,b0,b1 = map(solve,rows)
            r0,r1 = map(solve,mixed)
            c0,c1 = [np.vstack((np.zeros((60,27)),Y[z].sum(0)/(n+4))) for z in rows[2:]]
            test = {'original':(a0,a1),'flip':(a1,a0),
                    'replace0':(b0,a1),'replace1':(a0,b1),
                    'both':(b0,b1),'both_flip':(b1,b0),
                    'mixed':(r0,r1),'constant':(c0,c1)}
            log.append(dict(fold=f,seed=seed,discovery=len(disc),root=root,
                      A0=len(sources[0]),A1=len(sources[1]),B0=len(sources[2]),B1=len(sources[3]),
                      per_head=n,matched_groups=len(strata)))
            for j,a,b in strata:
                for h,ids in enumerate([a,b]):
                    for name,weights in test.items():
                        pred = H[ids] @ weights[h]
                        if name=='both':
                            # Relabel both branches and invert the dispatch bit.
                            assert np.array_equal(pred,H[ids]@weights[::-1][1-h])
                        vals[name][i,j,h] += r.evals(pred,ids).mean(0)
                        digest.update(pred.argmax(1).astype('u1').tobytes())
    assert count == {0:45,1:142}
    def summary(a):
        ht,ac,er,sq = a
        return [round(v,7) for v in (ht,ac,er,ht-er,sq)]
    result = dict(rescue_sha256=hashlib.sha256((HERE/'rescue.md').read_bytes()).hexdigest(),
                  prediction_digest=digest.hexdigest(), roots=roots, strata=count,
                  each_head=[min(r['per_head'] for r in log),max(r['per_head'] for r in log)])
    for name,a in vals.items():
        measures = {}
        for j,dom in enumerate(names):
            u = a[:,j]/count[j]
            measures[dom] = dict(per_state=[summary(x) for x in u.mean(0)],
                                 average=summary(u.mean((0,1))),
                                 seed=[summary(x) for x in u.mean(1)])
        result[name] = measures
    return {'rescue.json':json.dumps(result,indent=2,sort_keys=True)+'\n','rescue.csv':r.dump(log)}

if __name__ == '__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name, text in process().items():
        if '--write' in sys.argv:(HERE/name).write_text(text)
        else:assert (HERE/name).read_text()==text,name
    print('verified matched cross-over and replacement')
