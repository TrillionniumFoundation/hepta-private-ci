"""Use one GEPA search transcript to compare choices. No C inputs or C scores."""
import contextlib
from hashlib import sha256
import io
from itertools import product
import json
import os
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from price_memory import first,second,segment
from quarter_bare import mapped
from retention_search import IMAGE,Replay,engine
from week_share import WIDTH,targets
from weekly_frozen import encode
from weekly_swap import LOCK,select
from weekly_verify import choose,cost,fingerprint,prices,require

PIN = "74522893b84840346b755eebe60589dbfed565ed5ed6ff11ebd1cb3c317970b5"
MENU = tuple(f"{v}{j}x{width}" for v,j,width in product("SFM",range(2),WIDTH))


class BlockReplay(Replay):
    def __init__(self,gepa,measure):
        super().__init__(gepa,measure)
        self.visited = {MENU[0]}

    def propose_new_texts(self,candidate,reflective_dataset,components_to_update):
        origin = candidate["memory"]
        examples = reflective_dataset["memory"]
        weeks = [sum(d["loss"] for d in examples if d["week"]==k) for k in (0,1)]
        sign = 1 if weeks[0]>=weeks[1] else -1
        for n in range(1,len(MENU)):
            name = MENU[(MENU.index(origin)+sign*n)%len(MENU)]
            if name not in self.visited:
                self.visited.add(name)
                self.proposals.append([origin,name])
                return {"memory":name}
        raise ValueError("no proposal left")


def fit(a,b,terms):
    inputs = []
    for g in range(10):
        x,y = segment(a,terms,g,4,True)
        test,requests = segment(b,terms,g,3,False)
        inputs.append((x,targets(a,terms,g,4,y),test,requests))
    scores = [{} for _ in inputs]
    trace = sha256()
    models = sha256()
    for v,j,width in product("SFM",range(2),WIDTH):
        name = f"{v}{j}x{width}"
        for g in range(0,10,width):
            block = inputs[g:g+width]
            x = np.vstack([r[0][v] for r in block])
            y = np.concatenate([r[1][:,j] for r in block])
            require(len(y)==4144*width and x.shape==(len(y),35),"training")
            f = ExtraTreesRegressor(n_jobs=1,random_state=32150+g,n_estimators=48,
                                    min_samples_leaf=12,max_features=.75)
            f.fit(x,y)
            models.update(encode(f))
            for i,row in enumerate(block,g):
                raw = np.stack([tree.predict(row[2][v]) for tree in f.estimators_]).mean(axis=0)
                fixed = np.rint(raw*10**6).astype("<i8").reshape(37,3,28)
                trace.update(fixed.tobytes())
                scores[i][name] = fixed
    return scores,[r[3] for r in inputs],models.hexdigest(),trace.hexdigest()


def contest(gepa,g,scores,tasks,rank):
    def measure(name,i):
        week,pos = divmod(i,37)
        x,y,p,parent = tasks[pos*3+week]
        line = scores[name][pos,week].tolist()
        action,_ = select(rank,line,[0]*28,parent)
        require(action==choose(line,parent),"rank")
        return cost(x,y,p,action)[0]
    a = BlockReplay(gepa,measure)
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        r = gepa.optimize(seed_candidate={"memory":MENU[0]},trainset=list(range(74)),valset=list(range(74,111)),
                          adapter=a,reflection_minibatch_size=74,skip_perfect_score=False,
                          stop_callbacks=lambda state:len(a.proposals)>=17,max_metric_calls=3182,
                          display_progress_bar=False,track_best_outputs=False,seed=71+g)
    accept = [MENU[0]]
    batches = iter(a.evaluated)
    def confirm(name,n):
        value = sum(a.seen[name,n==74])
        require(next(batches,None)==[name,n,value],"counters")
        return value
    confirm(MENU[0],37)
    for source,target in a.proposals:
        require(source in accept and target not in accept,"policy")
        if confirm(source,74)>confirm(target,74):
            confirm(target,37)
            accept.append(target)
        else:
            require((target,False) not in a.seen,"inaccessible")
    require(a.visited==set(MENU) and len(a.proposals)==17 and next(batches,None) is None,"consumption")
    require(accept==[v["memory"] for v in r.candidates],"frontier")
    calls = sum(row[1] for row in a.evaluated)
    require(calls==r.total_metric_calls==17*148+37*len(accept),"cost")
    early = {name:[sum(a.seen[name,True][i:i+37]) for i in (0,37)] for name in MENU}
    tail = {name:sum(a.seen[name,False]) for name in accept}
    best = min(accept,key=tail.get)
    require(best==r.best_candidate["memory"],"choice")
    return dict(accepted=accept,best=best,early=early,tail=tail,proposals=a.proposals,
                calls=calls,trace=a.records.hexdigest())


def decide(groups,native):
    totals = {k:sum(sum(v["early"][k]) for v in groups) for k in MENU}
    count = 0
    for v in groups:
        picks = []
        for k in range(11):
            choices = []
            for name in v["accepted"]:
                initial = sum(v["early"][name])
                local = initial+v["tail"][name]
                other = totals[name]-initial
                value = native(local,other,k)
                require(value==6*(10-k)*local+k*other and value<=6660000000,"group credit")
                count += 1
                choices.append((value,name!=v["best"],MENU.index(name),name))
            picks.append(min(choices)[-1])
        v["picks"] = picks
    return count


def search(parts,label,w,weekly,native,folder):
    require(label in ("retention","coverage") and w in range(3),"scope")
    parse = first if label=="retention" else second
    a = parse(parts,w,"A",140)
    b = parse(parts,w,"B",112)
    scores,tasks,models,predictions = fit(a,b,prices(a))
    gepa = engine(folder)
    handles = []
    try:
        rank = mapped(weekly,LOCK,"weekly",handles)["weekly_key"]
        credit = mapped(native,PIN,"group_credit",handles)["group_cost"]
        groups = [contest(gepa,g,scores[g],tasks[g],rank) for g in range(10)]
        keys = decide(groups,credit)
    finally:
        while handles:
            os.close(handles.pop())
    return dict(code=fingerprint(Path(__file__)),engine=IMAGE,label=label,wave=w,
                models=models,predictions=predictions,groups=groups,weekly=LOCK,credit=PIN,keys=keys)


if __name__=="__main__":
    parts,label,w,week,native,folder = sys.argv[1:]
    saved = search(Path(parts),label,int(w),Path(week),Path(native),Path(folder))
    print(json.dumps(saved,sort_keys=True,separators=(",",":")))
