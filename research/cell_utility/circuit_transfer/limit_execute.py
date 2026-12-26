"""Compile from HIA, compare each transition with the sealed Python run, then time replay."""
from bisect import bisect_right
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sys

from limit_native import Local,build
from limit_cell import Limited,censor
from prefix_replay import stream,transfers,validate,HERE,require,MODES,NONE,BUDGET


def audit(pair,prior,p,ordered):
    k = len(p.tasks)//20
    H = Local(pair,prior,len(p.tasks))
    P = Limited([[d,None,z] for d,z in prior],len(p.tasks),"learn",32)
    trace = []
    result = dict(hit=0,calls=0,feedback=0)
    for task,i in ordered:
        y0,c0 = p.responses[i][task]
        if y0:
            continue
        b = bisect_right((16,32,64,128),c0)
        j = H.request(i,b)
        act = P.request(i,b)
        require((j,H.last_offer,H.denials)==(act,P.last_offer,P.denials),"choice or rejection")
        y,c = 0,0
        if j!=NONE:
            y,c = censor(*p.responses[j][task],32)
            H.reply(H.n,j,y,c)
            P.reply(j,y,c)
            result["feedback"] += 1
            result["hit"] += y
            result["calls"] += c
        require(H.pending==P.pending==NONE and H.n==P.n and H.load==P.load,"completed")
        require(all(u==v+34*m for u,v,m in zip(H.gain,P.gain,P.load)),"updates")
        require(H.loss==[max(0,-r) for r in P.padded[:k]] and H.balance==BUDGET+P.potential,"tail")
        trace.append((i,b,j,y,c))
    result.update(requests=H.n,denials=H.denials,
                  abi_bytes=152*H.n+(56+8*k)*result["feedback"])
    return result,trace


def gather(pair,root):
    priors = json.loads((HERE/"limit_priors.json").read_bytes())
    report = json.loads((HERE/"limit_score.json").read_bytes())
    _,panels = validate(root)
    blocks = {}
    traces = []
    for key,_,_,p,_ in transfers(panels):
        prior = priors[key]["32"]
        for cluster in (False,True):
            name = key+("_project" if cluster else "_order")
            digest = sha256()
            result = {}
            for seed in range(4):
                for r in range(10):
                    s,steps = audit(pair,prior,p,stream(p,seed,r,cluster))
                    traces.append((len(p.tasks),prior,steps))
                    digest.update(bytes(j+1 for i,b,j,y,c in steps))
                    for k,v in s.items():
                        result[k] = result.get(k,0)+v
            ref = report[name]["values"]["32"]["learn"]
            require([result[k] for k in ("hit","calls","feedback","requests","denials")]==
                    [ref[k] for k in ("win","calls","retries","n","denials")],"totals")
            result["decision_sha256"] = digest.hexdigest()
            require(ref["digest"]==digest.hexdigest(),"frozen reference")
            blocks[name] = result
    return blocks,traces


def sweep(pair,traces,native):
    t0 = perf_counter_ns()
    counts = 0
    for K,prior,steps in traces:
        H = Local(pair,prior,K) if native else Limited([[d,None,z] for d,z in prior],K,"learn",32)
        for i,b,expected,y,c in steps:
            j = H.request(i,b)
            require(j==expected,"time control")
            if j!=NONE:
                if native:
                    H.reply(H.n,j,y,c)
                else:
                    H.reply(j,y,c)
                counts += 1
    wall = perf_counter_ns()-t0
    require(counts==7304,"timing steps")
    return wall


def clock(pair,traces):
    tracks = {"python":[],"hia":[]}
    for step in range(6):
        for flag in (step%2,1-step%2):
            tracks["hia" if flag else "python"].append(sweep(pair,traces,flag))
    return dict(wall_ns=tracks,median_ratio_hia_to_python=median(tracks["hia"])/median(tracks["python"]))


if __name__=="__main__":
    with TemporaryDirectory() as work:
        begin = perf_counter_ns()
        pair,meta = build(Path(sys.argv[2]),Path(sys.argv[3]),Path(work))
        compile_ns = perf_counter_ns()-begin
        blocks,traces = gather(pair,sys.argv[1])
        print(json.dumps(dict(compiler=meta,comparisons=blocks),sort_keys=True,indent=2))
        if len(sys.argv)==5:
            t = clock(pair,traces)
            with Path(sys.argv[4]).open("x") as out:
                print(json.dumps(dict(compile_ns=compile_ns,**t),sort_keys=True,indent=2),file=out)
