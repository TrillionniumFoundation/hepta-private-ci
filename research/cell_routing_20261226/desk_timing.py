"""Separate refitting, one-pass updates, and scoring from retrieval and tool execution."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from desk_panel import body
from desk_online import ONLINE,crosscheck,final,learn_again,withdrawal
from desk_train import (METHODS,TEST,adam,audit,descent,digest,frozen,grade,pick,require,
                        score,solve,sources)

REPEATS = 31


def measure(build,predict):
    names = list(build)
    raw = {k:[] for k in names}
    infer = {k:[] for k in names}
    decisions = {}
    for step in range(-2,REPEATS):
        offset = step%len(names)
        for name in names[offset:]+names[:offset]:
            t = clock()
            model = build[name]()
            fitted = clock()-t
            t = clock()
            values = predict(model)
            served = clock()-t
            commands = tuple(values.tolist())
            require(decisions.setdefault(name,commands)==commands,"stability")
            if step>=0:
                raw[name].append(fitted)
                infer[name].append(served)
    def order(times):
        values = sorted(times)
        return [values[i] for i in (7,15,23)]
    return {k:dict(training=order(v),scoring=order(infer[k]),held=grade(decisions[k]),
                   repeated_ns=v,queries_ns=infer[k]) for k,v in raw.items()}


def study():
    groups,arms,observed = sources()
    sp,policy,prices = frozen()
    rules = learn_again(observed,arms)
    route,n,y = arms["7"]
    train = groups[route]
    details = {}
    time = {}
    for key,matrix in sp.items():
        x,z = matrix[:30],matrix[TEST]
        checks = audit(matrix,n,y,policy,key)
        commits = crosscheck(matrix,train)
        removed = withdrawal(matrix,groups,rules,key,policy)
        details[key] = dict(batch=checks,online=commits,delete=removed)
        batch = {k:(lambda method=method:method(x,n,y)) for k,method in
                 zip(METHODS,(solve,descent,adam),strict=True)}
        stream = {k:(lambda mode=k:final(x,train,mode)) for k in ONLINE}
        results = measure({**batch,**stream},lambda w:pick(score(w,z)))
        require([results[k]["held"] for k in METHODS]==checks["scores"] and
                [results[k]["held"] for k in ("inverse","one_pass")]==commits["final"] and
                results["rebuild"]["held"]==results["solve"]["held"],"timing and quality")
        time[key] = results
    return dict(fits=details,rules=rules,training=digest(observed),extraction=prices),time


if __name__=="__main__":
    result,measurement = study()
    root = Path(sys.argv[1])
    root.mkdir(mode=0o700)
    for suffix,item in (("fit",result),("times",measurement)):
        payload = body(item)+b"\n"
        (root/("desk_train_"+suffix+".json")).write_bytes(payload)
        print(suffix,len(payload),sha256(payload).hexdigest())
