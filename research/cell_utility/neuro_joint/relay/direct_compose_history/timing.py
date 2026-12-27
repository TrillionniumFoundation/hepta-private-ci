import sys
from prefix import DOMAINS,encoded
from ..direct_compose_patch.timing import timed,summary
from .run import HERE,env,check,json,prerequisites,requests
from .study import MODES,experiment


def benchmark(archive):
    source,docs,control = prerequisites()
    old = json.loads((HERE/"results.json").read_bytes())
    check(old["source"]==source,"source")
    out = dict(source=source,repeats=5,domains={})
    for d in DOMAINS:
        engine = env(archive,d)
        rows = requests(archive,d,engine,docs[0][d],docs[1][d],control[d],False)
        series = {mode:[] for mode in MODES}
        for rep in range(-1,5):
            n = rep%len(MODES)
            for m in MODES[n:]+MODES[:n]:
                job,cost = timed(lambda:experiment(rows,m,"task"))
                check(job["cost"]==old["domains"][d]["policies"]["task"][m]["cost"],"cost")
                if rep>=0:
                    series[m].append(cost)
        out["domains"][d] = {k:summary(values) for k,values in series.items()}
    return out


if __name__=="__main__":
    print(encoded(benchmark(sys.argv[1])).decode())
