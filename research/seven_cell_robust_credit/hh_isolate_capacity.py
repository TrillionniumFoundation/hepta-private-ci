"""Exact storage and movement bounds. All outcomes are retrospective, not rerun services."""
from collections import Counter
from itertools import combinations,product
import json

from cache_tasks import HERE,require

ORDER = ("old","mixed","wrong_day","slow","median","flat")
LEVELS = range(6)


def score(group,keys):
    chosen = [group["extra"][k] for k in keys]
    return (sum(s["loss"] for s in chosen),-sum(s["hits"] for s in chosen),len(chosen))


def popular(group,k):
    return sorted(group["extra"],key=lambda v:(-group["extra"][v]["homes"],ORDER.index(v)))[:k]


def best(group,k):
    items = group["extra"]
    order = sorted(items,key=lambda v:(items[v]["loss"],-items[v]["hits"],ORDER.index(v)))
    keep = [v for v in order if score(group,[v])<(0,0,0)][:k]
    value = score(group,keep)
    exact = min(score(group,subset) for n in range(k+1) for subset in combinations(items,n))
    require(value==exact,"subset")
    return keep


def cost(groups,path,choice):
    require(len(groups)==30 and len(path)==3,"scope")
    bill = Counter()
    periods = [Counter() for _ in range(3)]
    for i,group in enumerate(groups):
        w = group["wave"]
        require((w,group["group"])==divmod(i,10),"chronology")
        keep = choice(group,path[w])
        base = group["baseline"]
        delta,miss,n = score(group,keep)
        changes = [group["extra"][v] for v in keep]
        data = dict(loss=base["loss"]+delta,hits=base["hits"]-miss,reads=base["reads"],
                    models=1+n,extra_trees=n*48,bytes=group["size"]+sum(v["bytes"] for v in changes),
                    wins=int(delta<0),ties=int(delta==0),delta=delta,additional_hits=-miss,
                    routed=sum(v["homes"] for v in changes),swaps=sum(v["swaps"] for v in changes),
                    changed=sum(v["changed"] for v in changes))
        bill.update(data)
        periods[w].update(data)
    return dict(total=bill,periods=periods)


def capacity(groups,oracles):
    base = sum(r["baseline"]["loss"] for r in groups)
    stats = [v["loss"] for g in groups for v in g["extra"].values()]
    gains = sorted(v for v in stats if v<0)
    maxwin = sum(any(v["loss"]<0 for v in g["extra"].values()) for g in groups)
    require(maxwin==oracles[-1]["total"]["wins"],"strict possibility")
    # Independent budget dynamic program. At each group, convolve all choices of at most k extras.
    dp = [0]*(len(stats)+1)
    for group in groups:
        curves = [score(group,best(group,n))[0] for n in LEVELS]
        dp = [min(dp[x-j]+curves[j] for j in range(min(x,5)+1)) for x in range(len(dp))]
    require(dp==[sum(gains[:i]) for i in range(len(dp))],"global capacity")
    require(base+dp[-1]==oracles[-1]["total"]["loss"],"global saturation")
    return dict(possible=maxwin,minimum_extra_for_24=24 if maxwin>=24 else None,
                unrestricted_group_budget=[base+v for v in dp],
                requested=len(stats),beneficial=len(gains),
                brute_subsets=sum(2**len(g["extra"]) for g in groups))


def transfer(groups,methods):
    path = [1]
    updates = []
    for w in (1,2):
        k = path[-1]
        def key(level):
            previous = methods[level]["periods"][:w]
            return (sum(r["loss"] for r in previous),-sum(r["hits"] for r in previous),level!=k,level)
        new = min((t for t in LEVELS if abs(t-k)<=1),key=key)
        path.append(new)
        old,child = (methods[t]["periods"][w] for t in (k,new))
        # The only affected households belong to one additional or removed expert per group.
        changes = 0
        for g in groups[10*w:10*w+10]:
            dropped = set(popular(g,k))^set(popular(g,new))
            require(len(dropped)<=1,"one step")
            changes += sum(g["extra"][v]["changed"] for v in dropped)
        gain = old["loss"]-child["loss"]
        hits = child["hits"]-old["hits"]
        updates.append(dict(wave=w,previous=k,chosen=new,changed=changes,loss_saved=gain,hits_added=hits,
                            passed=changes>0 and gain>0 and hits>=0))
    observed = cost(groups,path,popular)["total"]
    paths = []
    for j,t in product(LEVELS,repeat=2):
        if abs(j-1)>1 or abs(t-j)>1:
            continue
        sequence = [1,j,t]
        total = cost(groups,sequence,popular)["total"]
        better = all(total["loss"]<p["total"]["loss"] and total["hits"]>=p["total"]["hits"] for p in methods)
        good = True
        for w in (1,2):
            old,new = (methods[k]["periods"][w] for k in sequence[w-1:w+1])
            good = good and new["loss"]<old["loss"] and new["hits"]>=old["hits"]
        paths.append(dict(sequence=sequence,loss=total["loss"],hits=total["hits"],wins=total["wins"],
                          dominates=better,steps=good,passed=better and good))
    selected = next(t for t in paths if t["sequence"]==path)
    require(all(selected[k]==observed[k] for k in ("hits","loss","wins")),"selection")
    require(selected["steps"]==all(u["passed"] for u in updates) and len(paths)==8,"successions")
    return dict(path=path,updates=updates,total=observed,oracle=paths,passed=selected["passed"])


def review(groups):
    deploy = [cost(groups,[k]*3,popular) for k in LEVELS]
    upper = [cost(groups,[k]*3,best) for k in LEVELS]
    primary = deploy[-1]["total"]
    other = {s:{v:sum(g[s][v] for g in groups) for v in ("loss","hits","reads")}
             for s in ("baseline","mixed","flat","slow")}
    checks = {s:primary["loss"]<c["loss"] and primary["hits"]>=c["hits"] for s,c in other.items()}
    checks.update(wins=primary["wins"]>=24,periods=all(p["delta"]<0 for p in deploy[-1]["periods"]))
    require(all(primary["reads"]==v["reads"] for v in other.values()),"read quota")
    limits = capacity(groups,upper)
    return dict(comparators=other,actual=deploy,upper=upper,limits=limits,
                inheritance=transfer(groups,deploy),primary=checks,passed=all(checks.values()))


if __name__=="__main__":
    rows = json.loads((HERE/"hh_isolate_replay.json").read_bytes())
    print(json.dumps({k:review(groups) for k,groups in rows.items()},sort_keys=True,separators=(",",":")))
