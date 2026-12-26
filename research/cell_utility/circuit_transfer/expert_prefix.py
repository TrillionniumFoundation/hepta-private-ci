"""Finite-horizon winner from sparse multiclass feedback, robust to one episode deletion."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

import teachers as t
from teachers import require


H = 64
ALL = 15
SINGLES = (8,10,12,14)


class Router:
    """Incoming labels and the winner are separate transactions on a fixed clock."""
    def __init__(self,prior,horizon=H,reserve=True):
        require(type(horizon) is int and horizon>0 and len(prior)>0,"profile")
        self.horizon = horizon
        self.reserve = reserve
        self.prior = np.asarray(prior,np.int64).copy()
        self.clock = 0
        self.alive = np.ones(len(prior),bool)
        self.ledger = {}
        self.pending = None
        self.cost = Counter()
        self.prune()

    def scores(self,drop=None):
        total = self.prior.copy()
        for gid,amount in self.ledger.items():
            if gid!=drop:
                total += amount
        return total

    def winner(self,drop=None):
        alive = np.flatnonzero(self.alive)
        return int(alive[self.scores(drop)[alive].argmax()])

    def prune(self):
        # Work in strictly ordered integer scores. One additional hit beats any tie rank.
        size = len(self.prior)
        clock_left = self.horizon-self.clock
        best = self.scores()
        scenarios = [best]
        if self.reserve:
            scenarios += [best-c for c in self.ledger.values()]
        scores = np.stack(scenarios)*size-np.arange(size)
        leaders = scores[:,self.alive].max(1)
        can = (scores+clock_left*size>=leaders[:,None]).any(0)
        self.alive &= can
        require(self.alive.any(),"no surviving prediction")
        for gid,v in list(self.ledger.items()):
            values = v[self.alive]
            if values.min()==values.max():
                del self.ledger[gid]
        self.cost["peak"] = max(self.cost["peak"],len(self.ledger))
        self.cost["entries_over_time"] += len(self.ledger)

    def begin(self,group,callback):
        require(self.pending is None and self.clock<self.horizon,"pending or full")
        require(type(group) is int and group>=0,"episode identifier")
        leader = self.winner()
        calls = {int(j):int(callback(int(j))) for j in np.flatnonzero(self.alive)}
        need = len(set(calls.values()))>1
        self.pending = group,calls,need
        self.cost["calls"] += len(calls)
        self.cost["need"] += int(need)
        self.cost["positions"] += 1
        return leader,calls[leader],need

    def finish(self,observed):
        require(self.pending is not None,"no prediction")
        group,calls,need = self.pending
        require((need and type(observed) is int and observed>=0) or
                (not need and observed is None),"feedback scope")
        if need:
            winners = [j for j,v in calls.items() if v==observed]
            if winners:
                self.cost["written"] += 1
                self.ledger.setdefault(group,np.zeros_like(self.prior))[winners] += 1
        self.clock += 1
        self.pending = None
        self.prune()


def basis(study,target):
    teachers = [n for n in t.NAMES if n!=target]
    stock = {name:t.block(study.collect(name,0,True),study.actions) for name in teachers}
    labels,sets = [],[]
    for size in (3,2,1):
        for names in combinations(teachers,size):
            stats = t.combine(stock,names,study.actions)
            for by_role in (False,True):
                sets.append(t.train(stats,by_role))
                labels.append("+".join(names)+("/role" if by_role else "/all"))
    weights = np.array(sets,dtype=np.int64)
    heads = np.concatenate([weights,np.zeros_like(weights[:1])])
    require(heads.shape==(ALL,2,65,study.actions),"committee")
    return labels+["reply"],heads


def evaluate_heads(rows,heads):
    actions = np.empty((len(rows),len(heads)),np.int64)
    design = np.array([(*s.x,1) for s in rows],np.int64)
    for role in (0,1):
        mask = design[:,0]==role
        values = design[mask]@heads[:,role]
        actions[mask] = values.argmax(-1).T
    return actions


def initialize(study,target,heads):
    rows = study.collect(target,1)
    actions = evaluate_heads(rows,heads)
    y = np.array([r.y for r in rows])[:,None]
    roles = np.array([r.x[0] for r in rows])
    return [(16*(actions[roles==j]==y[roles==j]).sum(0)//int((roles==j).sum())) for j in (0,1)]


def episodes(folder,study,target):
    _,all_eps = t.load(folder,study.domain,target)
    return {s.sample:i for i,ep in enumerate(all_eps)
            if t.prefix.task_root(study.domain,ep["task_id"]) in study.blocks[2]
            for s in t.prefix.project(study.domain,target,ep)}


def read_head(step,heads,j):
    # The caller provides only the approved prefix, never the current action or outcome.
    return int((np.asarray((*step,1),np.int64)@heads[j,step[0]]).argmax())


def run_block(rows,group_ids,heads,prior,oracle):
    narrow = Router(prior,reserve=False)
    live = Router(prior,reserve=True)
    truth = np.asarray([s.y for s in rows])
    expected = (oracle==truth[:,None]).astype(np.int64)
    static = int(np.argmax(prior))
    same = list(SINGLES)
    best = expected.sum(0).argmax()
    outputs = {k:[] for k in ("pooled","fixed","online","individual","block_best","reachable")}
    totals = Counter()
    chosen = []
    dig = sha256()
    masks = []
    for i,(r,g) in enumerate(zip(rows,group_ids)):
        def call(j):
            return read_head(r.x,heads,j)
        # Shadow computation of each expert is used only as a correctness oracle.
        j,pred,ask = live.begin(g,call)
        k,other,want = narrow.begin(g,call)
        dense = prior+expected[:i].sum(0)
        require(j==k==dense.argmax() and other==pred==oracle[i,j],"prefix result")
        for arm,value in live.pending[1].items():
            require(value==oracle[i,arm],"individual readout")
        chosen.append(j)
        a = same[dense[same].argmax()]
        for name,code in (("pooled",0),("fixed",static),("online",j),("individual",a),
                          ("block_best",best),("reachable",expected[i].argmax())):
            outputs[name].append(int(oracle[i,code]))
        # No label is requested if the remaining experts already agree.
        live.finish(int(truth[i]) if ask else None)
        narrow.finish(int(truth[i]) if want else None)
        upto = expected[:i+1]
        ids = np.asarray(group_ids[:i+1])
        full = prior+upto.sum(0)
        alternatives = [None,*sorted(set(ids.tolist()))]
        for drop in alternatives:
            masked = full if drop is None else full-upto[ids==drop].sum(0)
            target = int(masked.argmax())
            safe,shortcut = live.winner(drop),narrow.winner(drop)
            require(safe==target,"withdrawal")
            totals["prefixes" if drop is None else "erasures"] += 1
            totals["leader_changes"] += int(target!=int(full.argmax()))
            totals["unsafe"] += int(shortcut!=target)
            if i+1<len(rows):
                totals["next_changes"] += int(oracle[i+1,target]!=oracle[i+1,full.argmax()])
                totals["next_unsafe"] += int(oracle[i+1,shortcut]!=oracle[i+1,target])
            dig.update(bytes([safe,shortcut,int(full.argmax())]))
        if i+1<len(rows):
            totals["switches"] += int(j!=live.winner())
        masks.append(int(live.alive.sum()))
    totals["groups"] += len(set(group_ids))
    totals["final_active"] += masks[-1]
    totals["blocks"] += 1
    for label,policy in (("safe_",live),("short_",narrow)):
        for name,value in policy.cost.items():
            totals[label+name] = value
        totals[label+"final"] = len(policy.ledger)
    return outputs,totals,chosen,dig.digest()


def trial(folder,study,target):
    labels,heads = basis(study,target)
    priors = initialize(study,target,heads)
    rows = study.collect(target,2)
    ids = episodes(folder,study,target)
    require(len(ids)==len(rows) and all(s.sample in ids for s in rows),"episodes")
    oracle = evaluate_heads(rows,heads)
    totals = Counter()
    decisions = {}
    choice = np.full(len(rows),-1,int)
    trace = sha256()
    for role in (0,1):
        pos = [i for i,r in enumerate(rows) if r.x[0]==role]
        for j in range(0,len(pos),H):
            ix = pos[j:j+H]
            stream = [rows[i] for i in ix]
            groups = [ids[r.sample] for r in stream]
            out,stats,took,summary = run_block(stream,groups,heads,priors[role],oracle[ix])
            for key,pred in out.items():
                decisions.setdefault(key,np.full(len(rows),-1,int))[ix] = pred
            choice[ix] = took
            for k,v in stats.items():
                if k.endswith("_peak"):
                    totals[k] = max(totals[k],v)
                else:
                    totals[k] += v
            trace.update(summary)
    require(choice.min()>=0,"coverage")
    y = np.array([s.y for s in rows],np.int64)
    results = {}
    for name,x in decisions.items():
        require(x.min()>=0,"missing")
        results[name] = dict(hits=int((y==x).sum()),wrong_tool=int(((y==0)&(x!=0)).sum()),
                             all=str(t.mean(t.metric(study,rows,x))),
                             tool=str(t.mean(t.metric(study,rows,x,tools=True))))
    return dict(domain=study.domain,target=target,heads=labels,
                weights=sha256(heads.astype("<i8").tobytes()).hexdigest(),
                priors=[v.tolist() for v in priors],trace=trace.hexdigest(),
                use=np.bincount(choice,minlength=ALL).tolist(),cost=dict(totals),results=results)


def run(folder):
    folds = []
    for domain in t.prefix.DOMAINS:
        study = t.prepare(folder,domain)
        for name in t.NAMES:
            value = trial(folder,study,name)
            k = value["cost"]
            print(domain,name,k["prefixes"],k["erasures"],k["unsafe"],k["safe_calls"],
                  value["results"]["online"]["hits"],file=sys.stderr,flush=True)
            folds.append(value)
    require(sum(x["cost"]["prefixes"] for x in folds)==3914,"test inventory")
    return dict(folds=folds,horizon=H,production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
