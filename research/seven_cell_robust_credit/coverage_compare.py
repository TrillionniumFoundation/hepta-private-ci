"""Joint accounting for complete coverage, two Pareto seeds and week-level robustness."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEVELS = (0,1,2,3,4)
FIXED = ("old","mixed","wrong_day","slow","median","flat")
COLUMNS = ("loss","hits","reads")


def check(value):
    if not value:
        raise ValueError("retention accounting")


def read(key):
    raw = (HERE/key).read_bytes()
    return json.loads(raw),sha256(raw).hexdigest()


def pair(a,b):
    return {f:a[f]-b[f] for f in COLUMNS}


def contrast(xs,ys):
    rows = [pair(a,b) for a,b in zip(xs,ys,strict=True)]
    signed = [sum(v["loss"] for v in rows[i:i+10]) for i in range(0,len(rows),10)]
    totals = {f:sum(x[f] for x in rows) for f in COLUMNS}
    check(all(r["reads"]==0 for r in rows))
    wins = sum(t["loss"]<0 for t in rows)
    ties = sum(t["loss"]==0 for t in rows)
    return dict(**totals,wins=wins,ties=ties,waves=signed,
                passed=wins>=24 and sum(e<0 for e in signed)>=2
                and totals["loss"]<0 and totals["hits"]>=0)


def join():
    previous,levels,waves,rows = [],[],[],[]
    metrics = Counter()
    for w in range(3):
        fit,fp = read(f"coverage_fit{w}.json")
        receipt,_ = read(f"coverage_calls{w}.json")
        result,rp = read(f"coverage_results{w}.json")
        other,_ = read(f"coverage_referee{w}.json")
        check(fit["sequence"]==previous and fp==result["training"]==receipt["frozen"]==other["fit"])
        check(fit["previous"]==(levels[-1] if levels else 2))
        previous.append([fp,rp])
        levels.append(fit["k"])
        service = receipt["one_run"]
        check(service["digest"]==result["traces"] and receipt["new_process_equal"])
        check(set(service["billing"])==set(result["total"])-{"oracle"})
        for name,stats in result["total"].items():
            check(all(stats[f]==sum(t[name][f] for t in result["groups"]) for f in COLUMNS))
            if name!="oracle":
                check(stats["reads"]==service["billing"][name])
        metrics.update(fit["metric_calls"])
        metrics.update(fit["native"])
        metrics.update(deployment_reads=sum(service["billing"].values()),c_rank=service["rank_calls"])
        for entry,t in zip(fit["training"],result["groups"],strict=True):
            s = entry["search"]
            check(all(s[g]["calls"]==740+37*len(s[g]["accepted"]) for g in ("G","S")))
            check(s["G"]["start"]=="old" and s["S"]["start"]=="slow")
            check(len({v["reads"] for v in t.values()})==1)
            rows.append((s,t))
        waves.append(result["total"])
    check(len(rows)==30 and metrics["full"]==19980)
    check(metrics["rank"]==28*sum(metrics[g] for g in ("G","S","full")))
    return rows,levels,waves,metrics


def review():
    rows,levels,waves,metrics = join()
    def key(w,anchor,k):
        return [s["choices"][anchor][LEVELS.index(k)] for s,t in rows[w*10:w*10+10]]
    def evaluate(w,anchor,k):
        names = key(w,anchor,k)
        return [t[name] for (_,t),name in zip(rows[w*10:w*10+10],names,strict=True)]
    def add(data):
        return {f:sum(s[f] for s in data) for f in COLUMNS}
    def course(anchor,path):
        return [t for w,level in enumerate(path) for t in evaluate(w,anchor,level)]
    series = {k:[t[k] for _,t in rows] for k in rows[0][1]}
    fixed = [f"U{k}" for k in LEVELS]
    for k,label in zip(LEVELS,fixed,strict=True):
        series[label] = course("slow",[k]*3)
    check(series["H"]==series["U2"] and series["strict"]==series["U4"])
    check(series["P"]==course("old",[0]*3) and series["D"]==course("old",[2]*3))
    check(series["inherited"]==course("slow",levels))
    sums = {name:add(t) for name,t in series.items()}
    decisions = []
    totals = Counter()
    current = 2
    changed = 0
    effects = Counter()
    for w,actual in enumerate(levels):
        check(current==actual)
        previous = levels[max(0,w-1)]
        swaps = {}
        for start in ("old","slow"):
            a,b = (key(w,start,level) for level in (previous,current))
            delta = pair(add(evaluate(w,start,current)),add(evaluate(w,start,previous)))
            swaps[start] = dict(**delta,changed=sum(x!=y for x,y in zip(a,b,strict=True)))
            effects[start] += delta["loss"]
            for v in LEVELS:
                totals[v] += add(evaluate(w,start,v))["loss"]
        swaps["interaction"] = pair(swaps["slow"],swaps["old"])
        changed += int(swaps["old"]["changed"]+swaps["slow"]["changed"]>0)
        options = [k for k in LEVELS if abs(current-k)<=1]
        new = min(options,key=lambda v:(totals[v],v!=current,v))
        decisions.append(dict(prior=previous,active=current,new=new,swaps=swaps))
        current = new
    paths = []
    for u,v in product(LEVELS,repeat=2):
        if abs(u-2)<=1 and abs(v-u)<=1:
            path = [2,u,v]
            paths.append(dict(levels=path,**add(course("slow",path))))
    check(len(paths)==9)
    def better(name,baselines):
        best = min((sums[k]["loss"],-sums[k]["hits"]) for k in baselines)
        return sums[name]["loss"]<best[0] and sums[name]["hits"]>=-best[1]
    comparisons = {k:contrast(series["H"],series[k]) for k in ("G","S","P","A0","D","slow","strict")}
    success = comparisons["G"]["passed"] and comparisons["S"]["passed"]
    coverage = contrast(series["P"],series["A0"])
    coverage["passed"] = coverage["loss"]<0 and coverage["hits"]>=0 and sum(x<0 for x in coverage["waves"])>=2
    strong = success and better("H",("P","A0",*FIXED))
    evo = changed==2 and max(effects.values())<0 and better("inherited",("G","S","P","A0",*FIXED,*fixed))
    menus = {}
    for label,pool in (("both",lambda s:set(s["G"]["accepted"]+s["S"]["accepted"])),
                       ("full",lambda s:FIXED),
                       ("levels",lambda s:s["choices"]["slow"]),
                       ("G",lambda s:s["G"]["accepted"]),("S",lambda s:s["S"]["accepted"])):
        scores = [min(table[name]["loss"] for name in pool(s)) for s,table in rows]
        menus[label] = dict(best=sum(scores),**{k:sum(x<t[k]["loss"] for x,(_,t) in zip(scores,rows,strict=True))
                                             for k in ("G","S","slow")})
    extra = []
    for i,(s,table) in enumerate(rows):
        if s["P"]!=s["A0"]:
            check(s["P"] not in s["G"]["accepted"])
            extra.append([i,*[table["P"][k]-table["A0"][k] for k in ("loss","hits")]])
    check(sum(r[1] for r in extra)==coverage["loss"])
    return dict(totals=sums,waves=waves,main=comparisons,engines=success,strong=strong,
                changed=changed,effects=effects,levels=levels,decisions=decisions,paths=paths,
                evolution=evo,coverage=coverage,additional=extra,menus=menus,metrics=metrics,
                different=sum(s["G"]["winner"]!=s["S"]["winner"] for s,t in rows))


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
