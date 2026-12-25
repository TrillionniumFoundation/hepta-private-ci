"""Paid and mixed tables have the same key support and physical access count."""
from collections import Counter
from statistics import median
from verify_spoken import read,require,sources


def verify():
    a=read("dispatch-index.json")
    sources(a)
    b=read("dispatch-memo.json")
    sources(b)
    require(a["width"]==[8,52,415,984] and a["training_reads"]==7680 and
            a["bytes"]==sum(a["width"])*(8+12*4*(4+43+3)))
    rows=a["records"]
    require(len(rows)==144 and len(b["records"])==len(rows))
    orders=Counter(tuple(x["order"])for x in rows)
    require(len(orders)==6 and set(orders.values())=={24})
    for r,z in zip(rows,b["records"],strict=True):
        require(all(r[k]==z[k]for k in ("panel","match","fee","calls","active")))
        require(set(r["order"])==set(r["ns"])=={"single","pair","live"} and min(r["ns"].values())>0)
        require(r["decisions"]==z["counts"][0] and r["misses"][:2]==[0,0] and
                len(r["misses"])==4 and min(r["misses"])>=0 and max(r["misses"])<=r["calls"])
    seconds={k:sum(r["ns"][k] for r in rows)/1.e9 for k in rows[0]["ns"]}
    require(sum(seconds.values())+a["prep_ns"]*1.e-9<a["seconds"])
    print(seconds)
    for k in ["live","single"]:
        ratio=[r["ns"]["pair"]/r["ns"][k]for r in rows]
        print("pair over",k,sum(v<1. for v in ratio),median(ratio))
    for p in ("train","train_more","dev","dev_more"):
        print(p,[sum(t["misses"][j]for t in rows if t["panel"]==p)for j in range(4)])


if __name__=="__main__":
    verify()
