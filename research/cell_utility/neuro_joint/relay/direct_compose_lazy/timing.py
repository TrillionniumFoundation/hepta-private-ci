from statistics import median
from collections import defaultdict
import gc,sys
from prefix import DOMAINS,encoded
from ..direct_compose_patch.timing import timed,summary,threshold
from .run import prerequisites,env,HERE,json,check,queries
from .study import KINDS,build,one,order_state

REPEATS = 5


def clocks(archive,d,docs,control,previous):
    engine = env(archive,d)
    frames = queries(archive,d,engine,docs[0][d],docs[1][d],control,False)
    events = {m:defaultdict(list) for m in KINDS}
    startup = []
    for rep in range(REPEATS):
        gc.collect()
        extra,cost = timed(lambda:env(archive,d))
        startup.append(cost)
        del extra
        for kind in KINDS[rep:]+KINDS[:rep]:
            gc.collect()
            v = events[kind]
            indexes,setup = timed(lambda:build(engine.base,kind))
            first,cost1 = timed(lambda:one(indexes,frames,kind))
            fingerprint = order_state(indexes)
            second,cost2 = timed(lambda:one(indexes,frames,kind))
            check(first==second and order_state(indexes)==fingerprint,"stationarity")
            for k,item in (("setup",setup),("first",cost1),("second",cost2)):
                v[k].append(item)
            del first,second,indexes
    result = dict(load=summary(startup),modes={})
    for m,parts in events.items():
        row = result["modes"][m] = {k:summary(p) for k,p in parts.items()}
        totals = {}
        for n in (1,10,100):
            ready = [parts["setup"][i]["cpu"]+parts["first"][i]["cpu"]+(n-1)*parts["second"][i]["cpu"]
                     for i in range(REPEATS)]
            requires = m not in ("raw","zlib")
            cold = [cpu+int(requires)*extra["cpu"] for cpu,extra in zip(ready,startup,strict=True)]
            bytes_used = n*previous[m]["warm_bytes"]+previous[m]["setup"]
            totals[n] = dict(ready_cpu_ns=median(ready),cold_cpu_ns=median(cold),ready_bytes=bytes_used,
                             cold_bytes=bytes_used+int(requires)*control["database_bytes"])
        row["scenario"] = totals
    for mode,record in result["modes"].items():
        for n,t in record["scenario"].items():
            z = result["modes"]["zlib"]["scenario"][n]
            for tag in ("ready","cold"):
                saved = z[tag+"_bytes"]-t[tag+"_bytes"]
                extra = t[tag+"_cpu_ns"]-z[tag+"_cpu_ns"]
                t[tag+"_vs_zlib"] = threshold(saved,extra)
    return result


def benchmark(archive):
    source,docs,control = prerequisites()
    data = json.loads((HERE/"results.json").read_bytes())
    check(data["source"]==source,"source")
    return dict(source=source,repeats=REPEATS,domains={
        d:clocks(archive,d,docs,control[d],data["domains"][d]["modes"]) for d in DOMAINS})


if __name__=="__main__":
    print(encoded(benchmark(sys.argv[1])).decode())
