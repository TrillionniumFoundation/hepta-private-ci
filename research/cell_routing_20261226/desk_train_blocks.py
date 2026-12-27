"""Amortize timer reads and batched, warm readout calls. Keep prior single-call results."""
import json
from statistics import median
from time import perf_counter_ns as wall, process_time_ns as cpu

from desk_online import final
from desk_train import TEST,adam,descent,digest,frozen,pick,require,score,solve,sources

TRIALS = (("solve",128),("gradient",16),("adam",2),("inverse",3),("rebuild",3),("one_pass",1))
SERVE = 192


def timed(func,n):
    begin = wall()
    t = cpu()
    for _ in range(n):
        outcome = func()
    elapsed = cpu()-t
    return outcome,[(wall()-begin)/n,elapsed/n]


def measure(features,n,y,batches):
    a = features[:30]
    z = features[TEST]
    methods = {"solve":lambda:solve(a,n,y),"gradient":lambda:descent(a,n,y),"adam":lambda:adam(a,n,y)}
    data = {k:[] for k,r in TRIALS}
    observed = {}
    for i in range(-1,9):
        start = i%len(TRIALS)
        for name,reps in TRIALS[start:]+TRIALS[:start]:
            build = methods.get(name,lambda:final(a,batches,name))
            model,learn = timed(build,reps)
            choices,serve = timed(lambda:pick(score(model,z)),SERVE)
            require(observed.setdefault(name,digest(choices.tolist()))==digest(choices.tolist()),"stable")
            if i>=0:
                data[name].append([*learn,*serve])
    require(observed["solve"]==observed["inverse"]==observed["rebuild"],"same linears")
    return {k:dict(median_ns=list(map(median,zip(*v,strict=True))),
                   queries=observed[k],samples=[[round(x) for x in r] for r in v]) for k,v in data.items()}


def run():
    groups,arms,_ = sources()
    sp,_,_ = frozen()
    route,n,y = arms["7"]
    return dict(blocks=TRIALS,service=SERVE,
                results={k:measure(matrix,n,y,groups[route]) for k,matrix in sp.items()})


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
