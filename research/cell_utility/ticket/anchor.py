"""Online introduction of previously unobserved tool families on disclosed traces."""
from pathlib import Path
import json
import sys

import numpy as np
from threadpoolctl import threadpool_limits
from .source import need, K, NAMES, get, inputs
from .score import group, summarize, masks, HERE
from .fit import bp, hidden, digest, SEEDS, bias
from .stream import measured, fresh

FIRST = 7
EDITS = dict(soft=(.25,1), none=(0,1), unit=(1,1), boost=(.25,4), pooled=(1,1))


def features(part):
    x,t = inputs(part,0)
    x[:,0] += x[:,FIRST:K].sum(axis=1).astype(x.dtype)
    x[:,FIRST:K] = 0
    need(np.all(x[:,:K].sum(axis=1)<=1) and np.max(t)<K)
    return x.astype(float),t,part["offset"]


def old_only(y,o):
    return ~np.logical_or.reduceat(y>=FIRST,o[:-1])


def dataset(root):
    need([i for i,s in enumerate(NAMES) if s.startswith("resolve_")]==list(range(FIRST,K)))
    for name,repo in [("train","train"),("test","holdout")]:
        need(json.loads((root/name/"manifest.json").read_bytes())==json.loads((HERE/(repo+".json")).read_bytes()))
    prior = []
    seen,all_keys = set(),set()
    blocks,panels = {},{}
    for j in range(16):
        part = get(root,j)
        x,y,o = features(part)
        keys = part["keys"]
        if j<8:
            keep = old_only(y,o)
            mask = np.repeat(keep,np.diff(o))
            prior.append((x[mask],y[mask]))
            need(np.max(prior[-1][1])<FIRST)
            seen.update(keys[keep])
        else:
            blocks[j] = (x,y)
            panels[j] = [((x,y,o),masks(seen,keys))]
            seen.update(keys)
        all_keys.update(keys)
    panels[16] = []
    for j in range(16,20):
        part = get(root,j)
        keep = masks(all_keys,part["keys"])
        panels[16].append((features(part),keep))
        all_keys.update(part["keys"])
    need(sum(int(m.sum()) for _,m in panels[16])==4700)
    return prior,blocks,panels


def weights(y,factor):
    return 1+(factor-1)*(y>=FIRST)


def moment(b,data,factor):
    x,y = data
    h = hidden(x,b)
    if factor==1:
        return h.T@h, h.T@np.eye(K)[y]
    a = h*weights(y,factor)[:,None]
    return a.T@h, a.T@np.eye(K)[y]


class Edit:
    def __init__(self,model,prior,mode):
        self.b,w = model
        self.mode = mode
        alpha,self.factor = EDITS[mode]
        self.a = np.eye(len(w))*64
        self.c = np.zeros_like(w)
        self.seen = set()
        if mode=="pooled":
            self.a[-1,-1] = 0
        if alpha:
            for data in prior:
                g,z = moment(self.b,data,1)
                self.a += alpha*g
                if mode=="pooled":
                    self.c += z
        if mode!="pooled":
            self.c = self.a@w

    def update(self,source,data):
        need(source not in self.seen)
        g,z = moment(self.b,data,self.factor)
        a,c = self.a+g, self.c+z
        w = np.linalg.solve(a,c)
        need(np.isfinite(w).all())
        self.a,self.c = a,c
        self.seen.add(source)
        return self.b,w


def audit(base,prior,blocks,mode,editor,candidate):
    # Reassemble all normal equations in one batch, independent of the edit loop.
    b,w = base
    alpha,factor = EDITS[mode]
    def stack(data):
        y = np.concatenate([v for _,v in data])
        a = hidden(np.vstack([x for x,_ in data]),b)
        return a,y
    h0,y0 = stack(prior)
    new,t = stack(blocks)
    d = weights(t,factor)[:,None]
    p = np.eye(len(w))*64
    a = p+alpha*(h0.T@h0)
    if mode=="pooled":
        a[-1,-1] -= 64
        c = h0.T@np.eye(K)[y0]
    else:
        c = a@w
    a += new.T@(d*new)
    c += new.T@(d*np.eye(K)[t])
    need(np.array_equal(editor.a,a))
    need(np.max(np.abs(editor.c-c))<1e-8)
    check = np.linalg.solve(a,c)
    diff = float(np.max(abs(candidate[1]-check)))
    residual = float(np.max(abs(a@candidate[1]-c)))
    need(diff<1e-9 and residual<1e-7)
    return [diff,residual]


