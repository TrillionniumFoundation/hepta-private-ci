"""Evaluate the frozen service selectors and timing gates without using active-frame hints."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from dialogue_data import fingerprint,make,record
from lexical_eval import frozen,summarize
from lexical_fit import clock,predict
from moment import evaluate
from moment_eval import recover
from method_data import NONE,OUT,MULTI,build,directory,join,relation,sha
from method_fit import LOCK
from method_model import MODELS,score
from method_stage import sources
from prefix import HERE,require

PINS = ["efc3ce55477bd79df12463f246cfa78590616277d301de72d80c670d32cc9df8","d16901bfc18fff3395a10bfe66b2c1aa34dbe7c81a98c0d180751e7d902772d7"]
SPECTRAL = "scaled_spectral_relu_joint"
GATES = ("logistic512","bp",SPECTRAL)
KEYS = ("method_eval.py","lexical_eval.py","moment_eval.py","moment.py",
        "dialogue_results.json","lexical_eval1.json","moment_eval1.json")


def reopen(work):
    fits,versions = [],[]
    for n,pin in enumerate(PINS,1):
        raw = (HERE/f"method_fit{n}.json").read_bytes()
        require(sha256(raw).hexdigest()==pin,"fit identity")
        report = json.loads(raw)
        report.pop("ns")
        require(report["source"]==sources(LOCK) and set(report["methods"])==set(MODELS),"source")
        fits.append(report)
        models = {}
        expected = set()
        with np.load(work/f"method{n}.npz",allow_pickle=False) as f:
            for name,item in report["methods"].items():
                chosen = max(item["history"],key=lambda t:t["correct"])
                require(item["selected"]==chosen,"selection")
                names = [f"{name}_{j}" for j in range(len(chosen["parameters"]))]
                p = [f[k] for k in names]
                require([sha(a) for a in p]==chosen["parameters"],"parameters")
                expected.update(names)
                models[name] = p
            require(set(f.files)==expected,"extra parameters")
        versions.append(models)
    require(fits[0]==fits[1],"independent training")
    return versions[0]


def gate_controls(panel,work):
    prior,params = frozen(work)
    m = recover(work)
    reports = [json.loads((HERE/(k+"_eval1.json")).read_text())["methods"] for k in ("lexical","moment")]
    x = panel.wide.astype(float)
    z = {}
    for name in GATES:
        if name==SPECTRAL:
            p,mode,t = m[name]
            z[name] = evaluate(x,p,mode)>=t/100
            earlier = reports[1][name]
        else:
            z[name] = predict(name,x,params[name,"picked"])>=prior[name]["chosen"]["threshold"]/100
            earlier = reports[0][name]["readout"]
        require(earlier==summarize(panel,z[name]),"gate identity")
    return z


def timeline(group,depth):
    n = int(group.max())+1
    require(len(group)==len(depth) and np.min(depth)==0 and np.min(group)==0,"time index")
    seen = np.zeros(n,int)
    out = []
    for turn in range(int(depth.max())+1):
        ids = np.flatnonzero(depth==turn)
        require(len(ids)>0 and len(np.unique(group[ids]))==len(ids) and
                np.all(seen[group[ids]]==turn),"causal batches")
        seen[group[ids]] += 1
        out.append(ids)
    require(np.all(seen>0),"gaps")
    return out


def replay(base,rel,group,depth,p,gate=None,history=None):
    require((gate is None)!=(history is None),"choose one history")
    scores = np.empty(base.shape[:2],np.int64)
    prev = np.full(int(group.max())+1,NONE,int)
    observed = np.empty(len(base),np.int32)
    for rows in timeline(group,depth):
        for start in range(0,len(rows),512):
            ix = rows[start:start+512]
            used = prev[group[ix]] if history is None else history[ix]
            observed[ix] = used
            raw = join(base[ix],rel,used)
            scores[ix] = score(raw,p)
            if history is None:
                here = ix[gate[ix]]
                prev[group[here]] = scores[here].argmax(axis=1)
    return scores,observed


def first_calls(call,group):
    first = np.zeros(len(group),bool)
    _,which = np.unique(group[call],return_index=True)
    first[np.flatnonzero(call)[which]] = True
    return first


def stats(data,known,scores,prev,gate):
    y,group = data.label,data.group
    call = y!=NONE
    skipped = ~call
    identified = y>=0
    n = int(group.max())+1
    rank = np.argsort(-scores,axis=1,kind="stable")
    pred = rank[:,0]
    top = pred==y
    three = (rank[:,:3]==y[:,None]).any(axis=1)
    tie = (scores==scores.max(axis=1,keepdims=True)).sum(axis=1)>1
    backwards = scores.shape[1]-1-scores[:,::-1].argmax(axis=1)
    labels = np.maximum(y,0)
    svc = np.array([a.service for a in data.catalog])
    met = np.array([a.method for a in data.catalog])
    seen = identified&np.isin(svc[labels],sorted(known))
    first = first_calls(call,group)
    service = identified&(svc[labels]==svc[pred])
    method = identified&(met[labels]==met[pred])
    decision = np.where(gate,pred,NONE).astype(np.int32)
    ok = decision==y
    exact = gate&top
    fp = gate&skipped
    missed = (~gate)&call
    routed = gate&call&(~top)
    require(np.all(ok|fp|missed|routed) and not (ok&(fp|missed|routed)).any(),"decomposition")
    total = int(call.sum())
    z = int(skipped.sum())
    def cnt(a):
        return int(a.sum())
    def hits(mask):
        return dict(n=cnt(mask),first=cnt(top&mask),three=cnt(three&mask),
                    service=cnt(service&mask),method=cnt(method&mask),
                    joint=cnt(exact&mask),ties=cnt(tie&mask),reverse=cnt((backwards==y)&mask))
    perfect = np.bincount(group[~ok],minlength=n)==0
    result = dict(n=len(y),skip=z,groups=n,correct=cnt(ok),perfect=cnt(perfect),fp=cnt(fp),
                  fn=cnt(missed),wrong=cnt(routed),exact=cnt(exact),
                  balanced=((z-cnt(fp))/z+cnt(exact)/total)/2,
                  scores=sha(scores),choices=sha(decision),state=sha(prev),
                  prior_disagreement=cnt(prev!=data.prev),wrong_history_at_call=cnt((prev!=data.prev)&call),
                  raw=dict(all=hits(call),seen=hits(seen),unseen=hits(identified&~seen),
                           first=hits(first),later=hits(call&~first)))
    return result,np.stack([np.bincount(group[mask],minlength=n) for mask in
                            (skipped,call,ok&skipped,exact)]+[perfect.astype(int)],axis=1)


def paired(a,b,seed=52834):
    require(a.shape==b.shape and np.array_equal(a[:,:2],b[:,:2]),"paired populations")
    n = len(a)
    dif = np.column_stack((a[:,:2],a[:,2:]-b[:,2:]))
    def compute(s):
        return np.stack(((s[...,2]/s[...,0]+s[...,3]/s[...,1])/2,s[...,4]/n),axis=-1)
    rng = np.random.default_rng(seed)
    draws = np.concatenate([compute(dif[rng.integers(n,size=(100,n))].sum(axis=1))
                            for _ in range(20)])
    return dict(estimate=compute(dif.sum(axis=0)).tolist(),
                interval=np.quantile(draws,[0.025,0.975],axis=0).tolist(),
                perfect_only_left=int(((a[:,4]==1)&(b[:,4]==0)).sum()),
                perfect_only_right=int(((a[:,4]==0)&(b[:,4]==1)).sum()))


def run(work,root,reverse):
    models = reopen(work)
    known = {a.service for a in directory(root,"train")}
    panel = make(root,"test")
    require(fingerprint(record(panel))==json.loads((HERE/"dialogue_results.json").read_text())["inputs"],
            "timing inputs")
    gates = gate_controls(panel,work)
    t = clock()
    d = build(root,"test",False)
    ns = dict(features=(clock()-t).tolist())
    require(np.array_equal(panel.group,d.group) and np.array_equal(d.label!=NONE,panel.y),"panel alignment")
    rel = relation(d.catalog)
    out,counts = {},{}
    for name in MODELS[::-1] if reverse else MODELS:
        p = models[name]
        t = clock()
        logged,last = replay(d.base,rel,d.group,d.depth,p,history=d.prev)
        ns[name] = dict(logged=(clock()-t).tolist())
        for key,gate in gates.items():
            j = f"{key}/{name}"
            out[j+"/logged"],counts[j+"/logged"] = stats(d,known,logged,last,gate)
            t = clock()
            predicted,prev = replay(d.base,rel,d.group,d.depth,p,gate=gate)
            ns[name][key] = (clock()-t).tolist()
            if name in ("no_action","lexical"):
                require(np.array_equal(logged,predicted),"history independence")
            out[j+"/self"],counts[j+"/self"] = stats(d,known,predicted,prev,gate)
    pairs = [(f"{g}/direct/self",f"{g}/bp/self") for g in GATES]
    pairs += [("logistic512/direct/self",f"logistic512/{name}/self")
              for name in ("softmax","lexical","no_action","no_overlap")]
    pairs += [(f"logistic512/{k}/self",f"logistic512/{k}/logged") for k in ("direct","bp","softmax")]
    comp = {left+" minus "+right:paired(counts[left],counts[right]) for left,right in pairs}
    return dict(fits=PINS,code=sources(KEYS),features=d.identity(),results=out,paired=comp,ns=ns)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3]))),
                     sort_keys=True,separators=(",",":")))
