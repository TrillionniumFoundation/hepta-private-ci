"""Fixed public repeats with charged directory traffic and per-request adaptation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from byte_cell import merge,remove,train,wire
from byte_mix import Head
from byte_mix_trial import gates,paired
from byte_trial import GROUPS,ROOT,SIZES,cells,read
from massive_panel import LANG,body,require
from suffix_directory import Directory,serve
from suffix_mix import score

PLAN = "fe583c34842c9e3e7bfb606358bae0f303832e63"
PRIOR = "8a2c779b225a9f773ec4bd1523e434a52d81bb8d374f357160cb2945191f76dd"
VARIANTS = ("all","clean")


def raw_run(head,rows,query=None,verify=False):
    results = [(*r[:4],score(r[-1],head,query,verify)) for r in rows]
    return paired(results,langs=True),max(r[-1]["gap"] for r in results)


def routed(cells,b,rows,fixed=False):
    d = Directory(cells,b)
    mask = 9 if fixed else None
    def query(keys):
        return d.rows(keys,lambda i,req:serve(cells[i],req),mask)
    ref = Head(merge(cells)) if not fixed else None
    stats,gap = raw_run(ref,rows,query,not fixed)
    cost = d.summary()
    require(sum(cost["calls"])==sum(len(r[-1].encode("utf8"))+1 for r in rows),"traffic")
    return stats,gap,cost


def check_prior(result,previous):
    for mode in VARIANTS:
        for name in GROUPS:
            x = result[mode][name]
            y = previous[mode][name]
            require(x["symbols"]==y["symbols"] and x["rows"]==y["rows"],"sample")
            require(x["rate"]["old"]==y["rate"]["mix"],"old")
            for k in ("u","z","raw","h"):
                if k in y["rate"]:
                    require(x["rate"][k]==y["rate"][k],"reference")


def sources():
    return {p:sha256((Path(__file__).parent/p).read_bytes()).hexdigest()
            for p in ("suffix_directory.py","suffix_mix.py","suffix_trial.py")}


def experiment(path):
    archive = (ROOT/"byte_mix_report.json").read_bytes()
    require(sha256(archive).hexdigest()==PRIOR,"prior")
    prior = json.loads(archive)
    names,data = read(path)
    test = data["test"]
    scales = {}
    gaps = []
    for n in SIZES:
        shards = cells(data["train"],n)
        pooled = merge(shards)
        base,gap = raw_run(Head(pooled),test)
        gaps.append(gap)
        check_prior(base,prior["scales"][str(n)])
        scales[str(n)] = base
        print("size",n,file=sys.stderr,flush=True)
    check_prior(base,prior["four"])
    route,costs = {},[]
    for b in range(5):
        res,gap,traffic = routed(shards,b,test)
        require(res==base,"bounded-equal")
        costs.append(traffic)
        gaps.append(gap)
        print("budget",b,file=sys.stderr,flush=True)
    fixed,gap,fcost = routed(shards,2,test,True)
    gaps.append(gap)
    route = dict(routed=base,fixed=fixed)
    exits = []
    for i in range(4):
        kept = shards[:i]+shards[i+1:]
        updated = merge(kept)
        require(updated==remove(pooled,shards[i]),"retained-only")
        stats,gap,traffic = routed(kept,2,test)
        gaps.append(gap)
        exits.append(dict(removed=i,pooled=wire(updated),result=stats,cost=traffic))
        print("exit",i,file=sys.stderr,flush=True)
    held,each = [],{}
    for j,name in enumerate(names):
        head = Head(train([r[-1] for r in data["train"] if r[2]!=j]))
        part = [(*r[:4],score(r[-1],head)) for r in test if r[2]==j]
        gaps.append(max(x[-1]["gap"] for x in part))
        held.extend(part)
        each[name] = paired(part)
        check_prior(each[name],prior["domains"]["by_domain"][name])
    require(len(held)==2320,"domain")
    hold = dict(overall=paired(held,langs=True),by_domain=each)
    check_prior(hold["overall"],prior["domains"]["overall"])
    conditions = gates(base,scales,route,hold)
    for mode in VARIANTS:
        conditions[mode]["beats_structure"] = [
            lang for lang in LANG if base[mode]["languages"][lang]["rate"]["mix"]
            <base[mode]["languages"][lang]["rate"]["u"]]
    return dict(plan=PLAN,sources=sources(),prior=PRIOR,full=wire(pooled),
                costs=costs,restricted=fcost,exits=exits,scales=scales,route=route,
                domains=hold,gates=conditions,maximum_gap=max(gaps),
                no_deployment=True,settlement=False,real_operators=False)


if __name__=="__main__":
    sys.stdout.buffer.write(body(experiment(Path(sys.argv[1])))+b"\n")
