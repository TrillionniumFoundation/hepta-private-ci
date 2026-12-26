"""Run the same official GEPA engine, varying proposal reach and the priority criterion."""
from collections import Counter
from hashlib import sha256
from heapq import heapify,heappop
import json
import os
from pathlib import Path
import sys

from gepa_native import BAD,ORIGIN,TREE,verify_gepa
from gepa_search import Quiet,SEEDS,Search,call,decode,pack
from project_cases import FROZEN,verify
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump,pin

LOCK = "5c9ebb1be52d09aef3e03ff09a81a536e210e7152bf9087140bde94a90a0401f"
MODES = ("S","J","E","JE","P")


class Projector:
    def __init__(self,folder):
        self.owned = []
        try:
            ops = mapped(folder,LOCK,"project",self.owned)
            self.bit = ops["project_threshold"]
            self.key = ops["project_priority"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.owned:
            os.close(self.owned.pop())

    def project(self,rule,votes,target):
        child = bytes(self.bit(p,v,(target>>j)&1) for j,(p,v) in enumerate(zip(rule,votes,strict=True)))
        check(call(votes,child)==target,"full projection")
        return child

    def priority(self,change,fixed,lost,whole):
        k = self.key(128+change,fixed,lost,int(whole))
        expected = ((128+change if whole else 128)*65536+16384+fixed-lost)*32768+fixed
        check(k==expected and k!=BAD,"rank encoding")
        return k


class Joint(Search):
    def __init__(self,rows,seed,machine,framework,mode):
        super().__init__(rows,seed,machine,framework)
        self.mode = mode
        self.heaps = {}
        self.steps = min(24,17*self.v)
        self.options = Counter()

    def stop(self,state):
        return self.calls>=self.steps

    def build(self,parent):
        check(parent in self.seen,"parent evaluated")
        choices = set()
        for j,old in enumerate(parent):
            for v in range(18):
                if v!=old:
                    choices.add(parent[:j]+bytes([v])+parent[j+1:])
        self.options["local"] += len(choices)
        if "J" in self.mode:
            for votes,goal,_ in self.rows:
                child = self.machine.project(parent,votes,goal)
                if child!=parent:
                    choices.add(child)
            self.options["project"] += self.n
            self.options["coordinates"] += self.v*self.n
        before = [column[t] for t,column in zip(parent,self.catalog,strict=True)]
        wrong = 0
        for mask in before:
            wrong |= mask
        keys = []
        for q in sorted(choices):
            if q in self.seen:
                continue
            errors = fixed = broken = 0
            for j,t in enumerate(q):
                now = self.catalog[j][t]
                errors |= now
                fixed += (before[j]&~now).bit_count()
                broken += (now&~before[j]).bit_count()
            value = self.machine.priority(wrong.bit_count()-errors.bit_count(),fixed,broken,"E" in self.mode)
            keys.append((-value,sha256(bytes([self.seed])+q).digest(),q))
        heapify(keys)
        self.options["ranked"] += len(keys)
        self.options["masks"] += self.v*len(keys)
        self.options["parents"] += 1
        return keys

    def edit(self,parent):
        if parent not in self.heaps:
            self.heaps[parent] = self.build(parent)
        heap = self.heaps[parent]
        while heap and heap[0][2] in self.seen:
            heappop(heap)
        check(bool(heap),"local alternatives")
        selected = heap[0][2]
        width = sum(int(u!=v) for u,v in zip(selected,parent,strict=True))
        self.options["multi"] += int(width>1)
        self.options["max_width"] = max(self.options["max_width"],width)
        # The base adapter needs only the selected rule, never a score fed back to GEPA.
        return selected,None

    def optimize(self):
        check(self.mode in MODES,"ablation")
        train = list(range(self.n))
        response = self.framework.optimize(seed_candidate=pack(bytes([8])*self.v),trainset=train,
           valset=train,adapter=self,candidate_selection_strategy="pareto" if self.mode=="P" else "current_best",
           reflection_minibatch_size=self.n,skip_perfect_score=False,stop_callbacks=self.stop,
           use_merge=False,cache_evaluation=False,track_best_outputs=False,logger=Quiet(),
           raise_on_exception=True,seed=self.seed)
        best = decode(response.best_candidate)
        check(self.calls==self.steps and len(self.seen)==1+self.steps,"distinct")
        check(self.costs["predictions"]==(self.steps+1)*self.n,"cost")
        check(self.costs["reads"]==response.total_metric_calls,"framework counts")
        check(sum(self.seen[best][1])==max(sum(self.seen[decode(k)][1]) for k in response.candidates),"retained")
        self.options.update(self.costs)
        self.options["retained"] = len(response.candidates)
        self.options["cached"] = self.costs["reads"]-self.costs["predictions"]
        return dict(rule=best.hex(),stream=self.log.hexdigest(),
                    train=sum(self.seen[best][1]),cost=dict(self.options))


def run(gepa,kernel,file):
    rows,meta = verify(file,"A")
    framework,count = verify_gepa(gepa)
    machine = Projector(kernel)
    try:
        groups = {}
        for name,items in rows.items():
            if not meta[name]["assessable"]:
                groups[name] = None
                continue
            results = {}
            for mode in MODES:
                runs = [Joint(items,s,machine,framework,mode).optimize() for s in SEEDS]
                results[mode] = runs
            groups[name] = results
        return dict(groups=groups,code={k:digest(HERE/k) for k in
                 ("project_cells.hepta","project_cases.py","project_kernel.json","project_input_A.json",
                  "gepa_search.py","gepa_native.py","project_fit.py")},origin=ORIGIN,
                  tree=TREE,modules=count,plan=FROZEN)
    finally:
        machine.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
