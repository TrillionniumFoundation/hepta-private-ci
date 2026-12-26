"""Causal shared binary features and a soft preservation quadratic. No tool execution."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256

import numpy as np

from episode_solve import factor, maximum, rank
from grow_trial import dump
from teachers import NAMES, prefix, require
from tele_data import ACTIONS, CUES, TOPICS

OLD_KEYS = ("airline","retail",TOPICS[0])
SCENES = OLD_KEYS[:2]+TOPICS
ALPHAS = dict(prior=0., soft=1/16, pooled=1.)
CHECKPOINTS = (0,8,32,128,512)
LABELS = ("frozen", "local", "raw", *ALPHAS)
RULES = ("reply", "tool", "role")
D = 24
BATCH = 8


def category(name):
    if name == "reply":
        return 0
    if name.startswith(("get_", "list_", "search_", "find_")):
        return 1
    if name == "calculate":
        return 2
    if name.startswith(("book_", "cancel_", "send_", "update_", "exchange_", "modify_",
                        "return_", "enable_", "disable_", "refuel_", "resume_", "suspend_")):
        return 3
    if name == "transfer_to_human_agents":
        return 4
    raise ValueError("unmapped tool")


def shared(raw, domain):
    require(raw.ndim==2 and raw.shape[1]==65 and (raw[:,-1]==1).all()
            and np.isin(raw, (0,1)).all(), "raw features")
    actions, cues = (ACTIONS,CUES) if domain=="telecom" else (prefix.ACTIONS[domain],prefix.CUES)
    mapping = [category(k) for k in actions]
    if domain=="telecom":
        mapping.append(5)
    last, seen = raw[:,8:24], raw[:,24:40]
    require(not last[:,len(mapping):].any() and not seen[:,len(mapping):].any()
            and (last.sum(1)<=1).all() and (last<=seen).all() and
            (last[:,0]==raw[:,7]).all(), "prefix state")
    projector = np.zeros((16,6),np.int64)
    projector[np.arange(len(mapping)),mapping] = 1
    keys = raw[:,40:64]
    selected = keys[:,[cues.index(k) for k in ("yes","help","payment")]]
    out = np.column_stack([raw[:,:7],last@projector,(seen@projector)>0,keys.any(1),selected,raw[:,-1]])
    require(out.shape==(len(raw),D) and np.isin(out,(0,1)).all(), "common feature space")
    return out.astype(np.int64)


def weights(rows, clusters, support):
    # Every covered cluster gets equal weight. Inside each, split among covered tasks, then rows.
    by_task = Counter(row.source for row,ok in zip(rows,support,strict=True) if ok)
    by_cluster = Counter(clusters[k] for k in by_task)
    groups = defaultdict(list)
    for j,row in enumerate(rows):
        if support[j]:
            den = len(by_cluster)*by_cluster[clusters[row.source]]*by_task[row.source]
            groups[den].append(j)
    require(sum(Q(len(x),d) for d,x in groups.items())==1,"metric weights")
    return tuple((d,np.array(indices)) for d,indices in groups.items())


@dataclass
class Panel:
    raw: np.ndarray
    x: np.ndarray
    y: np.ndarray
    sample: tuple
    group: dict

    def measure(self, model):
        if isinstance(model,str):
            require(model in RULES,"control")
            pred = self.x[:,0] == 0 if model=="role" else np.full(len(self.y),model=="tool")
        else:
            matrix = self.x if model.shape==(D,) else self.raw
            require(model.shape==(matrix.shape[1],) and model.dtype==np.int64,"head")
            pred = matrix@model>0
        hit = pred == (self.y>0)
        result = {k:sum(Q(int(hit[g].sum()),d) for d,g in groups) for k,groups in self.group.items()}
        result.update(hits=int(hit.sum()), n=len(hit))
        return result


def panel(study, name, split):
    examples = study.collect(name,split,successful=split==0)
    ids = tuple(r.sample for r in examples)
    require(len(ids)==len(set(ids)) and all(r.teacher==name for r in examples), "rows")
    raw = np.array([(*r.x,1) for r in examples],np.int64)
    x = shared(raw,study.domain)
    y = np.array([1 if r.y else -1 for r in examples],np.int64)
    masks = dict(full=np.ones(len(y),bool),tools=y>0,reply=y<0)
    group = {k:weights(examples,study.cluster,support) for k,support in masks.items()} if split==2 else {}
    return Panel(raw,x,y,ids,group)


def panels(material,split):
    return {(k,i):panel(study,name,split) for k,study in material.items()
            for i,name in enumerate(NAMES)}


def roles(scene, held, pilot):
    require(scene in SCENES and held!=pilot and all(i in range(4) for i in (held,pilot)), "assignment")
    old = [t for t in OLD_KEYS if t!=(TOPICS[0] if scene in TOPICS else scene)]
    keys = tuple((t,i) for t in old for i in range(4) if i not in (held,pilot))
    require(len(keys)==4 and all(k!=scene for k,_ in keys),"domains")
    return keys,(scene,pilot),(scene,held)


def prep(train, scene, held, pilot):
    old, key, _ = roles(scene,held,pilot)
    ids = [sid for k in (*old,key) for sid in train[k].sample]
    require(len(ids)==len(set(ids)), "training overlap")
    z = np.vstack([train[k].x for k in old]).astype(float)
    t = np.concatenate([train[k].y for k in old]).astype(float)
    p = train[key]
    return z,t,p.x.astype(float),p.y.astype(float),p.raw.astype(float),sha256(dump(ids)).hexdigest()


def quantize(w):
    require(np.isfinite(w).all() and maximum(w)<=8,"head range")
    return np.rint(w*prefix.Q).astype(np.int64)


def stream(g0,w0,x,y,alpha):
    require(alpha>=0 and len(x)>max(CHECKPOINTS) and len(x)==len(y),"schedule")
    a0 = 4*np.eye(len(w0))+alpha*g0
    b0 = a0@w0
    a,b = a0.copy(),b0.copy()
    p,w = factor(a,np.eye(len(w0))),w0.copy()
    visited, history, penalties = {0:quantize(w0)}, [], []
    peak = res = diff = nq = 0
    for i in range(0,len(x),BATCH):
        u,v = x[i:i+BATCH],y[i:i+BATCH]
        a += u.T@u
        b += u.T@v
        p,w = rank(u,v,p,w)
        direct = factor(a,b)
        e = maximum(w-direct)
        r = max(maximum(a@w-b),maximum(a@direct-b))
        require(e<=1e-7 and r<=1e-7,"recursion")
        q, check = quantize(direct),quantize(w)
        nq += int((q!=check).sum())
        diff = max(diff, int(abs(q-check).max()))
        history.append(q.astype("<i8").tobytes())
        delta = direct-w0
        penalties.append(float(delta@g0@delta))
        peak,res = max(peak,e),max(res,r)
        n = i+len(u)
        if n in CHECKPOINTS or n==len(x):
            visited[n] = q
    i = (len(history)//2)*BATCH
    u,v = x[i:i+BATCH],y[i:i+BATCH]
    minus,wminus = rank(u,v,p,w,-1)
    xx,yy = np.delete(x,np.s_[i:i+BATCH],axis=0),np.delete(y,np.s_[i:i+BATCH],axis=0)
    ma,mb = a0+xx.T@xx,b0+xx.T@yy
    exact = factor(ma,mb)
    err = maximum(wminus-exact)
    eye = maximum(ma@minus-np.eye(len(w0)))
    require(err<=1e-7 and eye<=1e-7 and diff<=1,"delete")
    report = dict(batches=len(history),max_error=peak,max_residual=res,disagree=nq,qdiff=diff,
                  delete_error=err,inverse_error=eye,delete_q=int((quantize(exact)!=quantize(wminus)).sum()),
                  digest=sha256(b"".join(history)).hexdigest(),remove=i)
    return visited,np.array(penalties),report


def fit(z,t,x,y,raw,fingerprint):
    g,h = z.T@z,z.T@t
    w0 = factor(g+4*np.eye(D),h)
    runs = {k:stream(g,w0,x,y,v) for k,v in ALPHAS.items()}
    checks = [*CHECKPOINTS,len(x)]
    a,b,c = [u[1] for u in runs.values()]
    require((a+1.e-8>=b).all() and (b+1.e-8>=c).all(),"anchor monotonicity")
    models, hashes = {}, []
    for n in checks:
        local = lambda m: quantize(factor(m.T@m+4*np.eye(m.shape[1]),m.T@y[:n]))
        row = dict(frozen=quantize(w0),local=local(x[:n]),raw=local(raw[:n]))
        row.update({k:u[0][n] for k,u in runs.items()})
        pooled = factor(g+4*np.eye(D)+x[:n].T@x[:n],h+x[:n].T@y[:n])
        require(np.array_equal(row["pooled"],quantize(pooled)),"pool anchor")
        models[n if n!=len(x) else "all"] = row
        hashes.extend(w.astype("<i8").tobytes() for w in row.values())
    return models,dict(old=len(t),new=len(y),training=fingerprint,heads=sha256(b"".join(hashes)).hexdigest(),
                       results={k:r[-1] for k,r in runs.items()},final_drift=[v[-1] for v in (a,b,c)])
