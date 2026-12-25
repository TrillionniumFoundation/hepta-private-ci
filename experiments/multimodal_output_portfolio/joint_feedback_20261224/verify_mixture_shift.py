"""Independent enumeration of all head orders and checks on transport."""
from itertools import permutations
from statistics import mean

from verify_fluid import near
from verify_spoken import require,read,sources


def verify(item):
    v=item["value"]
    require(len(v)==16)
    credit=[0.]*4
    for order in permutations(range(4)):
        seen=0
        for j in order:
            new=seen+(1<<j)
            credit[j]+=(v[new]-v[seen])/24.
            seen=new
    for x,y in zip(credit,item["shapley"],strict=True):
        near(x,y)
    near(sum(credit),v[-1]-v[0])
    return v[-1]-v[0]


def main():
    a=read("mixture-shift.json")
    sources(a)
    require(a["error"]<2.e-12)
    for group,steps in a["transport"].items():
        prev=0.
        for t in steps:
            require(prev-1.e-12<=t["tv"]<=1. and 1.<=t["effective"]<=t["support"]+1.e-10<=7680.+1.e-10
                    and t["ratio"]>=1.-1.e-12 and t["error"]<2.e-12)
            prev=t["tv"]
    for version,rows in a["records"].items():
        z=read(version+"-evaluation.json")
        sources(z)
        require(len(rows)==24)
        for i,row in enumerate(rows):
            for group,panel in z["panels"].items():
                u=row[group] if group=="train" else row[group]["target"]
                verify(u)
                for idx,k in ((0,"on"),(-1,"everyone")):
                    near(u["value"][idx],panel["models"][i][k]["recursive"])
                if group!="train":
                    v=row[group]
                    require(len(v["path"])==6)
                    for j,t in ((0,row["train"]),(-2,v["transported"]),(-1,u)):
                        near(v["path"][j],verify(t))
        for group in a["transport"]:
            changes=[mean(t[group]["path"][i+1]-t[group]["path"][i] for t in rows) for i in range(5)]
            print(version,group,"history",sum(changes[:4]),"within",changes[-1])


if __name__=="__main__":
    main()
