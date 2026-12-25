"""Check exact coverage and the reported charge-per-extra-time conversion."""
import itertools
from statistics import mean
from collections import Counter

from verify_spoken import read,require,sources


def summarize(r,other):
    rows=r["records"]
    ref=read("dispatch-results.json")
    totals={}
    for key,v in ref["reports"].items():
        a=[t for t in rows if t["panel"]==key]
        require(len(a)==36 and sum(t["calls"]for t in a)==v["numbers"][0] and
                sum(t["active"]for t in a)==v["details"]["fixed"][-1])
        require({(t["match"],t["fee"])for t in a}==set(itertools.product(range(12),[0,1,4])))
        order=Counter(tuple(t["order"])for t in a)
        require(len(order)==6 and set(order.values())=={6})
        for t in a:
            require(set(t["order"])==set(t["ns"])=={"paid","table",other} and min(t["ns"].values())>0)
            for m,ns in t["ns"].items():
                totals[m]=totals.get(m,0)+ns
    require(len(rows)==144 and r["prep_ns"]>=0 and sum(totals.values())<r["seconds"]*1.e9)
    return totals


def verify():
    a=read("dispatch-miss.json")
    b=read("dispatch-cost.json")
    for x in [a,b]:
        sources(x)
    for t,n in [("2",1248),("3",3072)]:
        q=a["cases"][t]
        require(set(q)=={"1","2","4","8","16",str(n//48)})
        for width,v in q.items():
            require(v["rows"]==n and max(v["maximum"])<1.2e-6 and
                    (min(v["changed"])>0 if int(width)<4 else max(v["changed"]+v["maximum"])==0))
    require(b["probes"]==96)
    t=summarize(b,"live")
    print(t,"live-comparison",sum(x["ns"]["table"]<x["ns"]["live"]for x in b["records"]))
    results=read("splice-evaluation.json")["panels"]
    for k,v in results.items():
        rows=[x for x in b["records"]if x["panel"]==k]
        extra=sum(x["ns"]["table"]-x["ns"]["paid"]for x in rows)*1.e-9/sum(x["active"]for x in rows)
        tol=min(r["fixed"]["charge"]["lo"]for r in v["reports"])
        print(k,extra,tol/extra if extra>0 else None)


if __name__=="__main__":
    verify()
