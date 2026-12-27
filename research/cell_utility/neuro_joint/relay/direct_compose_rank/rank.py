"""Teacher routing from candidate features, without target queries."""
from collections import Counter
from fractions import Fraction as F
import numpy as np
from prefix import root
from ..direct_repeated.study import check,serialize

MODES = ("local","parity","state")


def policy(order,group):
    agreement = [sum(c.delta==peer.delta for peer in group) for c in group]
    return dict(prior=order[0],errors=min(order,key=lambda i:group[i].bad),
                majority=max(order,key=lambda i:agreement[i]),
                both=min(order,key=lambda i:(group[i].bad,-agreement[i])))


def features(mode,group,i):
    c = group[i]
    slot = [int(i==j) for j in range(3)]
    row = slot+[int(c.observed),int(c.replayed)]
    for n in (c.count,c.rows):
        row.extend(int(min(n,3)==j) for j in range(4))
    if mode!="local":
        check(mode in MODES,"features")
        key = (lambda a:a.count%2) if mode=="parity" else (lambda a:a.delta)
        count = sum(key(c)==key(b) for b in group)-1
        pair = [int(count==j) for j in (1,2)]
        row.extend(pair)
        row.extend(u*x for u in slot for x in pair)
    return tuple(row)


def exact(H,b):
    """Fraction-preserving forward elimination and rational backsolve for SPD."""
    n = len(b)
    m = [list(map(int,row))+[int(y)] for row,y in zip(H,b,strict=True)]
    previous = 1
    ops = Counter()
    for k in range(n):
        pivot = m[k][k]
        check(pivot>0,"positive principal minor")
        for i in range(k+1,n):
            for j in range(k+1,n+1):
                value = pivot*m[i][j]-m[i][k]*m[k][j]
                m[i][j],remainder = divmod(value,previous)
                check(remainder==0,"exact division")
                ops["integer_updates"] += 1
        previous = pivot
    w = [F(0)]*n
    for k in reversed(range(n)):
        row = m[k]
        w[k] = (F(row[n])-sum(row[j]*w[j] for j in range(k+1,n)))/row[k]
        ops["rational_products"] += n-k-1
        ops["rational_divisions"] += 1
    check(all(dot(row,w)==int(y) for row,y in zip(H,b,strict=True)),"exact solution")
    return tuple(w),ops


def dot(x,w):
    return sum(int(v)*a for v,a in zip(x,w,strict=True))


def descent(H,b,limit=250000):
    n = len(b)
    h = H.astype(np.float64)
    step = 1.0/float(H.trace())
    w = np.zeros(n)
    for it in range(limit+1):
        gradient = np.einsum("ij,j->i",h,w,optimize=False)-b
        scale = float(np.max(np.abs(gradient)))
        if scale<=1e-10 or it==limit:
            break
        w -= step*gradient
    return tuple(map(float,w)),dict(iterations=it,step=step,products=(it+1)*n*n+it*n,
                                    residual=scale,converged=scale<=1e-10)


def learner(mode,groups,labels):
    rows = []
    truth = []
    for k in sorted(labels):
        for i,y in enumerate(labels[k]):
            rows.append(features(mode,groups[k],i))
            truth.append(y)
    x = np.asarray(rows,dtype=np.int64)
    y = np.asarray(truth,dtype=np.int64)
    n,d = x.shape
    check(n<1000000 and np.all((x==0)|(x==1)) and np.all((y==0)|(y==1)),"binary design")
    H = x.T@x+np.eye(d,dtype=np.int64)
    b = x.T@y
    w,ops = exact(H,b)
    v,gd = descent(H,b)
    gd["max_difference"] = max(abs(float(a)-u) for a,u in zip(w,v,strict=True))
    return dict(n=n,d=d,design=root([rows,truth]),shared_dense_products=n*d*(d+1),
                normal=w,operations=ops,gradient=v,descent=gd)


def predict(group,order,fits):
    selected = policy(order,group)
    scores = {}
    for mode in MODES:
        rows = [features(mode,group,i) for i in range(3)]
        for name in ("normal","gradient"):
            key = mode+"_"+name
            vals = tuple(dot(row,fits[mode][name]) for row in rows)
            scores[key] = vals
            selected[key] = max(order,key=vals.__getitem__)
    return selected,scores


def train(groups,labels,stats):
    counts = tuple(sum(y[i] for y in labels.values()) for i in range(3))
    order = tuple(sorted(range(3),key=lambda i:(-counts[i],i)))
    fits = {mode:learner(mode,groups,labels) for mode in MODES}
    held = {k:predict(groups[k],order,fits) for k in sorted(set(groups)-set(labels))}
    chosen = Counter()
    for selected,scores in held.values():
        chosen.update(key+"/"+str(i) for key,i in selected.items())
        for key,vals in scores.items():
            a,b,_ = sorted(vals,reverse=True)
            tied = a==b if key.endswith("normal") else abs(a-b)<=1e-8
            chosen[key+"/ties"] += tied
        for mode in MODES:
            chosen[mode+"/changed"] += selected[mode+"_normal"]!=selected[mode+"_gradient"]
    seal = dict(stats=stats,positives=counts,order=order,models=fits,chosen=chosen,
                outputs=root(serialize(list(held.values()))))
    return seal,held
