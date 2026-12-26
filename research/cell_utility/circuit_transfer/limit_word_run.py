"""Two clocks for identical single-event streams and host contracts."""
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
from limit_buffer import Buffered,Local,compile_session,build,gather,check,HERE,reference
from limit_cell import Limited
from limit_word import fast


def compare(lib,simple,special,traces):
    transitions = 0
    for K,prior,steps in traces:
        a = Local(simple,prior,K)
        b = Buffered(lib,special,prior,K)
        check(reference(a)==b.state(),"initial")
        transitions += 1
        for i,z,j,y,c in steps:
            check(a.request(i,z)==b.request(i,z)==j and a.last_offer==b.last_offer,"action")
            check(reference(a)==b.state(),"pending")
            transitions += 1
            if j>=0:
                a.reply(a.n,j,y,c)
                b.reply(b.n,j,y,c)
                check(reference(a)==b.state(),"response")
                transitions += 1
    return transitions


def study(lib,simple,special,traces):
    base = {"python":None,"buffer":simple,"word":special}
    walls = {key:[] for key in base}
    cpus = {key:[] for key in base}
    for order in list(permutations(base))*2:
        for name in order:
            pair = base[name]
            t0,c0 = perf_counter_ns(),process_time_ns()
            hits = 0
            for K,prior,steps in traces:
                cell = (Buffered(lib,pair,prior,K) if pair else
                        Limited([[d,None,z] for d,z in prior],K,"learn",32))
                for i,b,j,y,c in steps:
                    check(cell.request(i,b)==j,"action")
                    if j>=0:
                        if pair:
                            cell.reply(cell.n,j,y,c)
                        else:
                            cell.reply(j,y,c)
                        hits += 1
            cpus[name].append(process_time_ns()-c0)
            walls[name].append(perf_counter_ns()-t0)
            check(hits==7304,"count")
    out = {}
    for clock,t in (("wall",walls),("cpu",cpus)):
        med = {k:median(v) for k,v in t.items()}
        out[clock] = dict(ns=t,median_ns=med,ratios_to_word={k:x/med["word"] for k,x in med.items()},
                          passes=med["word"]<min(med["buffer"],med["python"]))
    return out


def run(hia,cc,matrix,d,timefile=None):
    simple,m1 = build(hia,cc,d)
    special,m2 = fast(hia,cc,d)
    lib,bridge = compile_session(d)
    check(bridge==json.loads((HERE/"limit_buffer.json").read_bytes())["bridge"],"adapter")
    blocks,traces = gather(simple,matrix)
    check(dict(compiler=m1,comparisons=blocks)==json.loads((HERE/"limit_execute.json").read_bytes()),"initial")
    checks = compare(lib,simple,special,traces)
    if timefile:
        with timefile.open("x") as out:
            print(json.dumps(study(lib,simple,special,traces),indent=2,sort_keys=True),file=out)
    return dict(compiled=m2,checks=checks)


if __name__=="__main__":
    with TemporaryDirectory() as work:
        out = run(*map(Path,sys.argv[1:4]),Path(work),Path(sys.argv[4]) if len(sys.argv)==5 else None)
        print(json.dumps(out,indent=2,sort_keys=True))
