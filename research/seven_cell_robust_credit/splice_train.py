"""Replay the pinned E6 TRAIN law with complete Actors and two native HIA gates.

Requires the authorized historical composition workspace. No model is written.
The interface reads fixed training inputs and emits aggregate measurements.
"""
from collections import Counter,defaultdict
from fractions import Fraction as F
import gzip
import zipfile
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys
from time import process_time_ns as cpu,perf_counter_ns as clock

import numpy as np

from quarter_bare import mapped
from scale_audit import check
from terminal_side_test import PIN,S


PAIR = "a76b7be4d208c8a294816625cf0937f3a76af2a73a3ef4bf9ee6e0198c706395"
SOURCES = {
    "evaluate_composed_candidate.py":"ff3c4ae8d16b3292ce050f06a830b61e9ddf7fd46a9e9bae95da447761b1fdc0",
    "PROTOCOL.public.json":"4ea50690b45fbc51a113b65389e8bc517dfa78553bfa83d98c08ff9b666c69dc",
    "evaluated_v1/RESULT.public.json":"5bd55c9b1d8be6f8b5da84390eca3ed9fabef7f6bc42eed273a6ec5b4088f38b",
    "evaluated_v1/FROZEN_BINDING.private.json":"2e0144bd0686a2a86be64ed603ad07bb77817186bca588adb1f4bc07a891322f",
}
MODELS = ("E6","Q46","B17","composed")
NEW = ("two","combined_side","interval")
ARMS = MODELS+NEW+("reverse",)


def pin(blob):
    return sha256(blob).hexdigest()


def encode(x):
    return json.dumps(x,allow_nan=False,sort_keys=True,separators=(",",":")).encode()


def acquire(root):
    reads = {}
    def get(path,digest):
        raw = path.read_bytes()
        check(pin(raw)==digest)
        reads[path] = digest
        return raw
    files = {name:get(root/name,value) for name,value in SOURCES.items()}
    out = root/"evaluated_v1"
    v = json.loads(files["evaluated_v1/RESULT.public.json"])
    src = json.loads(files["evaluated_v1/FROZEN_BINDING.private.json"])
    request = json.loads(get(root/"REQUEST.private.json",src["request"]["sha256"]))
    table = src["inputs"]
    def bound(key,location):
        return get(location,table[key]["sha256"])
    for key in ("parent","Q46","B17","archive"):
        bound(key,Path(request[key]))
    shared = Path(request["shared_tools"])
    for name in ("shared147_recovery_v2.py","verify_actor_and_pmf.py"):
        bound("helper/"+name,shared/name)
    folder = Path(request["source_root"])
    bound("actor_loader",folder/"actor_loader.py")
    bound("source_graph",folder/"reference/source_graph.py")
    for name in ("legacy_task.py","joint_task.py","joint_deploy.py","graph.py"):
        bound("original_source/"+name,folder/"reference"/name)
    with zipfile.ZipFile(request["archive"]) as z:
        n, = [s for s in z.namelist() if s.endswith("reference/ORIGINAL_INPUT_INDEX.private.json")]
        original_index = z.read(n)
    check(pin(original_index)==src["TRAIN_index"]["sha256"])
    index = json.loads(original_index)
    get(out/"ORIGINAL_TRAIN_INDEX.private.json",pin(encode(index)+b"\n"))
    weights = {}
    for name in MODELS:
        path = out/"CANDIDATE.private.json.gz" if name=="composed" else Path(request["parent" if name=="E6" else name])
        key = {"E6":"parent","composed":"candidate"}.get(name,name)
        weights[name] = json.loads(gzip.decompress(get(path,v[key+"_checkpoint"]["sha256"])))
    refs = {}
    for name in ("Q46","B17","composed"):
        if name=="composed":
            data = get(out/"TRAIN_PMF.private.json.gz",v["TRAIN_PMF"]["sha256"])
        else:
            data = bound(name+"_prior_PMF",Path(request[name+"_pmf"]))
        rows = json.loads(gzip.decompress(data))
        refs[name] = {row["world"]:row for row in rows}
        check(len(rows)==len(refs[name])==128)
    sys.path.insert(0,str(shared))
    spec = importlib.util.spec_from_file_location("pinned_composition",root/"evaluate_composed_candidate.py")
    comp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(comp)
    verifier = comp.module("historical_verifier",shared/"verify_actor_and_pmf.py")
    graph = comp.module("original_graph",folder/"reference/source_graph.py")
    loader = comp.module("original_loader",folder/"actor_loader.py")
    counts = Counter()
    original = {k:(folder/"reference"/k).read_bytes() for k in loader.PINS}
    policy,legal,argmax,record = loader.load(np,original,counts)
    check(record==v["source_receipt"])
    if not record:
        raise ValueError("source receipt")
    paths = Path(request["train_root"])/"worlds"
    def read_world(i):
        parts = []
        for ext in (".json.gz",".npz"):
            fname = i+ext
            rec = index["train_members"]["phases/train/worlds/"+fname]
            parts.append(get(paths/fname,rec["sha256"]))
        obj = graph.strict_json(gzip.decompress(parts[0]))
        old = graph.read_actions(parts[1],len(obj["states"]),counts)
        return obj,graph.parse_world(obj,old,counts),old
    def recheck():
        for path,key in reads.items():
            check(pin(path.read_bytes())==key)
        return len(reads)
    return (comp,verifier,policy,legal,argmax,weights,refs,counts,v,read_world,recheck)


