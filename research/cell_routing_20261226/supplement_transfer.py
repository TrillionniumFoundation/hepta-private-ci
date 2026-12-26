"""Separate senders, planner and receiver with withheld replies as controls."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from construct_fit import digest
from fourth_eval import verify
from fourth_solve import choose
from prefix import DOMAINS, HERE, require
from reselect_eval import locked
from reselect_gate import packet, select, selector
from supplement import material, merge, preserved, read_reply, read_start, request

SOURCES = ("supplement.py","supplement_transfer.py","SUPPLEMENT_PLAN.md",
           "reselect_gate.py","reselect.hepta","reselect_eval.py",
           "fourth_solve.py","fourth_frame.py","compact.py","prefix.py","sources.json")


def path(tmp,t,peer,kind):
    return tmp/f"{t}-{peer}.{kind}"


def ranks(tmp,d,fn):
    ref = locked()[d]["remove"]
    frames,side = zip(*(read_start(d,i,(tmp/f"{i}.base").read_bytes()) for i in range(3)))
    old,_,_ = material(d)
    before = side[0]+side[1]
    require(select(fn,packet(before,Counter()))==old, "old basis")
    for t in range(3):
        new = select(fn,packet(before,side[t] if t<2 else Counter()))
        require(sha256(bytes(new)).hexdigest()==ref[str(t)]["mapped"],"ranking")
        peers = [j for j in range(3) if j!=t]
        ask = peers if set(new)!=set(old) else []
        yield t,new,ask,peers,frames,side


def plan(tmp,d,fn):
    jobs = []
    for t,new,ask,*_ in ranks(tmp,d,fn):
        for i in ask:
            with path(tmp,t,i,"ask").open("xb") as f:
                f.write(request(d,t,i,new))
            jobs.append([t,i])
    return jobs


def receive(tmp,d,fn):
    old,_,m = material(d)
    ref = locked()[d]["remove"]
    report = {}
    for t,new,ask,peers,frames,side in ranks(tmp,d,fn):
        want = ref[str(t)]["new"]
        partial = sum((preserved(frames[i],old,new) for i in peers),Counter())
        require(partial[()]==ref[str(t)]["rows"],"survivors")
        def read(exclude):
            replies = {}
            for peer in ask:
                if peer==exclude:
                    continue
                raw = path(tmp,t,peer,"ask").read_bytes()
                require(raw==request(d,t,peer,new),"expected request")
                replies[peer] = read_reply(d,t,peer,raw,path(tmp,t,peer,"reply").read_bytes(),
                                           side[peer])
            return replies
        replies = read(None)
        final = merge(partial,ask,replies)
        _,params = choose(final,m)
        require(digest(params)==want,"full recovery")
        tests = []
        if ask:
            for absent in [*ask,-1]:
                # The receiver deliberately withholds one read or both for each test.
                available = read(absent) if absent>=0 else {}
                try:
                    merge(partial,ask,available)
                except ValueError as ex:
                    require(str(ex)=="missing reply","failure mode")
                else:
                    raise ValueError("incomplete accepted")
                # Counterfactual only. Missing conditional counts treated as zeros.
                approximation = sum(available.values(),partial)
                _,bad = choose(approximation,m)
                tests.append(dict(absent=len(ask)-len(available),missing_peer=absent,
                                  rejected=True,zero_filled_exact=digest(bad)==want))
        report[t] = dict(required=len(ask),matched=True,controls=tests,
                         request=sum(path(tmp,t,i,"ask").stat().st_size for i in ask),
                         response=sum(path(tmp,t,i,"reply").stat().st_size for i in ask))
    return report


def run_workers(jobs):
    start = clock()
    children = [subprocess.Popen([sys.executable,"-B",str(HERE/"supplement.py"),*map(str,job)],
                                 stdout=subprocess.PIPE) for job in jobs]
    outputs = [p.communicate()[0] for p in children]
    require(all(p.returncode==0 for p in children),"sender")
    return [json.loads(x) for x in outputs],clock()-start


def main(root,*paths):
    doc = dict(sources={p:sha256((HERE/p).read_bytes()).hexdigest() for p in SOURCES})
    for d in DOMAINS:
        with TemporaryDirectory() as name:
            tmp = Path(name)
            def host(stage):
                start = clock()
                cmd = [sys.executable,"-B",str(HERE/"supplement_transfer.py"),stage,
                       name,d,*map(str,paths)]
                raw = json.loads(subprocess.check_output(cmd))
                return raw,clock()-start
            base,startup = run_workers([["base",root,d,i,tmp/f"{i}.base"] for i in range(3)])
            require([r["frame"] for r in base]==[r["frame"] for r in verify()[d]["frames"]],
                    "unchanged initial frames")
            jobs,planning = host("plan")
            responses,elapsed = run_workers([["patch",root,d,i,path(tmp,t,i,"reply"),
                                              t,path(tmp,t,i,"ask")] for t,i in jobs])
            results,replay = host("receive")
            initial = sum((tmp/f"{i}.base").stat().st_size for i in range(3))
            require(initial==sum(r["side"]+r["frame"] for r in base),"initial")
            overhead = sum(r["response"]+r["request"] for r in responses)
            require(overhead==sum(r["response"]+r["request"] for r in results.values()),"extra")
            doc[d] = dict(base=base,cases=results,initial=initial,overhead=overhead,
                          total=initial+overhead,full=sum(r["frame"] for r in locked()[d]["frames"]),
                          ns=dict(base=startup,planning=planning,supplement=elapsed,receiver=replay))
    print(json.dumps(doc,sort_keys=True,indent=2))


if __name__=="__main__":
    if sys.argv[1] in ("plan","receive"):
        mode,name,d = sys.argv[1:4]
        with selector(*(Path(p).resolve() for p in sys.argv[4:]),{}) as (fn,_):
            operation = plan if mode=="plan" else receive
            print(json.dumps(operation(Path(name),d,fn)))
    else:
        main(*(Path(p).resolve() for p in sys.argv[1:]))
