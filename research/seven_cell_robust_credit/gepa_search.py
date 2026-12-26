"""Compare three parent selectors in the same upstream optimization loop."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from gepa_native import Machine,ORIGIN,PLAN,TREE,check,digest,verify_gepa

STEPS = 24
METHODS = ("pareto","current_best","hia")
SEEDS = tuple(range(16))


def call(votes,rule):
    return sum((vote>=limit)<<j for j,(vote,limit) in enumerate(zip(votes,rule,strict=True)))


def utility(answer,goal):
    den = answer.bit_count()+goal.bit_count()
    return 10000 if den==0 else (20000*(answer&goal).bit_count())//den


def pack(rule):
    return {"thresholds":rule.hex()}


def decode(candidate):
    return bytes.fromhex(candidate["thresholds"])


class Quiet:
    def log(self,message):
        pass


class Search:
    def __init__(self,rows,seed,machine,framework):
        self.rows,self.seed,self.machine,self.framework = rows,seed,machine,framework
        self.n,self.v = len(rows),len(rows[0][0])
        check(0<self.n<=128 and 1<=self.v<=128,"size")
        self.seen = {}
        self.costs = Counter()
        self.calls = 0
        self.pending = {}
        self.log = sha256()
        self.catalog = []
        # Each mask describes the tasks with one output bit set at an indicated threshold.
        for j in range(self.v):
            truth = sum(((r[1]>>j)&1)<<i for i,r in enumerate(rows))
            errors = []
            for t in range(18):
                predictions = sum((r[0][j]>=t)<<i for i,r in enumerate(rows))
                errors.append(predictions^truth)
            self.catalog.append(errors)

    def evaluate(self,batch,candidate,capture_traces=False):
        key = decode(candidate)
        check(sorted(batch)==list(range(self.n)),"common full A")
        self.costs["reads"] += len(batch)
        if key not in self.seen:
            values = [call(row[0],key) for row in self.rows]
            scores = [utility(value,row[1]) for value,row in zip(values,self.rows,strict=True)]
            self.seen[key] = values,scores
            self.costs["predictions"] += len(batch)
            self.log.update(key)
            for score in scores:
                self.log.update(score.to_bytes(2,"little"))
        values,scores = self.seen[key]
        outputs = [values[i] for i in batch]
        metrics = [scores[i] for i in batch]
        traces = [{"task":i,"score":scores[i]} for i in batch] if capture_traces else None
        return self.framework.EvaluationBatch(outputs=outputs,scores=metrics,trajectories=traces)

    def make_reflective_dataset(self,candidate,eval_batch,components_to_update):
        check(components_to_update==["thresholds"] and len(eval_batch.trajectories)==self.n,"feedback")
        return {"thresholds":eval_batch.trajectories}

    def edit(self,parent):
        if parent in self.pending:
            return self.pending[parent]
        check(parent in self.seen,"evaluated parent")
        best = None
        for j,old in enumerate(parent):
            before = self.catalog[j][old]
            for t,after in enumerate(self.catalog[j]):
                if t==old:
                    continue
                self.costs["scans"] += 1
                proposal = parent[:j]+bytes((t,))+parent[j+1:]
                if proposal in self.seen:
                    continue
                fixed = (before&~after).bit_count()
                lost = (after&~before).bit_count()
                tie = sha256(bytes((self.seed,))+proposal).digest()
                item = (-fixed+lost,-fixed,tie,proposal)
                if best is None or item<best:
                    best = item
        check(best is not None,"exhausted edit menu")
        self.pending[parent] = (best[3],-best[0])
        return self.pending[parent]

    def select_candidate_idx(self,state):
        options = []
        for idx,candidate in enumerate(state.program_candidates):
            parent = decode(candidate)
            score = sum(self.seen[parent][1])
            _,gain = self.edit(parent)
            rank = self.machine.rank(score,self.v,gain)
            options.append((rank,-idx))
            self.costs["ranks"] += 1
        return -max(options)[1]

    def propose_new_texts(self,candidate,reflective_dataset,components_to_update):
        parent = decode(candidate)
        data = reflective_dataset["thresholds"]
        check(len(data)==self.n and sorted(x["task"] for x in data)==list(range(self.n)),"batch")
        check(all(self.seen[parent][1][x["task"]]==x["score"] for x in data),"identity")
        new,_ = self.edit(parent)
        self.calls += 1
        self.pending.clear()
        return pack(new)

    def stop(self,state):
        return self.calls>=STEPS

    def fit(self,method):
        check(method in METHODS,"method")
        train = list(range(self.n))
        result = self.framework.optimize(seed_candidate=pack(bytes([8])*self.v),trainset=train,
            valset=train,adapter=self,candidate_selection_strategy=self if method=="hia" else method,
            reflection_minibatch_size=self.n,skip_perfect_score=False,stop_callbacks=self.stop,
            use_merge=False,cache_evaluation=False,track_best_outputs=False,logger=Quiet(),
            raise_on_exception=True,seed=self.seed)
        best = decode(result.best_candidate)
        check(self.calls==STEPS and len(self.seen)==STEPS+1,"distinct proposals")
        check(self.costs["predictions"]==self.n*(STEPS+1),"prediction budget")
        check(self.costs["scans"]<=17*self.v*STEPS*(STEPS+1)//2,"analysis budget")
        check(sum(self.seen[best][1])==max(sum(self.seen[decode(k)][1]) for k in result.candidates),
              "highest retained score")
        self.costs["retained"] = len(result.candidates)
        self.costs["cached"] = self.costs["reads"]-self.costs["predictions"]
        self.costs["gepa_metric_calls"] = result.total_metric_calls
        return dict(rule=best.hex(),stream=self.log.hexdigest(),cost=dict(self.costs),
                    train=sum(self.seen[best][1]))


def run(root,build,packet,receipt):
    framework,count = verify_gepa(root)
    source = json.loads(packet.read_bytes())
    stamp = json.loads(receipt.read_bytes())
    check(source["phase"]==stamp["phase"]=="A" and digest(packet)==stamp["packet"],"A only")
    machine = Machine(build)
    try:
        results = {}
        for name,rows in source["groups"].items():
            result = {}
            for method in METHODS:
                runs = []
                for seed in SEEDS:
                    runs.append(Search(rows,seed,machine,framework).fit(method))
                result[method] = runs
            results[name] = result
        return dict(upstream=ORIGIN,tree=TREE,modules=count,plan=PLAN,
                    source=digest(Path(__file__)),native=digest(Path(__file__).with_name("gepa_native.py")),
                    kernel=digest(Path(__file__).with_name("gepa_kernel.json")),
                    input=digest(receipt),results=results)
    finally:
        machine.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
