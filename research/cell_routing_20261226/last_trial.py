"""Measure in-memory weight edits in the same synthetic SDK loop. No service credentials."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from last_device import Last,final_key
from last_math import Plane,augment,probabilities,rms,solve
from open_admit import LIMIT,TEACHERS,received
from open_decoder import BASE,body,distance,require
from open_source import Checkpoint,crosscheck
from open_tasks import LETTERS,render
from open_teacher import import_fixture,report,run

RECIPES = ("other_free","pair_free","other_once","pair_once","gold")
AUXILIARY = ("pair_free","gold")


def demonstrations(key,recipes,train,traces):
    require(key in TEACHERS and len(train)==LIMIT and all(i[0]=="train" for i in train),"catalog")
    peer = "q" if key=="s" else "s"
    out = {}
    for tag in recipes:
        require(tag in RECIPES,"recipe")
        data = []
        source = {k:0 for k in ("s","q","gold")}
        for i,(_,text,goal) in enumerate(train):
            if tag=="gold":
                history = goal
                who = "gold"
            else:
                kind,mode = tag.split("_")
                available = (peer,key) if kind=="pair" else (peer,)
                who = next((k for k in available if traces[mode][k][i][2]),None)
                if who is None:
                    continue
                history,end,ok,_ = traces[mode][who][i]
                require(ok and end=="finish" and sorted(history)==list(goal),"successful trace")
            source[who] += 1
            for t,a in enumerate(history+"E"):
                data.append((i,history[:t],LETTERS.index(a)))
        out[tag] = (source,data)
    return out


class Trial:
    def __init__(self,model,gpu,items):
        self.bank = model
        self.gpu = gpu
        self.items = items
        self.base = model(final_key(model.shape))
        self.norm = model("model.norm.weight").astype(np.float64)
        self.original = {}
        self.initial = None
        self.count = 0
        self.tokens = 0
        self.cost = 0

    def snapshot(self):
        return np.asarray((self.count,self.tokens,self.cost),np.int64)

    def query(self,prompt):
        tic = clock()
        ids = self.bank.encode(prompt)
        full,h,r = self.gpu.capture(self.bank.embeds(ids))
        logits = self.bank.letters@full[-1]
        self.cost += clock()-tic
        self.tokens += len(ids)
        self.count += 1
        return (h,r,logits,full[-1].copy())

    def sample(self,i,prefix):
        return self.query(render(self.bank.key,self.items[i][1],prefix))

    def observe(self,i,prefix):
        if (i,prefix) not in self.original:
            self.original[i,prefix] = self.sample(i,prefix)
        return self.original[i,prefix]

    def prepare(self):
        # No demonstration outcomes are accessed by this method.
        states = [self.observe(i,"") for i in range(LIMIT)]
        h,r = (np.stack([s[j] for s in states]) for j in (0,1))
        self.plane = Plane.from_initial(self.bank.letters,self.norm,self.bank.shape.eps,h,r)
        raw = (BASE/"last_prompts.json").read_bytes()
        require(sha256(raw).hexdigest()=="55eb654ce5099e9ac4b79735a9dc03a263cbc7f57b8c472960a286f3b703dae9","untouched controls")
        a = json.loads(raw)
        self.probes = a["anchor"]+a["held"]
        self.initial = [self.query(t) for t in self.probes]
        self.anchor = np.stack([p[0] for p in self.initial[:16]]).astype(np.float64)
        return dict(scale=self.plane.scale,condition=float(np.linalg.cond(self.plane.c)),
                    rank=int(np.linalg.matrix_rank(self.anchor)),calls=self.snapshot().tolist())

    def fit(self,tag,source,data):
        require(all(i<LIMIT for i,_,_ in data),"test prefix")
        before = self.snapshot()
        sample = [self.observe(i,prefix) for i,prefix,a in data]
        h = np.array([s[0] for s in sample]).reshape(-1,self.bank.shape.ff)
        r = np.array([s[1] for s in sample]).reshape(-1,self.bank.shape.d)
        action = [v[2] for v in data]
        weights,stats = solve(self.plane,h,r,action,self.anchor,tag in AUXILIARY)
        return weights,dict(source=source,extra=(self.snapshot()-before).tolist(),**stats)

    def install(self,t):
        start = clock()
        delta = self.plane.delta(t)
        new = (self.base+delta).astype(np.float32)
        self.gpu.install(new)
        elapsed = clock()-start
        return dict(ns=elapsed,norm=float(np.linalg.norm(delta)),relative=float(
                    np.linalg.norm(delta)/np.linalg.norm(self.base)),changed=int((new!=self.base).sum()),
                    down=sha256(new.tobytes()).hexdigest())

    def restore(self):
        self.gpu.install(self.base)
        for i in (0,LIMIT-1):
            require(all(np.array_equal(a,b) for a,b in zip(self.sample(i,""),self.original[i,""],strict=True)),
                    "checkpoint restoration")

    def probe(self):
        return [self.query(t) for t in self.probes]

    async def evaluate(self,f):
        rows = []
        positions = {}
        for i in range(LIMIT,len(self.items)):
            def predict(history):
                state = self.sample(i,history)
                require((i,history) not in positions,"double visit")
                positions[i,history] = state
                return state[2].tolist()
            rows.append(await run(f,i,"free",predict,self.items[i][2]))
        return rows,positions


def train(trial,traces):
    start = clock()
    init = trial.prepare()
    by_tag = demonstrations(trial.bank.key,RECIPES,trial.items[:LIMIT],traces)
    params,tables = {},{}
    for tag,(source,data) in by_tag.items():
        weights,v = trial.fit(tag,source,data)
        tables[tag] = v
        for kind,t in weights.items():
            params[tag+"_"+kind] = t
    require(len(params)==11,"all conditions")
    return params,dict(initial=init,details=tables,wall=clock()-start)


def compare(plane,t,cached,changed):
    require(len(cached)==len(changed)>0,"comparison")
    h,r = (np.stack([v[j] for v in cached]) for j in (0,1))
    require(np.array_equal(h,np.stack([v[0] for v in changed])),"stationarity")
    x,y,inner = plane.project(h,r)
    log,den,_ = plane.normalized(y,inner,x@t)
    actual = np.stack([v[2] for v in changed]).astype(np.float64)
    current = np.stack([v[1] for v in changed]).astype(np.float64)
    expected = r+(h@t/plane.scale)@plane.right.T
    scores = augment(log)
    actual_contrasts = actual[:,:4]-actual[:,4:]
    err = np.max(np.abs(log-actual_contrasts),axis=1)
    residual_error = distance(current,expected)
    margin = np.sort(actual,axis=1)[:,-2:]
    mismatch = actual.argmax(axis=1)!=scores.argmax(axis=1)
    require(residual_error<2e-4 and np.max(err)<.01,"closed form tolerance")
    require(not np.any(mismatch&((margin[:,1]-margin[:,0])>2*err)),"choice consistency")
    return dict(positions=len(cached),changes=int(mismatch.sum()),logit=float(np.max(err)),
                residual=residual_error,rms=float(np.max(np.abs(den-1))),
                variation=float(np.max(np.abs(probabilities(actual)-probabilities(scores)))),
                frozen_probability=float(np.max(np.abs(probabilities(actual)-
                                                       probabilities(augment(y+x@t))))))


def vocabulary(bank,baseline,controls):
    # Score all vocabulary rows for the 32 exact probes. Keep only summary measures.
    names = list(controls)
    group = [baseline]+[controls[k] for k in names]
    require(all(len(g)==32 for g in group),"probe count")
    hidden = np.stack([u[3] for g in group for u in g]).astype(np.float64)
    # The longest complete table would otherwise use nearly 470 MB. Build one bundle at a time.
    def project(h):
        out = np.empty((len(h),len(bank.output)),np.float64)
        for lo in range(0,len(bank.output),4096):
            rows = bank.unpack(bank.output[lo:lo+4096]).astype(np.float64)
            out[:,lo:lo+len(rows)] = h@rows.T
        return out
    base = probabilities(project(hidden[:32]))
    result = {}
    for j,k in enumerate(names,1):
        new = probabilities(project(hidden[32*j:32*(j+1)]))
        ts = np.abs(base-new).sum(axis=1)/2
        swaps = base.argmax(axis=1)!=new.argmax(axis=1)
        shift = np.array([np.linalg.norm(a[1].astype(np.float64)-b[1])
                          for a,b in zip(baseline,controls[k],strict=True)])
        def summarize(sl):
            return dict(top=int(swaps[sl].sum()),mean=float(ts[sl].mean()),peak=float(ts[sl].max()),
                        change=float(shift[sl].max()))
        result[k] = dict(anchor=summarize(slice(16)),held=summarize(slice(16,32)))
    return result


def metrics(trial,traces,rows):
    key = trial.bank.key
    raw = traces["free"]
    counts = report({"free":raw[key][:LIMIT]+rows})
    result = {k:v for k,v in counts.items() if not k.startswith("free_train")}
    delta = [0]*4
    for i,v in enumerate(rows,LIMIT):
        own = raw[key][i][2]
        both_fail = not any(raw[k][i][2] for k in TEACHERS)
        delta[0] += int(v[2])
        delta[1] += int(v[2] and not own)
        delta[2] += int(not v[2] and own)
        delta[3] += int(v[2] and both_fail)
    require(delta[0]==sum(v[1] for v in result.values()),"census")
    return dict(counts=result,change=delta,trace=sha256(body(rows)).hexdigest())


async def evaluate(trial,traces,f,params,progress):
    outputs,probes,visits = {},{},{}
    for tag,t in params.items():
        start = clock()
        install = trial.install(t)
        try:
            probes[tag] = trial.probe()
            before = trial.snapshot()
            begin = clock()
            rows,positions = await trial.evaluate(f)
            elapsed = clock()-begin
            calls = (trial.snapshot()-before).tolist()
            require(calls[0]==len(positions)==sum(len(v[0])+1 for v in rows),"decision count")
            visits[tag] = positions
            outputs[tag] = dict(install=install,decisions=calls,execution=elapsed,
                                **metrics(trial,traces,rows))
        finally:
            trial.restore()
        outputs[tag]["wall"] = clock()-start
        progress(tag)
    # Obtain the unedited model's residuals on the exact prefixes chosen by each edited student.
    begin = trial.snapshot()
    for tag,t in params.items():
        records = visits[tag]
        baseline = [trial.observe(*p) for p in records]
        outputs[tag]["verify"] = compare(trial.plane,t,baseline,list(records.values()))
        outputs[tag]["controls"] = compare(trial.plane,t,trial.initial,probes[tag])
    audit = (trial.snapshot()-begin).tolist()
    drift = vocabulary(trial.bank,trial.initial,probes)
    for tag in outputs:
        outputs[tag]["vocabulary"] = drift[tag]
    return outputs,audit


def main(key,folder,s,q,library,path):
    require(key in TEACHERS,"model")
    begin = clock()
    items,inputs,traces,locks = received(s,q)
    bank = Checkpoint(folder,key)
    f = import_fixture()
    def progress(tag):
        print(key,tag,flush=True)
    with Last(library,bank.shape,bank) as gpu:
        checks = crosscheck(bank,gpu)
        trial = Trial(bank,gpu,items)
        params,study = train(trial,traces)
        progress("fit")
        results,recheck = asyncio.run(evaluate(trial,traces,f,params,progress))
    summary = dict(key=key,study=study,results=results,validation=recheck,wall=clock()-begin,
                   checks=checks,links={k:v["traces"] for k,v in locks.items()})
    b = body(summary)+b"\n"
    with Path(path).open("xb") as out:
        out.write(b)
    print(len(b),sha256(b).hexdigest(),flush=True)


if __name__=="__main__":
    main(*sys.argv[1:])
