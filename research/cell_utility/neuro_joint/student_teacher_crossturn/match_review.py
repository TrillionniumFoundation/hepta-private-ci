"""Independent retail matching by per-ordinal lists, followed by a raw-message audit."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from prefix import root,DOMAINS
from . import audit as a

check,g = a.check,a.g


def slots(repo,d,owners):
    pool = defaultdict(list)
    for key,_,episodes in a.material(repo,d,True):
        marker = root(["post-tool-matched-1",d,*key])
        rows = [[e for e in a.observe(ep) if e[1] is not None] for ep in episodes]
        for index,labels in enumerate(zip(*rows)):
            pool[index].append((marker,owners[key[0]],labels))
    return {i:sorted(v) for i,v in pool.items()}


def cold(repo,stored):
    _,air,_,_ = g.inventory(repo,g.environment(repo)[1])
    _,_,_,retail,_ = g.host.load(repo)
    source = slots(repo,"airline",{k:v.owner for k,v in air.items()})
    sink = slots(repo,"retail",retail)
    prefix = sorted((i,*entry) for i,group in source.items() for entry in group)[:24]
    profile = sorted(Counter(row[2] for row in prefix).values())
    counts = Counter(row[0] for row in prefix)
    check(profile==[7,8,9] and [counts[i] for i in range(4)]==[9,9,5,1])
    allowed = sorted({user for group in sink.values() for _,user,_ in group})

    def take(members):
        result = []
        for i in sorted(counts):
            candidates = [r for r in sink[i] if r[1] in members]
            if len(candidates)<counts[i]:
                return []
            result.extend(candidates[:counts[i]])
        return result

    proposals = []
    for group in combinations(allowed,3):
        data = take(group)
        real = Counter(r[1] for r in data)
        if len(real)==3:
            cost = sum(abs(x-y) for x,y in zip(sorted(real.values()),profile,strict=True))
            key = sorted(root(["post-turn-owner",v]) for v in group)
            proposals.append((cost,key,data))
    dist = Counter(score for score,_,_ in proposals)
    check({str(i):n for i,n in dist.items()}==stored["inventory"]["distances"])
    check(len(proposals)==stored["inventory"]["feasible"] and min(proposals)[0]==0)
    output = {}
    for tag,ret in (("by_ordinal",take(allowed)),("by_ordinal_and_owners",min(proposals)[2])):
        expected = stored["variants"][tag]["tables"]
        output[tag] = {"airline":a.train([x[-1] for x in prefix],expected["airline"]),
                       "retail":a.train([x[-1] for x in ret],expected["retail"])}
    return output


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    files = ("matched","match_actions","match_results")
    payloads = {p:(a.DIR/(p+".json")).read_bytes() for p in files}
    trained,actions,results = [json.loads(v) for v in payloads.values()]
    panels = cold(repo,trained)
    out = {}
    for key,training in panels.items():
        block = {}
        for d in DOMAINS:
            other, = [v for v in DOMAINS if v!=d]
            forecasts = [a.alternatives(training[other],training[d],x) for x in range(30)]
            block[d] = a.audit(repo,d,forecasts,actions["panels"][key],results["panels"][key][d])
        out[key] = block
    return dict(verified=out,files={p:sha256(v).hexdigest() for p,v in payloads.items()}),dict(
        total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    report,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
