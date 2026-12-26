"""Compile a fixed hard gate and independently count work on each selected path."""
import csv, hashlib, json, sys
from collections import Counter
import run as r
from run import np, d, X, Y, SEEDS, HERE, N
from partition import parse

MONOMIALS = [(j,) for j in range(61)] + [()] + list(zip(d.A,d.B))

def fit(rows, width):
    x = X[rows].astype(float)
    c = np.empty((d.P,27))
    c[:62] = r.A[rows].T @ Y[rows]
    for j in range(27):
        z = x[d.y[rows]==j]
        c[62:,j] = (z.T @ z)[d.A,d.B]
    ids = d.choose(c,width-62)
    x = d.feat(X[rows],ids)
    return ids, np.linalg.solve(x.T@x+4*np.eye(width),x.T@Y[rows])

def simplify(ids, weights, path):
    terms = {}
    for i,v in zip(ids,weights):
        original = MONOMIALS[i]
        if any(path.get(j)==0 for j in original):
            continue
        reduced = tuple(j for j in original if j not in path)
        if reduced in terms:
            terms[reduced] += v
        else:
            terms[reduced] = v.copy()
    terms = {k:v for k,v in terms.items() if np.any(v)}
    return list(terms), np.stack(list(terms.values()))

def matrix(rows, terms):
    mask = np.ones((len(rows),len(terms)),np.uint8)
    for j in range(2):
        pos = [i for i,t in enumerate(terms) if len(t)>j]
        features = [terms[i][j] for i in pos]
        if pos:
            mask[:,pos] &= X[np.ix_(rows,features)]
    return mask

def walk(tree, tr, te, path):
    if tree is None:
        yield tr,te,path
    else:
        j,l,u = tree
        assert j not in path
        a,b = r.partition(tr,j)
        c,e = r.partition(te,j)
        yield from walk(l,a,c,{**path,j:0})
        yield from walk(u,b,e,{**path,j:1})

def main():
    folds = list(csv.DictReader((HERE/'folds.csv').open()))
    sizes = list(csv.DictReader((HERE/'allocation.csv').open()))
    extension = json.loads((HERE/'extension.json').read_text())
    result = {}
    digest = hashlib.sha256()
    cases = [(f,np.sort(np.concatenate(groups)),te) for f,groups,te in d.splits(True)]
    for model in ('pool','root','uniform','proportional'):
        amounts = Counter()
        predictions = np.full((len(SEEDS),N),-1)
        for f,tr,te in cases:
            for i,s in enumerate(SEEDS):
                k = f*len(SEEDS)+i
                assert int(folds[k]['fold'])==int(sizes[k]['fold'])==f
                assert int(folds[k]['seed'])==int(sizes[k]['seed'])==s
                tree = parse(folds[k]['learned'])
                if model == 'pool':
                    tree = None
                    widths = [636]
                else:
                    if model == 'root':tree = (tree[0],None,None)
                    shared,*widths = map(int,sizes[k][model].split())
                    assert shared==0
                assert sum(widths)==636
                groups = list(walk(tree,tr,te,{}))
                assert len(groups)==len(widths)
                for (a,b,path),width in zip(groups,widths):
                    ids, w = fit(a,width)
                    terms, reduced = simplify(ids,w,path)
                    mask = matrix(b,terms)
                    dense = d.feat(X[b],ids)
                    orig = dense@w
                    out = mask@reduced
                    assert np.all(np.abs(out-orig)<1e-9)
                    assert np.array_equal(out.argmax(1),orig.argmax(1))
                    predictions[i,b] = out.argmax(1)
                    amounts['stored'] += len(terms)
                    amounts['raw_width'] += width*len(b)
                    amounts['width'] += len(terms)*len(b)
                    amounts['tests'] += len(path)*len(b)
                    amounts['pairs'] += sum(len(t)==2 for t in terms)*len(b)
                    amounts['raw_nonzero'] += int(dense.sum())
                    amounts['vector_adds'] += int(mask.sum())
        assert predictions.min()>=0
        digest.update(predictions.astype('u1').tobytes())
        hits = (predictions == d.y).sum(1)
        assert hits.tolist()==[v[0] for v in extension['budget'][model]['seed']]
        result[model] = {k:round(v/(len(SEEDS)*(20 if k=='stored' else N)),5) for k,v in amounts.items()}
        assert abs(result[model]['raw_width']-extension['active'][model])<1e-4
    result['prediction_digest'] = digest.hexdigest()
    result['compile_sha256'] = hashlib.sha256((HERE/'compile.md').read_bytes()).hexdigest()
    return json.dumps(result,indent=2,sort_keys=True)+'\n'

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    out = main()
    if '--write' in sys.argv:
        (HERE/'compile.json').write_text(out)
    else:
        assert (HERE/'compile.json').read_text()==out
    print('verified conditional simplification')
