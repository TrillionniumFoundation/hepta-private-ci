"""Cross the inherited deletion rule with two fixed parents on held-out households."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEVELS = (0,1,2,4,8)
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
    previous = []
    levels = []
    rows = []
    metrics = Counter()
    agreed = 0
    unique = []
    for w in range(3):
        fit,fp = read(f"retention_fit{w}.json")
        receipt,_ = read(f"retention_calls{w}.json")
        result,rp = read(f"retention_results{w}.json")
        other,_ = read(f"retention_referee{w}.json")
        check(fit["sequence"]==previous and fp==result["training"]==receipt["frozen"]==other["fit"])
        previous.append([fp,rp])
        agreed += other["identical"]
        service = receipt["one_run"]
        check(service["digest"]==result["traces"] and receipt["new_process_equal"])
        check(set(service["billing"])==set(result["total"])-{"oracle"})
        for name,values in result["total"].items():
            for f in COLUMNS:
                check(values[f]==sum(t[name][f] for t in result["groups"]))
            if name!="oracle":
                check(values["reads"]==service["billing"][name])
        metrics.update(fit["native"])
        metrics.update(evaluations=fit["metric_calls"],c_rank=service["rank_calls"],
                       deployment_reads=sum(service["billing"].values()))
        levels.append(fit["k"])
        for entry,stats in zip(fit["training"],result["groups"],strict=True):
            s = entry["search"]
            check(len(set(x["reads"] for x in stats.values()))==1)
            check(s["accepted"][0]=="old" and s["calls"]==740+37*len(s["accepted"]))
            metrics.update(admitted=len(s["accepted"]),singletons=int(len(s["accepted"])==1))
            check(stats["H"]==stats[s["H"]] and stats["G"]==stats[s["gepa"]])
            check(stats["inherited"]==stats[s["choices"]["D"][LEVELS.index(fit["k"])]])
            rows.append((s,stats))
        unique.append({k:result["total"][k] for k in result["total"] if k!="oracle"})
    check(len(rows)==30 and agreed==sum(s["H"]==s["gepa"] for s,_ in rows))
    return rows,metrics,levels,unique


def review():
    rows,metrics,levels,waves = join()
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
    fixed = [f"K{k}" for k in LEVELS]
    for k,label in zip(LEVELS,fixed,strict=True):
        series[label] = course("D",[k]*3)
    check(series["K1"]==series["H"] and series["K0"]==series["P"])
    sums = {name:add(t) for name,t in series.items()}
    decisions,roll = [],Counter()
    current = 1
    n_changes = 0
    effects = Counter()
    for w,actual in enumerate(levels):
        check(current==actual)
        previous = levels[max(0,w-1)]
        changes = {}
        for anchor in ("D","G"):
            left,right = (key(w,anchor,k) for k in (previous,current))
            delta = pair(add(evaluate(w,anchor,current)),add(evaluate(w,anchor,previous)))
            changes[anchor] = dict(**delta,changed=sum(x!=y for x,y in zip(left,right,strict=True)))
            effects[anchor] += delta["loss"]
            for k in LEVELS:
                roll[k] += add(evaluate(w,anchor,k))["loss"]
        changes["interaction"] = pair(changes["G"],changes["D"])
        n_changes += int(max(changes["D"]["changed"],changes["G"]["changed"])>0)
        idx = LEVELS.index(current)
        options = LEVELS[max(0,idx-1):idx+2]
        next_level = min(options,key=lambda x:(roll[x],x!=current,x))
        decisions.append(dict(previous=previous,k=current,following=next_level,swaps=changes))
        current = next_level
    def better(name,baselines):
        best = min((sums[k]["loss"],-sums[k]["hits"]) for k in baselines)
        return sums[name]["loss"]<best[0] and sums[name]["hits"]>=-best[1]
    principal = contrast(series["H"],series["G"])
    secondary = contrast(series["wrong_day"],series["median"])
    evolution = n_changes==2 and max(effects.values())<0 and better("inherited",("G","P",*FIXED,*fixed))
    # Exact oracle upper bounds. Ties may also occur between different predictions.
    def cap(menu):
        regions = [menu(s) for s,_ in rows]
        diffs = [min(t[a]["loss"] for a in names)-t["G"]["loss"]
                 for (_,t),names in zip(rows,regions,strict=True)]
        return dict(distinct=sum(any(n!=s["gepa"] for n in names)
                                 for (s,_),names in zip(rows,regions,strict=True)),
                    wins=sum(v<0 for v in diffs),best_minus_G=sum(diffs))
    barriers = dict(H=cap(lambda s:[s["H"]]),levels=cap(lambda s:s["choices"]["D"]),
                    either=cap(lambda s:s["choices"]["D"]+s["choices"]["G"]),
                    accepted=cap(lambda s:s["accepted"]),all=cap(lambda s:FIXED))
    paths = []
    for u,v in product(LEVELS,repeat=2):
        if abs(LEVELS.index(u)-1)<=1 and abs(LEVELS.index(v)-LEVELS.index(u))<=1:
            path = [1,u,v]
            paths.append(dict(levels=path,**add(course("D",path))))
    check(len(paths)==8 and metrics["evaluations"]==740*30+37*metrics["admitted"])
    return dict(metrics=metrics,levels=levels,decisions=decisions,totals=sums,
                panels=waves,compared_to_G=principal,shift_vs_median=secondary,
                shifted_vs_old=contrast(series["wrong_day"],series["old"]),
                inherited_vs_G=contrast(series["inherited"],series["G"]),changes=n_changes,
                effects=effects,strong=principal["passed"] and better("H",("P",*FIXED)),
                evolution=evolution,barriers=barriers,paths=paths)


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
