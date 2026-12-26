"""Direct 27-way readout. The model never binds account parameters or executes actions."""
from itertools import product
import time

import numpy as np
from scipy.linalg import cho_factor,cho_solve
from scipy.sparse import csr_matrix,hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import normalize

from hia_online.check import require
from prefix import root,Q
from student.coverage import REQUESTS
from ..intent import LABELS,label,norm
from ..gate import classify,cutoff

DENIALS = [a+" "+b for a,b in product(
    ("do not","never","please don't","I did not ask you to"),
    ("cancel my order","cancel this purchase","change the shipping address","update my delivery address"))]


def augmented(x):
    return hstack([x,csr_matrix(np.ones((x.shape[0],1)))],format="csr")


def ridge(x,y):
    gram = (x@x.T).toarray()
    gram[np.diag_indices_from(gram)] += 4
    coef = cho_solve(cho_factor(gram),y)
    w = x.T@coef
    error = float(np.max(np.abs(x.T@(x@w-y)+4*w)))
    require(error<1e-9,"normal equations")
    return w,coef,error


def rounded(z,w):
    scaled = z.copy()
    scaled.data = np.rint(z.data*Q)
    x = scaled.astype(np.int64)
    require(np.abs(w).max()<=8 and abs(z.data).max()<=1,"bound")
    u = np.rint(w*Q).astype(np.int64)
    b = int(np.diff(x.indptr).max())*Q*int(np.abs(u).max())
    require(b<2**63,"signed accumulation")
    q = x@u
    return np.sign(q)*(np.abs(q)//Q),dict(accumulator=b,bytes=w.size*4,
                                            active=int(np.count_nonzero(u)),width=len(w))


def margin(scores):
    return scores[:,1]-np.delete(scores,1,axis=1).max(axis=1)


def decisions(scores,split=512):
    require(scores.shape[1]==27 and 0<split<len(scores),"calibration")
    cal,query = scores[:split],scores[split:]
    cut = cutoff(classify(cal,0)[1])
    direct = classify(query,0)[0]
    filtered = classify(query,cut)[0]
    level = int(margin(cal).max())
    proposed = np.where((filtered==1)&(margin(query)<=level),3,filtered)
    return dict(direct=direct,filtered=filtered,primary=proposed),dict(outside=cut,cancel=level)


def cohort(dev):
    cal = sorted((r for r in dev if label(r[1])==3),key=lambda r:root(["gate-cal",r[0]]))[:512]
    skip = set(cal)
    available = [r for r in dev if r not in skip]
    names = list(LABELS)+sorted({k for _,k in available if k not in LABELS})
    idx = sum((sorted([i for i,(_,c) in enumerate(available) if c==k],
                  key=lambda i:root(["gate-train",available[i][0]]))[:64] for k in names),[])
    require(len(cal)==512 and len(names)==27 and len(set(idx))==1728,"cohort")
    y = np.eye(27)[[names.index(available[i][1]) for i in idx]]
    return available,idx,y,cal


def vocabulary():
    return FeatureUnion([("words",TfidfVectorizer(ngram_range=(1,2),max_features=8192)),
                        ("chars",TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),max_features=8192))])


def train(dev,texts):
    available,idx,y,cal = cohort(dev)
    extra = [norm(x) for x in [*REQUESTS["conflicting"],*DENIALS]]
    start = time.perf_counter_ns()
    vec = vocabulary()
    x = normalize(vec.fit_transform([s for s,_ in available])[idx])
    z = normalize(vec.transform([s for s,_ in cal]+texts+extra))
    centroid = z@normalize(np.asarray(x.T@y).T).T
    u,v = augmented(x),augmented(z)
    setup = time.perf_counter_ns()
    w,coef,error = ridge(u,y)
    fitted = time.perf_counter_ns()
    raw = v@w
    for i in range(0,len(raw),256):
        alt = (v[i:i+256]@u.T)@coef
        require(np.allclose(alt,raw[i:i+256],atol=1e-11,rtol=0),"score disagreement")
    measured = time.perf_counter_ns()
    signed,stats = rounded(v,w)
    end = time.perf_counter_ns()
    out,cuts = decisions(signed)
    before,_ = decisions(raw*Q)
    # Recompute the real-valued threshold for an unrounded control.
    cal,query = raw[:512],raw[512:]
    high = float(np.sort(classify(cal,0)[1])[487])
    before["filtered"] = classify(query,max(0,high))[0]
    before["primary"] = np.where((before["filtered"]==1)&
            (margin(query)<=margin(cal).max()),3,before["filtered"])
    drift = {k:int((out[k][:len(texts)]!=before[k][:len(texts)]).sum()) for k in out}
    out["centroid"] = classify(centroid[512:],0)[0]
    stress = {}
    for k,value in out.items():
        small = value[len(texts):]
        c = small[:4]
        changes = int(np.isin(small[4:],[1,2]).sum())
        stress[k] = dict(denials=int(len(small)-4),suggested_change=changes,passed=not changes,
                         conflicts=c.tolist(),correct=int((c==[0,1,2,3]).sum()))
    measurements = dict(prepare_ns=setup-start,fit_ns=fitted-setup,score_audit_ns=measured-fitted,
                        quantized_eval_ns=end-measured)
    return ({k:v[:len(texts)] for k,v in out.items()},stress,dict(stats,cuts=cuts,
            drift=drift,normal_residual=error,rows=len(idx)),measurements)
