"""Check the support counts, frozen exercise, timing denominators and budget identity."""
from statistics import median
from verify_spoken import sources,require,read


def verify():
    a=read("dispatch-closure.json")
    old=read("dispatch-index.json")
    sources(a)
    sources(old)
    require(a["width"]==[8,52,4*104,4*256] and a["training_reads"]==0 and
            a["control_reads"]==7680 and a["checked"]==sum(old["width"])*12*50)
    require(a["bytes"]==sum(a["width"])*(8+12*50*4) and a["bytes"]-old["bytes"]==41*2408)
    r=a["records"]
    require(len(r)==144 and sum(x["calls"]for x in r)==838080 and
            sum(x["calls"]*x["fee"]for x in r)==1396800)
    for v,u in zip(r,old["records"],strict=True):
        require(all(v[k]==u[k]for k in ("panel","match","fee","order","calls","active","decisions")))
        require(v["misses"]==[0,0,0,0] and set(v["ns"])==set(v["order"]) and min(v["ns"].values())>0)
    hits=[sum(t["misses"][j] for t in old["records"])for j in range(4)]
    require(hits==[0,0,432,6300])
    t={k:sum(v["ns"][k]for v in r)*1.e-9 for k in ("single","pair","live")}
    require(a["seconds"]>sum(t.values())+a["prep_ns"]*1.e-9)
    print(t,a["bytes"],a["checked"],a["prep_ns"],hits)
    for k in ("single","live"):
        ratio=[x["ns"]["pair"]/x["ns"][k]for x in r]
        print(k,sum(z<1. for z in ratio),median(ratio))


if __name__=="__main__":
    verify()
