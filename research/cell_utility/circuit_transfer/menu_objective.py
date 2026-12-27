"""Cross two initialization rules and three objectives for the same public projections."""
from pathlib import Path
import json
import os
import sys
import numpy as np
import menu_three as t

m,check = t.m,t.m.check
SUPPORT = ("ms","msq","labels","labels_ms","labels_msq")
INITIAL = ("zero","column")
LOSS = ("ridge","square","ce")


def loss(w,x,y,kind):
    a,b,c = w
    h = np.tanh(x@a)
    logits = h@b+c
    target = np.eye(len(c))[y]
    if kind=="ce":
        s = logits-logits.max(axis=1,keepdims=True)
        z = np.exp(s).sum(axis=1,keepdims=True)
        value = (np.log(z).sum()-np.sum(s*target))/len(y)
        d = (np.exp(s)/z-target)/len(y)
    else:
        d = logits-target
        value = np.sum(d*d)/2
    gh = d@b.T*(1-h*h)
    grads = [x.T@gh,h.T@d,d.sum(axis=0)]
    if kind=="ridge":
        value += 2*sum(float((u*u).sum()) for u in w)
        grads = [g+4*u for g,u in zip(grads,w,strict=True)]
    return float(value),grads


def fit(x,y,k,ids,init,kind):
    u = x[ids]
    target = y[ids]
    rng = np.random.default_rng(9300)
    h = x.shape[1]-int(init=="zero")
    a = rng.normal(size=(h,32))/np.sqrt(h)
    if init=="zero":
        a = np.vstack((a,np.zeros(32)))
    weights = [a,rng.normal(size=(32,k))/np.sqrt(32),np.zeros(k)]
    mu,nu = [[np.zeros_like(v) for v in weights] for _ in (0,1)]
    for i in range(1,81):
        _,grads = loss(weights,u,target,kind)
        for j,g in enumerate(grads):
            mu[j] = .9*mu[j]+.1*g
            nu[j] = .999*nu[j]+.001*g*g
            weights[j] -= .02*(mu[j]/(1-.9**i))/(np.sqrt(nu[j]/(1-.999**i))+1e-8)
    a,b,c = weights
    return np.tanh(x[m.DEV:]@a)@b+c


def generate(data):
    panel = data["massive_panel"]
    ids,lang,y = m.layout(panel)
    owner = np.array(panel["owners"])
    menus = [np.flatnonzero(owner==k) for k in range(18)]
    actions = {}
    for k in "msq":
        x,z = m.teacher(data,k,menus)
        actions[k] = z[1][:m.N]
        if k=="m":
            primary = x
    features = {"m":primary,"e":np.column_stack((m.unpack(data,"e","features")/31,np.ones(m.SIZE)))}
    raw = {}
    for mode in SUPPORT:
        src = mode.split("_")[-1] if mode!="labels" else ""
        a,b = np.zeros((2,m.DEV),dtype=bool)
        for k in src:
            a[:m.N] |= owner[actions[k]]==owner[y[:m.N]]
            b[:m.N] |= actions[k]==y[:m.N]
        if mode.startswith("labels"):
            a[m.N:] = b[m.N:] = True
        first,second = map(np.flatnonzero,(a,b))
        for key,x in features.items():
            for init in INITIAL:
                for kind in LOSS:
                    head = "/".join([mode,key,init,kind])
                    score = fit(x,y[:m.DEV],60,second,init,kind)
                    raw[head+"/flat"] = m.top(score)
                    for route,rows in [("step",first),("whole",second)]:
                        bias = fit(x,owner[y[:m.DEV]],18,rows,init,kind)
                        raw[head+"/"+route] = m.compose(bias,score,owner)
    return raw,y[m.DEV:],lang[m.DEV:]


def report(base,extra,seal=None):
    raw,truth,lang = generate(t.inputs(base,extra))
    encoded = {k:v.tolist() for k,v in raw.items()}
    signature = m.digest(encoded)
    if seal:
        with seal.open("xb") as f:
            f.write(m.encode(encoded))
            f.flush()
            os.fsync(f.fileno())
    previous = json.loads((m.HOME/"menu_three.json").read_bytes())
    scores = {}
    for name,action in raw.items():
        group,enc,init,kind,route = name.split("/")
        hit = action==truth
        counts = [int(hit[lang==k].sum()) for k in range(10)]
        if init=="zero" and kind=="ridge":
            check(counts==previous["results"][group][enc]["scores"]["adam_"+route],"earlier BP")
        scores[name] = counts
    for f,expect in [("m",322),("e",347)]:
        check(sum(scores["msq/"+f+"/column/ce/flat"][4:])==expect,"upstream")
    return dict(scores=scores,digest=signature,decisions=len(truth)*len(scores),production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
