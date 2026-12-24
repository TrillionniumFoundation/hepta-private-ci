"""Disentangle how conditional weights and the initial reference affect decisions."""
import os
os.environ.update(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
import argparse
from fractions import Fraction as F
from itertools import product
from math import exp,fsum,log
from pathlib import Path
import io
import json
import time
import zipfile

import numpy as np
from saved import check, decode, quality
from prepare import BANK, BANK_JSON, bound
from partitions import dataset, feedback, C, N, SLOTS
from residual import text_options

FEATURES = ("uniform","embedding","coverage","both")
RISK = ("mean","gain","absolute")


def batch(train,test,distance,scores,same,confidence):
    idx = np.arange(len(train))[:,None]
    q = np.stack([scores[:,:,m,SLOTS[:,m]] for m in range(4)],axis=-1)
    loss = C-(q.sum(-1)/8+q.min(-1)/2)
    te = np.exp(loss[idx,test])
    tr = loss[idx,train]
    a = distance[test[:,:,None],train[:,None,:]]
    b = 64*(confidence[idx,test,None]-confidence[idx,train][:,None,:])**2
    results = {"stochastic":{},"expanded":{}}
    for feat,risk in product(FEATURES,RISK):
        d = (a if feat in ("both","embedding") else 0)+(b if feat in ("both","coverage") else 0)
        w = np.exp(-d) if feat!="uniform" else np.ones_like(a)
        w /= w.sum(-1,keepdims=True)
        signal = {"mean":tr, "gain":np.exp(tr-tr[:,:,:1]), "absolute":np.exp(tr)}[risk]
        est = w@signal
        results["stochastic"][feat,risk] = feedback(est,te,same[idx,test])
        results["expanded"][feat,risk] = np.take_along_axis(te,est.argmin(2)[:,:,None],axis=2)[:,:,0]
    return results


def scalar_data(bank,media):
    sets = []
    with zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK))) as z:
        cases = json.loads(bound(z.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
        for i,p in enumerate(cases):
            def get(row):
                return bound(z.read(row["name"]),row["sha256"])
            initial = get(p["inputs"][0])
            truth = get(p["targets"][0])
            embedding = np.frombuffer(get(p["embedding"]),"<f4").astype(float)
            val,twins = [],[]
            with zipfile.ZipFile(media/f"media_{i:02d}.zip") as pack:
                for m in range(1,4):
                    t = decode(m,get(p["targets"][m]))
                    x = [pack.read(f"m{m}_v{k}") for k in range(3)]
                    val.append([quality(m,decode(m,raw),t) for raw in x])
                    twins.append(x[1]==x[2])
            sets.append((initial,truth,embedding,val,twins))
    return sets


def scalar_record(sets,train,i):
    draft,truth,e,q,same = sets[i]
    proposals,confidence = text_options(draft,[sets[j][1] for j in train if j!=i])
    scores = [[quality(0,t,truth) for t in proposals]]+q
    twins = [proposals[1]==proposals[2]]+same
    def outcome(slots,depth,fee):
        v = [t[k] for t,k in zip(scores,slots)]
        u = sum(v)/8+min(v)/2-F(32+8*(depth>0)+fee+(depth<2),256)
        return exp(-float(u))
    z = [outcome([0]*4,0,0)]
    prices = [4,8,8,16]
    first = []
    for m,s in product(range(4),(1,2)):
        x = [0]*4
        x[m] = s
        first.append(x)
        z.append(outcome(x,1,prices[m]))
    for i,x in enumerate(first):
        for m,s in product(range(4),(1,2)):
            y = x.copy()
            y[m] = 2 if x[m] else s
            z.append(outcome(y,2,prices[i//2]+prices[m]))
    return z,confidence,twins,e


def scalar_choice(donors,case):
    actual,c,same,e = case
    weights = [exp(-fsum((e-r[3])**2)/4-64*(r[1]-c)**2) for r in donors]
    predicted = [fsum(w*r[0][k] for w,r in zip(weights,donors))/fsum(weights) for k in range(73)]
    # Build a complete policy tree before touching the value of its chosen outcome.
    choices = []
    for m,s in product(range(4),(0,1)):
        a = 2*m+1+s
        info = (2*m+1,2*m+2) if same[m] else (a,)
        options = [fsum(predicted[j] for j in info)/len(info)]
        for b in range(4):
            if b==m and (s or same[m]):
                options.append(float("inf"))
            else:
                options.append(fsum(predicted[j*8+2*b+1+t] for j,t in product(info,(0,1)))/(2*len(info)))
        best = options.index(min(options))
        choices.append((options[best],[a] if best==0 else [8*a+2*best-1,8*a+2*best]))
    root = [predicted[0]]+[(choices[2*m][0]+choices[2*m+1][0])/2 for m in range(4)]
    j = root.index(min(root))
    if j==0:
        result = actual[0]
    else:
        result = fsum(fsum(actual[t] for t in leaves)/len(leaves)
                      for _,leaves in choices[2*j-2:2*j])/2
    return result,actual[predicted.index(min(predicted))]


def contrast(a,b):
    d = a-b
    return dict(mean=float(d.mean()),minimum=float(d.min()),maximum=float(d.max()),
                wins=int((d>1e-12).sum()),losses=int((d< -1e-12).sum()),
                ties=int((abs(d)<=1e-12).sum()),original=float(d[-1]))


def summarize(cells):
    ce = {k:-np.log(v.mean(1)) for k,v in cells.items()}
    means = {a:{b:float(ce[a,b].mean()) for b in RISK} for a in FEATURES}
    effects = {}
    for risk in RISK:
        a,b,c,d = (ce[f,risk] for f in FEATURES)
        effects[risk]=dict(embedding=float(((b-a+d-c)/2).mean()),
                           coverage=float(((c-a+d-b)/2).mean()),
                           interaction=float((d-b-c+a).mean()),total=float((d-a).mean()))
    return dict(mean_fold=means,feature_effects=effects,
                mixture={f:{r:-log(float(cells[f,r].mean())) for r in RISK} for f in FEATURES},
                comparisons={f:{a+"_minus_"+b:contrast(ce[f,a],ce[f,b])
                                 for a,b in (("absolute","mean"),("gain","mean"),("absolute","gain"))}
                             for f in FEATURES})


def experiment(bank,media):
    start = time.monotonic()
    tr,te,d,q,s,c = dataset(bank,media)
    data = [batch(tr[k:k+256],te[k:k+256],d,q[k:k+256],s[k:k+256],c[k:k+256])
            for k in range(0,N,256)]
    arms = ["stochastic","expanded"]
    all_cells = {menu:{key:np.concatenate([x[menu][key] for x in data])
                  for key in product(FEATURES,RISK)} for menu in arms}
    sets = scalar_data(bank,media)
    largest,individual = 0.,0.
    indices = np.linspace(0,N-1,16,dtype=int)
    for f in indices:
        rows = [scalar_record(sets,tr[f],i) for i in range(16)]
        donors = [rows[i] for i in tr[f]]
        ref = np.array([scalar_choice(donors,rows[i]) for i in te[f]])
        for j,menu in enumerate(arms):
            actual = all_cells[menu]["both","absolute"][f]
            largest = max(largest,abs(log(float(actual.mean()))-log(float(ref[:,j].mean()))))
            individual = max(individual,float(np.max(abs(np.log(actual)-np.log(ref[:,j])))))
    check(individual<2e-13,"scalar reference")
    result = {k:summarize(v) for k,v in all_cells.items()}
    result.update(folds=N,verification=dict(folds=indices.tolist(),participants=16,
                  payoff_rows=16*16*73,compared_decisions=16*8*2,max_fold_error=largest,
                  max_conditional_error=individual),wall_seconds=time.monotonic()-start)
    return result


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for k in ("bank","media","result"):
        ap.add_argument(k,type=Path)
    a = ap.parse_args()
    with a.result.open("x") as f:
        print(json.dumps(experiment(a.bank,a.media),sort_keys=True,indent=2,allow_nan=False),file=f)
