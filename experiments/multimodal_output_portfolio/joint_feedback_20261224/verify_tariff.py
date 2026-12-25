"""Reprice every stored route from prior demand measurements, check finite optimization and coverage."""
from statistics import mean
from math import hypot,sqrt,prod
from itertools import product

from verify_spoken import sources,read,require
from verify_fluid import near

ACTS=("decline","send","buy","optional")
METHODS=("static","flex","fixed","switch","static_switch")


def u(v):
    return v-.45*(hypot(v-.6,.35)-.35)


def inverse(q):
    a=q-.6-.45*.35
    return .6+(a+.45*sqrt(a*a+(1.-.45**2)*.35**2))/(1.-.45**2)


def values(raw,m):
    j=4*(m//2)+m%2
    return [[raw[k][f][i] for k in ACTS for i in (j,j+2,24+m)]for f in range(6)]


def utility(v,r):
    return mean(u(x[i][0]) for x,i in zip(v,r,strict=True))


def check_plan(p,v):
    r=p["route"]
    require(len(r)==6 and all(0<=x<12 for x in r) and p["models"]==len({x%3 for x in r}))
    near(p["value"],utility(v,r))


def check(prior,v):
    for mask,q in prior["subsets"].items():
        for key in METHODS:
            check_plan(q[key],v)
            allowed=[x for x in range(6 if key.startswith("static") else 12)if int(mask)&1<<(x%3)]
            require(set(q[key]["route"])<=set(allowed))
            if key=="fixed":
                opt=max(utility(v,[x]*6)for x in allowed)
            elif key.endswith("switch"):
                opt=max(utility(v,[x]*j+[y]*(6-j))for x,y,j in product(allowed,allowed,range(7)))
            else:
                opt=mean(max(u(line[x][0])for x in allowed)for line in v)
            near(opt,q[key]["value"])
        near(q["static"]["value"],q["static_switch"]["value"])
    for size,q in prior["top"].items():
        for key in METHODS:
            check_plan(q[key],v)
            opt=max(x[key]["value"]for mask,x in prior["subsets"].items()if int(mask).bit_count()<=int(size))
            near(q[key]["value"],opt)
        check_plan(q["robust"],v)
        require(q["robust"]["models"]<=int(size))
        tests=q["diagnostics"]
        require(set(tests)=={str(i)for i in range(1,8)if i.bit_count()==int(size)})
        for mask,d in tests.items():
            require(all(int(mask)&(1<<(x%3))for x in d["route"]) and
                    d["evaluated"]+d["pruned"]==prod(d["widths"]) and
                    prod(d["widths"])+d["dominated"]==(4*int(size))**6 and
                    0<=d["upper"]-d["minimum"]<1.e-11)
        largest=max(t["minimum"]for t in tests.values())
        require(largest>=-2.e-13 and (q["worst"]>1.e-10 or q["robust"]==q["static"]))
        near(q["worst"],largest if largest>1.e-10 else 0.)


def reprice(v,route,saved):
    near(inverse(utility(v,route)),saved[0])
    for j in range(1,10):
        near(mean(x[i][j]for x,i in zip(v,route,strict=True)),saved[j])


def verify():
    a=read("tariff-plans.json")
    b=read("tariff-evaluation.json")
    sources(a)
    sources(b)
    require(len(a["reports"])==12 and a["error"]<2.e-12 and list(ACTS)==a["actions"] and
            set(b["panels"])=={"train","dev","train_more","dev_more"})
    for key,z in b["panels"].items():
        data=read("demand-"+key+".json")
        require(z["n"]==data["n"] and z["groups"]==data["groups"] and z["error"]<2.e-12)
        for i,(r,t)in enumerate(zip(a["reports"],z["reports"],strict=True)):
            v=values(data["values"],i)
            if key=="train":
                check(r,v)
            for kind in ("subsets","top"):
                for size,choices in t[kind].items():
                    for name,price in choices.items():
                        policy=r[kind][size][name]
                        reprice(v,policy["route"],price)
        for avg,lo,hi,good,bad in z["comparisons"].values():
            require(lo-1.e-12<=avg<=hi+1.e-12 and 0<=good+bad<=z["groups"])
        print(key,mean(t["top"]["2"]["flex"][0]-t["top"]["2"]["static"][0]for t in z["reports"]))


if __name__=="__main__":
    verify()
