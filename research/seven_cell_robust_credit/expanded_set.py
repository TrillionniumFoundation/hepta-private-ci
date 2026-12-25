"""One pinned package for both release experiments and the original seven roles."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import platform
import random
import subprocess
import sys

import numpy as np

import artifact_set as base
from circuit import HERE, digest, encode
from evaluate import require
from evidence import histogram
from factorial import stats
from finite import stop
from replay import read, same
import transfer
import veto

EXTRA = {"finite_guard":4, "pool_credit":4, "paired_gate":2}
SOURCES = {**base.MODULES, **{name:name for name in EXTRA}}
ARITIES = {**base.ARITY, **EXTRA}
LOCK = "expanded_lock.json"


def pins():
    return {**base.pins(),
            "finite_guard":"25d19276ab05ff6829c74adcf4d80be05a60349d67297bfe8b1add2613915f85",
            "pool_credit":read("transfer_lock.json")["artifact"],
            "paired_gate":read("veto_lock.json")["paired"]}


def build(compiler, folder):
    manifest = base.build_pinned(compiler, folder, SOURCES, ARITIES, pins())
    for k,item in read("artifact_lock.json")["artifacts"].items():
        same(manifest["artifacts"][k],item,"unchanged "+k)
    return manifest


class Expanded(base.Loaded):
    def __init__(self, folder):
        self.load_set(folder, read(LOCK), LOCK, SOURCES, ARITIES, pins())

    def call(self, name, *args):
        if name=="paired_gate":
            # All-ones is a valid (union, intersection) pair for this operation.
            self.calls[name]+=1
            result=self.ops[name](*args)
            require(result!=1, "invalid pair")
            return result
        return super().call(name,*args)


def masks(api, packed, counts):
    original,_ = transfer.policies(api,packed[:2],counts[:2])
    p,q,tuned = [original[transfer.ARMS.index(a)] for a in ("combined","pool","outer")]
    def pair(u,v):
        result = api.call("paired_gate",u,v)
        both,either = result & veto.FULL,result>>32
        same((both,either),(u&v,u|v),"intersection")
        return both,either
    both,either = pair(p,q)
    return [0,p,q,tuned,both,either,pair(p,tuned)[0],pair(both,tuned)[0]]


def check_b(api, packed, counts, rng):
    # A-only proposals. A+B fits in masks() are not used to score B.
    p = api.select(packed[0],[0]*32)[0]
    q = transfer.mix(api,counts[0],8)
    candidate = api.call("paired_gate",p,q)&veto.FULL
    b = counts[1].tolist()
    deltas = sorted(histogram(b,p,candidate).elements())
    rng.shuffle(deltas)
    outcome = stop(deltas,mode="cost_exact",guard=lambda *args:api.call("finite_guard",*args))
    same(outcome>0,sum(deltas)>0,"fixed B decision")
    selected = candidate if outcome>0 else p
    audit = Counter(tasks=1,mask_different=int(p!=candidate),b_nonempty=int(bool(deltas)),
                    changed=len(deltas),inspected=abs(outcome),
                    adopted=int(outcome>0),net_b=max(0,sum(deltas)))
    return [p,candidate,selected],audit


def replay_new(api, root):
    lock = read("veto_lock.json")
    expected = read("veto_results.json")
    same(digest(HERE/"veto.py"),lock["code"],"procedure")
    same(digest(HERE/"transfer.py"),lock["parent"],"parent")
    same(digest(HERE/"VETO_PLAN.md"),lock["plan"],"protocol")
    actions,with_b,summary = [],[],Counter()
    rng = random.Random(732103)
    for i,(name,*_) in enumerate(veto.FILES):
        x,y,sizes,meta = veto.source(root,i)
        same(meta,lock["source"][name],"partition")
        b = sizes[-1]
        for seed in range(32):
            train = veto.view(x[:b],y[:b],sizes,i,seed)
            for metric in (0,1):
                packed,counts,_ = stats(api,train,metric)
                require(not counts[2].any(),"premature score")
                actions.append(masks(api,packed,counts))
                extra,per = check_b(api, packed,counts,rng)
                with_b.append(extra)
                summary.update(per)
    same(sha256(encode(actions)).hexdigest(),lock["sha"],"A+B masks")
    totals = np.zeros((11,3),dtype=np.int64)
    by_source = {}
    for i,(name,*_) in enumerate(veto.FILES):
        x,y,sizes,_ = veto.source(root,i)
        local = np.zeros_like(totals)
        for seed in range(32):
            full = veto.view(x,y,sizes,i,seed)
            for metric in (0,1):
                row = 64*i+2*seed+metric
                local += veto.score(api,full,metric,actions[row]+with_b[row])
        for j,arm in enumerate(veto.ARMS):
            same(local[j].tolist(),expected["panels"][name]["raw"][arm],"frozen "+arm)
        by_source[name] = (local[-1]-local[-3]).tolist()
        totals += local
    return dict(masks=lock["sha"], confirmed=sha256(encode(with_b)).hexdigest(),
                new_order=["A_threshold","A_intersection","B_decided"],
                b=summary, source_decided_minus_a=by_source, scores=totals[-3:].tolist(),
                main=totals[4].tolist(),combined=totals[1].tolist())


def probe(folder, replay, root):
    api = Expanded(folder)
    record = base.check_roles(folder, replay, read(LOCK), api)
    old = read("artifact_runs.json")["per_worker"]
    for k in ("calls","selections_orders_reads","same_b_and_delete_one","separate_deletion_checks"):
        same(record[k],old[k],k)
    record["calls"] = dict(record["calls"])
    api.calls.clear()
    same(api.call("paired_gate",veto.FULL,veto.FULL),2**64-1,"full")
    record["new"] = replay_new(api,root)
    record["new_calls"] = dict(api.calls)
    same(sorted(set(record["calls"])|set(api.calls)),sorted(ARITIES),"export coverage")
    return record


def qualify(compiler,replay,root,folder):
    same(build(compiler,folder),read(LOCK),"package")
    def restart():
        return json.loads(subprocess.check_output([sys.executable,"-B",__file__,"probe",folder,replay,root]))
    first = restart()
    same(first,restart(),"two workers")
    return dict(workers=2, per_worker=first)


if __name__=="__main__":
    require(platform.system()=="Linux" and platform.machine()=="x86_64","Linux x86-64")
    job={"probe":probe,"qualify":qualify,"build":build}[sys.argv[1]]
    print(json.dumps(job(*(Path(p).resolve() for p in sys.argv[2:])),sort_keys=True,indent=2))
