"""Check HIA generation and per-panel routing aggregates with no execution assets."""
from native_dispatch import evidence,check,decode
from dispatch import dispatch
from verify_spoken import read,require,sources
from pathlib import Path


def verify():
    evidence()
    r=read("dispatch-results.json")
    sources(r)
    q=read("splice-orders.json")
    meta=dict(codes=q["codes"][1],orders={k:q["orders"][k] for k in r["totals"]})
    require(check(dispatch,decode(meta))==r["checks"])
    require(r["table"]["sizes"]==[104,256] and r["table"]["data_bytes"]==(104+256)*(8+45*4*12))
    results=read("splice-evaluation.json")
    n=cost=0
    for name,p in r["reports"].items():
        reads,spend,missing=p["numbers"]
        n+=reads
        cost+=spend
        old=results["panels"][name]
        require(reads==old["n"]*36 and spend*3==reads*5 and missing==(432 if name=="train_more" else 0))
        for kind,v in p["details"].items():
            require(len(v)==10 and min(v)>=0 and v[1]<=v[0]==2*v[9]<=2*reads and v[8]>=reads)
            require(v[2:4]==[0,0] and v[6]<=v[0] and v[7]<=v[0])
            if kind!="base":
                require(v[4]>0 and v[5]>0)
            if kind=="fixed":
                require(v[9]==reads-missing and v[6]*3==v[0] and v[7]==0)
            if kind=="base":
                require(v[9]==0)
    for kind,v in r["totals"].items():
        require(v==[sum(p["details"][kind][j]for p in r["reports"].values())for j in range(10)])
    print(n,cost,r["checks"])


if __name__=="__main__":
    verify()
