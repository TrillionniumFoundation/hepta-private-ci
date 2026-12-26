"""Compare compiled support routing with its dense origin and weak controls."""
from itertools import combinations
import json
from pathlib import Path
import struct
import sys
import time

import numpy as np

from prefix import DOMAINS,Q,root
from transfer_domain.recursive.agreement import collect,workflow,train,others,groups,stats,scores
from transfer_domain.recursive.consensus import predict
from transfer_domain.recursive.integer import exact
from transfer_domain.score import decide
from .check import require,HERE
from .emit_gate import generate
from .joint import run_native
from .supports import reduce,evaluate


def wire(x):
    require(1<=len(x)<=65536 and x.shape==(len(x),65) and np.isin(x,[0,1]).all()
            and (x[:,64]==1).all(),"wire profile")
    return struct.pack("<4sI",b"HSG1",len(x))+np.packbits(x[:,:64],axis=1,bitorder="little").tobytes()


def perturb(reference):
    base = reference.copy()
    rows = [base]
    for width in (1,2):
        for mask in combinations(range(64),width):
            a = base.copy()
            a[list(mask)] ^= 1
            rows.append(a)
    return np.stack(rows)


def original(x,old,first,pool):
    off = (x@old!=0).any(axis=1)
    distinct = (x@first!=0).any(axis=1)
    u = x[:,23]==1
    z = np.zeros(len(x),dtype=np.int64)
    z[off&~u&~(x@pool[0].null!=0).any(axis=1)] = 1
    z[off&u&~distinct&~(x@pool[1].null!=0).any(axis=1)] = 2
    return z


def suite(anchor,observed,old,first,pool,cold,warm):
    rng = np.random.default_rng(24122680)
    random = rng.integers(0,2,(65536,65))
    random[:,64] = 1
    cases,counts = {},{}
    for name,x in [("evaluation",observed),("source",anchor),
                   ("near",perturb(anchor[0])),("random",random),
                   ("boundary",np.array([[0]*64+[1],[1]*65])),
                   ("single",observed[:1])]:
        ref = original(x,old,first,pool)
        z = evaluate(x,cold,warm)
        require(np.array_equal(ref,z),"sparse mismatch")
        counts[name] = np.bincount(z,minlength=3).tolist()
        cases[name] = (wire(x),4*len(x)+11,0,0,ref)
    raw,cap,_,_,_ = cases["single"]
    for k,data,code,out in [("empty",b"",101,cap),("short",raw[:7],101,cap),
                            ("cut",raw[:-1],101,cap),("tail",raw+b" ",101,cap),
                            ("small",raw,101,3),("format",b"WHSG"+raw[4:],102,cap),
                            ("zero",raw[:4]+bytes(4),102,cap),
                            ("limit",raw[:4]+struct.pack("<I",65537),102,cap)]:
        cases[k] = data,out,0,code,None
    for i in range(13):
        cases["time-"+str(i)] = cases["evaluation"]
    return cases,counts


def compare(values,pool,p0,cold,warm,old,first):
    ref = json.loads((HERE.parent/"transfer_domain/recursive/agreement_results.json").read_bytes())
    panels,draws = {},{}
    rng = np.random.default_rng(24122674)
    for name,(domain,(x,y,ids)) in values.items():
        n = len(set(ids))
        if domain not in draws:
            draws[domain] = rng.integers(0,n,(12000,n))
        labels,index,mean = groups(ids)
        require(root(labels.tolist())==ref["panels"][name]["roster"],"task drift")
        code = evaluate(x,cold,warm)
        base = x@p0
        source = mean(scores(base,y))
        # This call also rechecks the registered NumPy selection, including final Q24 ties.
        ctx = (base,base,(x@old!=0).any(axis=1),~(x@first!=0).any(axis=1))
        expected,r = predict(x,ctx,pool)
        require(np.array_equal(r,code!=0),"dense recheck")
        main = mean(scores(expected,y))
        no = x[:,23]==0
        last = x[:,55]==1
        history = x[:,63]==1
        def select(visible):
            return np.where(no,1,2*visible.astype(np.int64))
        methods = dict(exact=code,parent=np.zeros(len(x),dtype=np.int64),
            last=np.where((code==2)&~last,0,code),history=np.where((code==2)&~history,0,code),
            unguarded=select(last|history),constant=np.where(code==1,3,code))
        heads = np.stack([base,x@pool[0].anchored,x@pool[1].anchored,
                          np.tile([0,Q],(len(x),1))])
        report = {}
        for k,m in methods.items():
            z = heads[m,np.arange(len(x))]
            rows = mean(scores(z,y))
            b = stats(domain,rows-source,draws[domain])
            if k=="exact":
                target = ref["panels"][name]["models"]["primary"]
                require(np.array_equal(z,expected) and b["pass16"]==target["pass16"] and
                        b["pass95"]==target["pass95"] and abs(b["brier"]-target["brier"])<1e-12,
                        "registered metrics")
                # Task labels are excluded, retain a distribution of paired task differences.
                b["task_deltas"] = np.round((rows-source)[:,:2],10).tolist()
            v = rows-main
            b["vs_exact"] = stats(domain,v,draws[domain])
            b["different_route"] = int((m!=code).sum())
            b["different_action"] = int((decide(z)!=decide(expected)).sum())
            b["changed_tasks"] = len(set(index[m!=code]))
            report[k] = b
        panels[name] = report
    return panels,{k:{flag:sum(v[k][flag] for v in panels.values())
               for flag in ("pass95","pass16","different_route","different_action")} for k in report}


def run(chain,toolchain,compiler,archive,folder,repo):
    raw,p0,chunks,early,_ = collect(archive,folder)
    anchor = raw.astype(np.int64)
    data = workflow(folder,set(early["o4"][2]))
    pool = train(data.keep(data.valid),anchor,p0)
    old = exact(anchor)[0]
    first = exact(np.vstack([x for x,y in chunks]))[0]
    cold,warm,audit = reduce(anchor,chunks,pool)
    source = generate(cold,warm)
    values = {name:(name if name in DOMAINS else "telecom",p) for name,p in early.items()}
    values.update(others(repo,folder))
    observed = np.vstack([x for _,(x,y,ids) in values.values()]).astype(np.int64)
    cases,counts = suite(anchor,observed,old,first,pool,cold,warm)
    panels,methods = compare(values,pool,p0,cold,warm,old,first)
    host = {}
    for k,f in [("pack",wire),("dense",lambda x:original(x,old,first,pool)),
                ("sparse",lambda x:evaluate(x,cold,warm))]:
        t = []
        for _ in range(13):
            start = time.perf_counter_ns()
            result = f(observed)
            t.append(time.perf_counter_ns()-start)
            if k=="pack":
                require(result==cases["evaluation"][0],"pack")
            else:
                require(np.array_equal(result,cases["evaluation"][-1]),"branch")
        host[k] = t
    native = []
    for i in range(2):
        _,view = run_native(chain,toolchain,compiler,{},source,cases)
        native.append(view.pop("measurement"))
        if i:
            require(previous==view,"rebuild")
        previous = view
    return dict(native=view,times_ns=dict(host=host,native=native),rank=audit,counts=counts,
                panels=panels,summary=methods,generated_bytes=len(source))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,indent=2))
