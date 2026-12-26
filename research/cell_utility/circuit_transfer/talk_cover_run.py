"""Budget-oriented future-set prediction and equal-horizon information controls."""
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from talk_cover import (BUDGETS,MASK,assess,budget,coverage,diagnostics,example,
                        joint_report,predict_joint,rank_only,solve_joint,train_joint)
from talk_design import Rows,TIMES,assemble,code,limits,need
from talk_fit import SEEDS,adam,read,ridge,wire


def clock(out, key, operation):
    t,c = perf_counter_ns(),process_time_ns()
    value = operation()
    out[key] = [perf_counter_ns()-t,process_time_ns()-c]
    return value


def equalize(data, k):
    early = data[k].keep(data[k].size >= 4)
    end = data[4]
    need(np.array_equal(early.file,end.file) and np.array_equal(early.size,end.size))
    return Rows(early.file,early.size,early.z,end.count)


def independent_scores(a, b, times):
    x,y = a.z,a.y
    params = clock(times,"set_fit",lambda:ridge(x,y))
    scores = clock(times,"set_score",lambda:b.z@params)
    reference = {j:rank_only(scores,j) for j in BUDGETS}
    rows = {"set":assess(b.y, code(scores>=.5), reference, reference)}
    for seed in SEEDS:
        name = "bp"+str(seed)
        p = clock(times,name+"_fit",lambda:adam(x,y,48,seed))
        s = clock(times,name+"_score",lambda:read(p,b.z))
        rows[name] = assess(b.y,code(s>=.5),{j:rank_only(s,j) for j in BUDGETS}, reference)
    return reference,rows


def examine(a, b):
    times = {}
    reference,rows = independent_scores(a,b,times)
    x,y = a.z,a.y
    target = code(y)
    hist = np.bincount(target,minlength=len(MASK))/len(x)
    rows["prior_joint"] = joint_report(b.y,np.broadcast_to(hist,(len(b.z),len(MASK))),reference)
    params = clock(times,"joint_fit",lambda:solve_joint(x,target))
    checks = diagnostics(x,y,params)
    scores = clock(times,"joint_score",lambda:b.z@params)
    rows["joint"] = joint_report(b.y,scores,reference)
    def decode():
        values = coverage(scores)
        return {j:budget(values,j) for j in BUDGETS}
    for i in range(3):
        clock(times,f"joint_decode{i}",decode)
    folded = clock(times,"fold",lambda:coverage(params))
    def direct():
        values = b.z@folded
        return {j:budget(values,j) for j in BUDGETS}
    chosen = clock(times,"fold_score",direct)
    naive = decode()
    checks["disagree"] = [int((chosen[j]!=naive[j]).sum()) for j in BUDGETS]
    for seed in SEEDS:
        name = "full"+str(seed)
        p = clock(times,name+"_fit",lambda:train_joint(x,target,seed))
        s = clock(times,name+"_score",lambda:predict_joint(p,b.z))
        rows[name] = joint_report(b.y,s,reference)
    return dict(models=rows,check=checks),times


def run(folder):
    times = {}
    a,b,_ = clock(times,"load",lambda:assemble(folder))
    main,control = {},{}
    for k in TIMES:
        key = str(k)
        main[key],times[key] = examine(a[k],b[k])
        p,q = equalize(a,k),equalize(b,k)
        if k == 4:
            estimates = {m:v for m,v in main[key]["models"].items() if m=="set" or m.startswith("bp")}
        else:
            times["same"+key] = {}
            _,estimates = independent_scores(p,q,times["same"+key])
        control[key] = dict(bounds=limits(q),scores=estimates)
    return dict(main=main,control=control,example=example()),times


if __name__ == "__main__":
    scores,times = run(sys.argv[1])
    Path(sys.argv[2]).write_text(wire(times))
    print(wire(scores),end="")
