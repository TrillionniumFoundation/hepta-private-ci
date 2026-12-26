"""Freeze held subject assignments and counterbalanced column training runs before testing."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import numpy as np
import torch

from ..analytic.enroll import HERE as OLD,OLD as FIRST,fresh,make
from ..interval.train import digest
from ..joint.bank import observe
from ..replay import check,save,snapshot,timed
from ..scope.convert import identity,readback
from ..scope.gates import Gates
from ..scope.registry import Request,MANIFEST,mask,occurrences,unique,words
from ..scope.train import args
from ..solve import batch,final,need
from ..source import load
from .direct import directions,Compact
from .trial import inputs

HERE = Path(__file__).parent
STEPS = (1,2,4,8,16,32)
BASES = tuple("adam"+str(i) for i in STEPS)
VARIANTS = ("sparse","scalar","dense")
ALL = (*VARIANTS,*BASES,"raise")


def read(path):
    return json.loads(path.read_bytes())


def fresh_third(folder,tok,seed):
    second = read(OLD/"sealed.json")
    blocks,prior,patterns,table,info = fresh(folder,tok,second["seed"])
    need(info==second["pool"] and len(bytes.fromhex(seed))==16)
    before = {words(c.subject) for g in prior+blocks for c in g}
    eligible = []
    for row in readback(folder,"registry",MANIFEST)["cases"]:
        q = row["requested_rewrite"]
        name,t = q["subject"],q["prompt"]
        s = words(name)
        if not s or s in before or t.count("{}")!=1:
            continue
        x = t.replace("{}",name)
        if len(occurrences(words(x),s))!=1:
            continue
        u,v = (tok(" "+q[k]["str"],add_special_tokens=False)["input_ids"] for k in ("target_new","target_true"))
        if len(u)==len(v)==1 and u!=v:
            eligible.append(Request(row["case_id"],x,t,name,q["relation_id"],u[0],v[0]))
    pool = list(unique(eligible,seed))
    chosen = pool[:512]
    after = {words(c.subject) for c in chosen}
    need(len(before)==768 and len(pool)==978 and len(chosen)==len(after)==512 and not before&after)
    scope = [table.get(mask(c.template),frozenset()) for c in chosen]
    summary = dict(previous=len(before),eligible=len(pool),chosen=len(chosen),overlap=0,
            relations=len({c.relation for c in chosen}),targets=len({c.new for c in chosen}),
            known=sum(bool(g) for g in scope),single=sum(g=={c.relation} for c,g in zip(chosen,scope,strict=True)),
            indices=identity([c.index for c in chosen]))
    history = [(prior,read(FIRST/"sealed.json")["seed"]),(blocks,second["seed"])]
    return [chosen[i:i+32] for i in range(0,len(chosen),32)],history,patterns,table,summary


def adam_path(net,tok,x,y):
    start = process_time_ns(),perf_counter_ns()
    series,times,losses = {},{},{}
    panel = observe(net,batch(tok,x))
    v = torch.zeros(len(x),128,requires_grad=True)
    opt = torch.optim.Adam([v],lr=.05)
    t = torch.tensor(y)
    for j in range(1,33):
        opt.zero_grad(set_to_none=True)
        z = final(net,panel.base+8*v)
        obj = torch.nn.functional.cross_entropy(z,t)
        need(torch.isfinite(obj))
        obj.backward()
        opt.step()
        if j in STEPS:
            key = "adam"+str(j)
            series[key] = v.detach().clone()
            losses[key] = float(obj.detach())
            times[key] = dict(cpu_ms=(process_time_ns()-start[0])/1.e6,wall_ms=(perf_counter_ns()-start[1])/1.e6)
    return series,times,losses


def fit(net,tok,table,cases,i):
    x,y = [q.text for q in cases],[q.new for q in cases]
    gate,registration = timed(lambda:Gates(cases,table))
    need([gate.predict(s)["member"] for s in x]==list(range(len(y))))
    times = dict(registration=registration)
    order = ("direct","adam")[::1 if i%2==0 else -1]
    models = {}
    for way in order:
        if way=="direct":
            (a,c),times["affine"] = timed(lambda:inputs(net))
            (z,trace),times["direction"] = timed(lambda:directions(a,c,y,3.,32))
            main = torch.from_numpy(z)
            for v in VARIANTS[i%3:]+VARIANTS[:i%3]:
                fn = lambda:Compact(a,c,net.gpt_neox.final_layer_norm.eps,z,y,512 if v=="sparse" else 0)
                models[v],times[v] = timed((lambda:make(net,main,y)) if v=="dense" else fn)
        else:
            series,adam,loss = adam_path(net,tok,x,y)
            times.update(adam)
    record = dict(cases=identity([q.index for q in cases]),order=list(order),trace=trace,main=digest(main),
                  controls={k:digest(t) for k,t in series.items()},loss=loss)
    record["tables"] = {k:dict(size=m.bytes,valid=int(m.valid.sum()),
        fields={p:sha256(t.tobytes()).hexdigest() for p,t in vars(m).items() if isinstance(t,np.ndarray)})
        for k,m in models.items()}
    return record,times,(cases,gate,main,models,series)


def source():
    files = ("PLAN.md","PROOF.md","train.py","trial.py","direct.py","test_direct.py","score.py","run.py",
             "test_score.py","trial.json","../analytic/sealed.json","../analytic/results.json")
    for name,key in read(OLD/"sealed.json")["source"].items():
        need(sha256((OLD/name).read_bytes()).hexdigest()==key)
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in files}


def train(folder,model,repo):
    seed = (HERE/"seed.txt").read_text().strip()
    (net,tok,_,_,spec),loading = timed(lambda:load(model,repo))
    base = snapshot(net)
    (blocks,history,patterns,table,summary),setup = timed(lambda:fresh_third(folder,tok,seed))
    records,clocks,banks = [],[],[]
    for i,cases in enumerate(blocks):
        rec,t,bank = fit(net,tok,table,cases,i)
        check(net,base)
        records.append(rec)
        clocks.append(t)
        banks.append(bank)
        print("fit",i,rec["tables"]["sparse"]["valid"],flush=True)
    saved = dict(seed=seed,pool=summary,examples=0,banks=records,source=source(),revision=spec["revision"])
    return saved,dict(load=loading,sample=setup,banks=clocks),(net,tok,base,banks,history,patterns,table)


if __name__=="__main__":
    f,m,r,o = args()
    lock,t,_ = train(f,m,r)
    save(o/"sealed.json",lock)
    save(o/"train.json",t)
    print(lock["pool"])