def weighted_step(base,block,seed,i,factor):
    params = tuple(a.copy() for a in base)
    b,w = params
    x,t = block
    y = np.eye(K)[t]
    u,v = ([np.zeros_like(z) for z in params] for _ in range(2))
    idx = np.random.default_rng([seed,i]).permutation(len(t))
    for step,start in enumerate(range(0,len(t),512),1):
        j = idx[start:start+512]
        h = np.tanh(x[j]@b)
        a = bias(h)
        r = (a@w-y[j])*weights(t[j],factor)[:,None]
        db = x[j].T@((r@w[:-1].T)*(1-h*h))/len(j)
        dw = a.T@r/len(j)
        for z,m,q,g in zip(params,u,v,(db,dw),strict=True):
            m *= .9
            m += .1*g
            q *= .999
            q += .001*g*g
            z -= .003*(m/(1-.9**step))/(np.sqrt(q/(1-.999**step))+1e-8)
    return params


def table(p,panel,closed):
    b,w = p
    rows = []
    for (x,y,o),mask in panel:
        out = hidden(x,b)@w
        pred = out[:,:(FIRST if closed else K)].argmax(axis=1)
        z = [group(y,pred,o),old_only(y,o)]
        for j in range(FIRST,K):
            for v in (y==j, (pred==j)&(y==j), (pred==j)&(y!=j)):
                z.append(np.add.reduceat(v.astype(int),o[:-1]))
        rows.append(np.column_stack(z)[mask])
    return np.vstack(rows)


def score(a):
    old = a[:,7]>0
    data = dict(all=summarize(a[:,:7]),legacy=summarize(a[old,:7]),novel=summarize(a[~old,:7]))
    data["requested"],data["correct"],data["false"] = a[:,8:].sum(axis=0).reshape(3,3).T.tolist()
    need(sum(data["correct"])<=data["novel"]["api_correct"])
    return data


def compare(result,timing):
    x = result["soft"]
    baseline = result["once"]
    prior = result["closed"]["legacy"]
    n = prior["rows"]
    checks = dict(covered=min(x["correct"])>0,
                  noninferior=sum(x["correct"])>=sum(baseline["correct"]),
                  protected=(prior["complete"]-x["legacy"]["complete"])*100<=n,
                  complete=x["all"]["complete"]>=baseline["all"]["complete"],
                  faster=timing["soft"][0]<timing["once"][0])
    return dict(checks=checks,passed=all(checks.values()))


def run(prior,blocks,panels,seed):
    base,setup = measured(lambda:bp(prior,seed))
    models = {k:base for k in ["closed","open","once","eight","four",*EDITS]}
    editors,cost = {}, {k:{} for k in models}
    for k in EDITS:
        editors[k],cost[k]["scan"] = measured(lambda:Edit(base,prior,k))
    history,online,errors = {},{k:[] for k in models},{}
    for i in range(8,17):
        history[i] = {}
        for k,p in models.items():
            a = table(p,panels[i],k=="closed")
            history[i][k] = dict(digest=digest(p),**score(a))
            if i<16:
                online[k].append(a)
        if i==16:
            break
        jobs = list(EDITS)+["once","eight","four"]
        start = (seed+i)%len(jobs)
        for k in jobs[start:]+jobs[:start]:
            def fit():
                if k in EDITS:
                    return editors[k].update(i,blocks[i])
                if k=="four":
                    return weighted_step(models[k],blocks[i],seed,i,4)
                return fresh(models[k],blocks[i],seed,i,epochs=1 if k=="once" else 8)
            models[k],cost[k][str(i)] = measured(fit)
        errors[i] = {k:audit(base,prior,[blocks[j] for j in range(8,i+1)],k,editors[k],models[k])
                     for k in EDITS}
    pooled = {k:score(np.vstack(a)) for k,a in online.items()}
    totals = {k:[sum(v[j] for v in rows.values()) for j in (0,1)] for k,rows in cost.items()}
    gate = compare(history[16],totals)
    return dict(batches=history,pooled=pooled,audit=errors),dict(setup=setup,parts=cost,total=totals,gate=gate)


def evaluate(root):
    prior,blocks,panels = dataset(root)
    scores,costs = {},{}
    for seed in SEEDS:
        scores[seed],costs[seed] = run(prior,blocks,panels,seed)
        print("audited",seed,file=sys.stderr,flush=True)
    return dict(records=scores,prior_rows=sum(len(y) for x,y in prior)),costs


if __name__=="__main__":
    with threadpool_limits(limits=1):
        s,t = evaluate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(t,indent=2,sort_keys=True)+"\n")
    print(json.dumps(s,sort_keys=True,separators=(",",":")))
