"""Repeated balanced codec timing, separately from deterministic accounting."""
import gc
from statistics import median
from time import perf_counter_ns,process_time_ns
import sys
from prefix import encoded,DOMAINS
from .run import HERE,check,json,env,prerequisites
from .panel import cohort,workload
from .codec import Index,MODES,packet,expand

REPEATS = 7


def timed(fn):
    w0,c0 = perf_counter_ns(),process_time_ns()
    output = fn()
    cpu = process_time_ns()-c0
    wall = perf_counter_ns()-w0
    return output,dict(cpu=cpu,wall=wall)


def summary(points):
    return dict(raw_ns=points,median_ns={k:median(p[k] for p in points) for k in ("cpu","wall")})


def threshold(bytes_saved,cpu_ns):
    if bytes_saved<=0:
        return dict(status="no_byte_saving")
    if cpu_ns<=0:
        return dict(status="no_cpu_penalty")
    return dict(status="below",bytes_per_second=bytes_saved*10**9//cpu_ns)


def clocks(archive,d,inputs,panel):
    loads,indexes = [],[]
    for _ in range(REPEATS):
        gc.collect()
        engine,cost = timed(lambda:env(archive,d))
        loads.append(cost)
        sender,cost = timed(lambda:Index.from_base(engine.base))
        indexes.append(cost)
        del engine,sender
    engine = env(archive,d)
    sender = Index.from_base(engine.base)
    receiver = Index.from_base(engine.base)
    groups = cohort(archive,d,engine,False,False)
    states,_ = workload(groups,*inputs,"state_normal")
    receipt = panel["rules"]["state_normal"]["modes"]
    output = {mode:{k:[] for k in ("encode","decode","combined")} for mode in MODES}
    for rep in range(-1,REPEATS):
        n = rep%len(MODES)
        for mode in MODES[n:]+MODES[:n]:
            def encode():
                return [bytes(memoryview(packet(raw,sender,mode))) for raw in states]
            frames,cost1 = timed(encode)
            check(sum(map(len,frames))==receipt[mode]["counts"]["payload"],"workload")
            def decode():
                for raw,frame in zip(states,frames,strict=True):
                    value = expand(frame,receiver,mode,len(raw))
                    check(value==raw,"recovery")
            _,cost2 = timed(decode)
            if rep>=0:
                output[mode]["encode"].append(cost1)
                output[mode]["decode"].append(cost2)
                output[mode]["combined"].append({k:cost1[k]+cost2[k] for k in cost1})
    stats = {m:{k:summary(values) for k,values in phases.items()} for m,phases in output.items()}
    load = summary(loads)
    index = summary(indexes)
    raw = stats["raw"]["combined"]["median_ns"]["cpu"]
    for mode in MODES:
        extra = stats[mode]["combined"]["median_ns"]["cpu"]-raw
        saved = receipt["raw"]["warm"]-receipt[mode]["warm"]
        needs = mode in ("patch","patch_zlib","mixed")
        setup = 4*index["median_ns"]["cpu"] if needs else 0
        install = load["median_ns"]["cpu"] if needs else 0
        stats[mode]["break_even"] = dict(
            warm=threshold(saved,extra),
            ready={n:threshold(n*saved,n*extra+setup) for n in (1,10,100)},
            cold={n:threshold(n*saved-int(needs)*panel["database_bytes"],n*extra+setup+install)
                  for n in (1,10,100)})
    return dict(load=load,index=index,modes=stats,requests=len(states))


def benchmark(archive):
    source,docs = prerequisites()
    data = json.loads((HERE/"results.json").read_bytes())
    check(data["source"]==source,"source")
    return dict(source=source,repeats=REPEATS,domains={
        d:clocks(archive,d,[v[d] for v in docs],data["domains"][d]) for d in DOMAINS})


if __name__=="__main__":
    print(encoded(benchmark(sys.argv[1])).decode())
