"""Budgeted projection edits within the same pinned GEPA. Only training files are opened."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from gepa_native import Machine,ORIGIN,TREE,verify_gepa
from gepa_search import METHODS,SEEDS,STEPS,Search
from repair_native import HERE,PLAN,Repair,check,digest,dump,pin

ALTS = (*METHODS,"worst","preserve")


def ticket(s,t,i):
    return sha256(bytes((s,t,i))).digest()


def summaries(search):
    return len({tuple(row[0]) for row in search.seen.values()})


class Projected(Search):
    def __init__(self,rows,seed,machine,framework,api,method):
        super().__init__(rows,seed,machine,framework)
        self.api,self.method = api,method
        check(self.v>=8 and method in ALTS[-2:],"method")
        self.log_steps = []
        self.extra = Counter()

    def merit(self,parent,child,exact):
        repaired = lost = damaged = 0
        for j,(a,b) in enumerate(zip(parent,child,strict=True)):
            if a==b:
                continue
            self.extra["flipped_columns"] += 1
            old,new = self.catalog[j][a],self.catalog[j][b]
            repaired += (old&~new).bit_count()
            lost += (new&~old).bit_count()
            damaged |= new
        return (damaged&exact).bit_count(),lost-repaired,-repaired

    def edit(self,parent):
        answer,scores = self.seen[parent]
        exact = sum((s==10000)<<i for i,s in enumerate(scores))
        menu = []
        for i,(votes,goal,_) in enumerate(self.rows):
            self.extra["ordered_rows"] += 1
            if answer[i]!=goal and not goal>>self.v and all(
                    u!=-1 or not (goal>>j)&1 for j,u in enumerate(votes)):
                menu.append((ticket(self.seed,self.calls,i),i))
        options = []
        scans = 0
        for _,i in sorted(menu)[:14]:
            self.extra["target_rows"] += 1
            votes,goal,_ = self.rows[i]
            move = bytearray(parent)
            for j,v in enumerate(votes):
                scans += 1
                if v>=0:
                    move[j] = self.api.project(parent[j],v,(goal>>j)&1)
                    self.extra["project"] += 1
            child = bytes(move)
            if child in self.seen:
                continue
            distance = sum(abs(v-w) for v,w in zip(child,parent,strict=True))
            tie = sha256(bytes((self.seed,))+child).digest()
            key = self.merit(parent,child,exact) if self.method=="preserve" else (scores[i],)
            options.append(((*key,distance,tie),child,i))
        if not options:
            self.extra["fallback"] += 1
            for j,v in enumerate(parent):
                for _,t in sorted((abs(x-v),x) for x in range(18) if x!=v)[:3]:
                    scans += 1
                    child = parent[:j]+bytes((t,))+parent[j+1:]
                    if child in self.seen:
                        continue
                    old,new = self.catalog[j][v],self.catalog[j][t]
                    fixes,loss = (old&~new).bit_count(),(new&~old).bit_count()
                    tie = sha256(bytes((self.seed,))+child).digest()
                    options.append(((loss-fixes,-fixes,tie),child,-1))
        check(options and scans<=17*self.v,"scan limit")
        self.costs["scans"] += scans
        self.extra["max_scan"] = max(scans,self.extra["max_scan"])
        _,child,i = min(options)
        check(child not in self.seen and max(child)<=17,"new table")
        self.log_steps.append([parent.hex(),child.hex(),i])
        return child,None

    def trial(self):
        run = self.fit("current_best")
        check(len(self.log_steps)==STEPS and self.extra["max_scan"]<=17*self.v,"budget")
        return dict(run,stats=dict(self.extra),moves=pin(dump(self.log_steps)),distinct=summaries(self))


def fit(domain,rows,engine,decoder,api):
    check(all(8<=len(v)==len(rows[0][0])<=128 and all(-1<=x<=16 for x in v)
              for v,_,_ in rows),"extent")
    out = {}
    for method in ALTS:
        runs = []
        for seed in SEEDS:
            if method in METHODS:
                old = Search(rows,seed,decoder,engine)
                result = old.fit(method)
                if domain!="bfcl":
                    original = json.loads((HERE/"gepa_A.json").read_bytes())
                    check(original["results"][domain][method][seed]==result,"baseline rerun")
                result["distinct"] = summaries(old)
            else:
                result = Projected(rows,seed,decoder,engine,api,method).trial()
            check(result["cost"]["predictions"]==25*len(rows),"evaluation budget")
            runs.append(result)
        out[method] = runs
    return out


def sources():
    return {k:digest(HERE/k) for k in ("repair_search.py","repair_cases.py","repair_check.json",
        "repair_native.py","repair_kernel.json","gepa_search.py","gepa_A.json","gepa_input_A.json",
        "gepa_native.py","gepa_kernel.json","repair_input_A.json","REPAIR_STRUCTURE.md")}


def read_tasks(old,bench,phase):
    out = {}
    for src,key in ((old,"gepa"),(bench,"repair")):
        book = json.loads((HERE/f"{key}_input_{phase}.json").read_bytes())
        check(digest(src)==book["packet"],"pinned tasks")
        tasks = json.loads(src.read_bytes())
        check(tasks["phase"]==book["phase"]==phase,"phase")
        out.update(tasks["groups"])
    check(set(out)=={"airline","retail","bfcl"},"domains")
    return out


def train(upstream,gepa,image,old,bench):
    tasks = read_tasks(old,bench,"A")
    engine,n = verify_gepa(upstream)
    decoder = Machine(gepa)
    api = Repair(image)
    try:
        units = {k:fit(k,r,engine,decoder,api) for k,r in tasks.items()}
        return dict(code=sources(),upstream=ORIGIN,tree=TREE,modules=n,plan=PLAN,results=units)
    finally:
        api.close()
        decoder.close()


if __name__=="__main__":
    print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
