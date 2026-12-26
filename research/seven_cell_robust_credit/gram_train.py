"""Matched tree training, independent exact geometry checks, numeric export; never reads test answers."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np
import scipy
import sklearn
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor

from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import descend,export,inputs
from set_value_math import D

LOCK = "ed530591d5b9fefa0a5a3eff81e9dcc0388b1cd461380e1aa08747b92ed1e8b8"
KINDS = ("raw","padded","identity","dice")
MODELS = {"extra":ExtraTreesRegressor,"forest":RandomForestRegressor}
SEEDS = range(731,739)


def inner(x,y,kind):
    if kind in ("raw","padded"):
        return D*(int(x==y==0)+(x&y).bit_count())
    if kind=="identity":
        return D*int(x==y)
    n = x.bit_count()+y.bit_count()
    return 2*(x&y).bit_count()*(D//n) if n else D


def represent(y):
    sizes = sorted({m.bit_count() for m in y if m})
    atoms = sorted(set(y))
    counts = len(sizes)
    d = max(13,1+12*counts,len(atoms))
    matrix = np.array([[2/(i+j) for j in sizes] for i in sizes])
    lower = np.linalg.cholesky(matrix)
    code = {k:np.zeros((len(y),13 if k=="raw" else d)) for k in KINDS}
    for row,mask in enumerate(y):
        code["raw"][row] = [int(mask==0)]+[(mask>>i)&1 for i in range(12)]
        code["padded"][row,:13] = code["raw"][row]
        code["identity"][row,atoms.index(mask)] = 1
        if not mask:
            code["dice"][row,0] = 1
        for i in range(12):
            if mask&(1<<i):
                code["dice"][row,1+i*counts:1+(i+1)*counts] = lower[sizes.index(mask.bit_count())]
    gram = {}
    for k,f in code.items():
        g = np.asarray([[inner(a,b,k) for b in atoms] for a in atoms],dtype=np.int64)
        ids = np.asarray([atoms.index(a) for a in y])
        error = np.max(np.abs(f@f.T-g[np.ix_(ids,ids)]/D))
        check(error<1e-13,"training kernel")
        gram[k] = g
    for a in range(13):
        for b in range(13):
            simple = [0]+[1<<i for i in range(12)]
            check(len({inner(simple[a],simple[b],k) for k in KINDS})==1,"singleton geometry")
    return code,gram,ids,dict(sizes=sizes,distinct=len(atoms),padded=d,verified=len(y)**2*len(code))


def dispersion(ids,g):
    v = np.bincount(ids,minlength=len(g))
    n = len(ids)
    check(0<n<=380 and len(v)==len(g) and max(g.max().item(),D)*n*n<2**63,"exact sum")
    return F(int(n*(v@np.diag(g))-v@g@v),n*n*D)


def train_one(source,kind,seed,x,y,targets,matrix,ids):
    estimator = MODELS[source](n_estimators=96,max_depth=9,min_samples_leaf=4,
                              max_features=0.7,bootstrap=False,n_jobs=1,random_state=seed)
    estimator.fit(x,targets)
    forest = [export(e,x) for e in estimator.estimators_]
    paths = estimator.apply(x)
    witnesses = []
    rows = x.tolist()
    parent = dispersion(ids,matrix)
    for j,(tree,e) in enumerate(zip(forest,estimator.estimators_,strict=True)):
        check([descend(tree,row) for row in rows]==paths[:,j].tolist(),"export route")
        root = tree["steps"][0]
        feature,threshold,l,r = root
        check(feature>=0 and l>0 and r>0,"root partition")
        left = x[:,feature]<=threshold
        parts = [ids[left],ids[~left]]
        wanted = [parent]+[dispersion(p,matrix) for p in parts]
        index = [0,l,r]
        for node,variance in zip(index,wanted,strict=True):
            check(abs(e.tree_.impurity[node]*targets.shape[1]-float(variance))<1e-10,"exact dispersion")
        gain = parent-sum(v*len(p) for v,p in zip(wanted[1:],parts,strict=True))/len(x)
        check(gain>=0,"nonnegative")
        witnesses.append([feature,threshold,len(parts[0]),str(gain)])
    if kind=="raw" and source=="extra" and seed==731:
        check(pin(dump(forest))==json.loads((HERE/"set_value_fit.json").read_bytes())["topology"],
              "original baseline")
    payload = dump(dict(labels=y,forest=forest))
    info = dict(roots=pin(dump(witnesses)),columns=targets.shape[1],model=pin(payload),bytes=len(payload),
                nodes=sum(len(t["steps"]) for t in forest),leaves=sum(len(t["leaves"]) for t in forest))
    return info,payload,witnesses


def run(afile,out):
    check(digest(HERE/"GRAM_PLAN.md")==LOCK,"design")
    check([sklearn.__version__,np.__version__,scipy.__version__]==["1.8.0","2.3.5","1.17.0"],"versions")
    obj,x = inputs(afile,"A")
    y = obj["labels"]
    check(len(y)==380 and max(y)<4096,"A only")
    code,gram,ids,meta = represent(y)
    out.mkdir(mode=0o700)
    fits,details = {},{}
    for seed in SEEDS:
        for source in MODELS:
            for k in KINDS:
                key = f"{seed}_{source}_{k}"
                info,payload,witnesses = train_one(source,k,seed,x,y,code[k],gram[k],ids)
                fits[key] = info
                details[key] = witnesses
                put(out/key,payload)
    put(out/"roots",dump(details))
    return dict(plan=LOCK,source=digest(Path(__file__)),training=digest(afile),geometry=meta,fits=fits,
                roots=pin(dump(details)),counts=Counter(x.bit_count() for x in y),
                verified_splits=len(fits)*96,visits=len(fits)*96*len(y))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
