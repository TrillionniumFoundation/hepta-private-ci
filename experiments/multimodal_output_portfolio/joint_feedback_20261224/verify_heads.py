"""Reconstruct all eight paid-policy interventions, Shapley values, and regret without model weights."""
from statistics import mean
from math import isfinite
from verify_spoken import sources,read,require
from verify_tower import close


def verify():
    obj=read("head-interventions.json")
    sources(obj)
    require(obj["exploratory"] and len(obj["panels"])==5)
    values=[]
    maximum=0.
    for name,t in obj["panels"].items():
        ref=read("stream-"+name+".json")
        sources(ref)
        require(t["n"]==ref["n"] and t["groups"]==ref["groups"] and len(t["values"])==12)
        indices=[i for i in range(24)if i&2]
        gap=0.
        for i,v,e,z in zip(indices,t["values"],t["edge"],t["terms"],strict=True):
            require(len(v)==len(z)==8 and len(e)==3 and all(isfinite(x)for x in v))
            gap=max(gap,abs(v[0]-ref["prices"]["cut"][i]),abs(v[7]-ref["prices"]["optional"][i]))
            for s in range(8):
                close(v[s],sum(x for j,x in enumerate(z)if j&s==j))
            for k in range(3):
                # Each nonempty interaction is split evenly among all its members.
                close(e[k],sum(z[j]/j.bit_count()for j in range(1,8)if j>>k&1))
            close(sum(e),v[7]-v[0])
        require(gap<2.e-10)
        close(t["gap"],gap)
        maximum=max(maximum,gap)
        prices=list(map(mean,zip(*t["values"],strict=True)))
        refprice=mean(ref["prices"]["optional"][i^2]for i in indices)
        for j,x in enumerate(prices):
            close(t["mean"][j],x-prices[0])
            close(t["control"][j],x-refprice)
        for v,(m,lo,hi,win,loss) in zip([*t["mean"],*map(mean,zip(*t["edge"])),prices[5]-prices[7]],
                  [*t["signs"],*t["marginal"],t["primary"]],strict=True):
            require(lo-1.e-12<=m<=hi+1.e-12 and 0<=win+loss<=t["groups"])
            if name=="first_lists":
                close(v,m)
        print(name,t["mean"][5],t["control"][5],prices[5]-prices[7],t["primary"][3:])
        values.append(prices)
    for j in range(8):
        close(obj["regret"][j],max(max(x)-x[j]for x in values))
        close(obj["worst"][j],min(x[j]-x[0]for x in values))
    print(maximum,"anchor gap")


if __name__=="__main__":
    verify()