class Decide:
    def __init__(self,name,actors,two,gate,calls):
        self.name,self.actors = name,actors
        self.two,self.gate,self.calls = two,gate,calls
        self.actions,self.intervals = {},{}

    def __getitem__(self,i):
        if i in self.actions:
            return self.actions[i]
        label = self.name
        if label in MODELS:
            result = self.actors[label][i]
        else:
            scores,a = self.actors["Q46"].prediction(i)
            if label in ("two","combined_side"):
                which = "B17" if label=="two" else "composed"
                b = self.actors[which][i]
                result = self.two(a,b)
                check(result==(b if min(a,b)>=4 else a))
            else:
                # No access to the graph posterior, world ID or outcome here.
                x = F(float(scores["bank"][7]))
                check(0<=x<=1)
                p = x*S
                lo,hi = max(0,p//1-3),min(S,-(-p//1)+3)
                result = self.gate(a,lo,hi)
                self.intervals[i] = (lo,hi,x,a)
                if label=="reverse" and result>=4:
                    result = 9-result
            self.calls["hia_calls"] += 1
        check(0<=result<=5)
        self.actions[i] = result
        return result


def dominance(baseline,candidate):
    difference = Counter()
    for sign,law in ((1,baseline),(-1,candidate)):
        for (r,_),p in law.items():
            difference[r] += sign*p
    cumulative = F()
    for x in sorted(difference):
        cumulative += difference[x]
        if cumulative<0:
            return False
    return cumulative==0


def compare_interval(chooser,graph,counts,worst):
    for i,(l,h,x,a) in chooser.intervals.items():
        p = graph["posterior"][i]
        covered = l<=p*S<=h
        worst = max(worst,abs(p-x))
        counts["outside_interval"] += int(not covered)
        if a in (4,5):
            b = chooser.actions[i]
            counts["submit"] += 1
            counts["wrong_side"] += int(p!=F(1,2) and (b==5)!=(p>F(1,2)))
            counts["edits"] += int(b!=a)
    return worst

def run(root,first,second,fds):
    start,begin = cpu(),clock()
    comp,ver,policy,legal,argmax,w,refs,counts,prior,world,check_end = acquire(root)
    gate = mapped(first,PIN,"terminal",fds)["choose_side"]
    two = mapped(second,PAIR,"splice",fds)["merge_actions"]
    costs = Counter()
    outcomes = {k:Counter() for k in ARMS}
    pool = {k:defaultdict(F) for k in ARMS}
    hasher = {k:sha256() for k in ARMS}
    action_hasher = {k:sha256() for k in ARMS}
    worst = F()
    analysis = {k:Counter() for k in ARMS}
    evidence = []
    for number in range(128):
        y = f"{number:04d}"
        obj,graph,old = world(y)
        cases = {}
        # Rotate arm order, instantiate independent policy objects and caches.
        order = ARMS[number%len(ARMS):]+ARMS[:number%len(ARMS)]
        for name in order:
            agents = {"two":("Q46","B17"),"combined_side":("Q46","composed"),
                      "interval":("Q46",),"reverse":("Q46",)}.get(name,(name,))
            tally = outcomes[name]
            t = cpu()
            actors = {k:comp.DynamicActions(k,policy(w[k]),obj["public"],obj["states"],obj["masks"],
                                            legal,argmax,tally) for k in agents}
            chooser = Decide(name,actors,two,gate,tally)
            law,states = ver.forward(graph,chooser,tally)
            costs[name] += cpu()-t
            check(all(set(actor.cache)==states for actor in actors.values()))
            check(set(chooser.actions)==states and all(obj["masks"][i][a] for i,a in chooser.actions.items()))
            if name=="E6":
                check(all(old[i]==a for i,a in chooser.actions.items()))
            if name=="interval":
                worst = compare_interval(chooser,graph,tally,worst)
            if name in refs:
                rec = refs[name][y]
                check(comp.decode_pmf(rec["candidate"])==law)
                tally["original_pmf_matches"] += 1
            for key,mass in law.items():
                pool[name][key] += mass/128
            hasher[name].update(encode([y,ver.encode(law)]))
            action_hasher[name].update(encode([y,sorted(chooser.actions.items())]))
            cases[name] = law,states,chooser.actions
        p,r,e = cases["E6"]
        q,s,u = cases["Q46"]
        b,_,_ = cases["B17"]
        for samples in refs.values():
            check(comp.decode_pmf(samples[y]["parent"])==p)
        old_metrics = ver.metrics(p)
        row = []
        for k,(law,states,actions) in cases.items():
            stats = analysis[k]
            stats["reached"] += len(states)
            stats["more_states"] += len(states-r)
            stats["pruned"] += len(r-states)
            stats["changes_shared"] += sum(actions[i]!=e[i] for i in states&r)
            stats["timing_mismatches_vs_q"] += sum(actions[i]!=u[i] and
                                                   min(actions[i],u[i])<4 for i in states&s)
            stats["different_reach_vs_q"] += int(s!=states)
            stats["same_as_q"] += int(law==q)
            stats["dominates_or_equals_q"] += int(dominance(q,law))
            additive = not comp.signed_interaction(p,q,b,law)
            stats["additive_joint"] += int(additive)
            delta = comp.improvement(old_metrics,ver.metrics(law))
            stats["regressed_vs_e6"] += int(any(x<0 for x in delta.values()))
            stats["strict_j_vs_e6"] += int(delta["J"]>0)
            if k in NEW:
                row.append([k,additive,law==p,law==q,law==b])
        evidence.append(row)
    metrics = {k:ver.metrics(dist) for k,dist in pool.items()}
    for k in MODELS:
        check(comp.display_dict(metrics[k])==prior["metrics_display"][k])
    improvement = {k:comp.improvement(metrics["E6"],m) for k,m in metrics.items()}
    def public(k):
        v = improvement[k]
        a = analysis[k]
        good = (a["additive_joint"]==a["dominates_or_equals_q"]==128 and
                a["different_reach_vs_q"]==a["timing_mismatches_vs_q"]==0 and
                min(v.values())>=0 and v["J"]>0)
        if k=="interval":
            good = good and outcomes[k]["outside_interval"]==0
        return dict(train_gate=good if k in NEW else None,counters=outcomes[k],worlds=a,
                    metrics=comp.display_dict(metrics[k]),gain=comp.display_dict(v),
                    pmf=hasher[k].hexdigest(),actions=action_hasher[k].hexdigest(),
                    exact_metrics=pin(encode(comp.exact_dict(metrics[k]))))
    public_result = dict(inputs_rechecked=check_end(),original=counts,
                         measures={k:public(k) for k in ARMS},max_bank_error=str(worst),
                         planned=pin((Path(__file__).parent/"TERMINAL_SIDE.md").read_bytes()),
                         source=pin(Path(__file__).read_bytes()),prior=SOURCES,
                         exact_interval_gain=comp.exact_dict(improvement["interval"]),
                         support=pin(encode(evidence)),train_only=True,heldout_reads=0,
                         new_weights=False,adopted=False)
    return public_result,dict(arm_cpu_ns=costs,process_cpu_ns=cpu()-start,wall_ns=clock()-begin)


if __name__=="__main__":
    resources = []
    try:
        result,cost = run(*map(Path,sys.argv[1:]),resources)
        print(json.dumps(result,sort_keys=True,indent=2))
        print(json.dumps(cost,sort_keys=True),file=sys.stderr)
    finally:
        while resources:
            os.close(resources.pop())
