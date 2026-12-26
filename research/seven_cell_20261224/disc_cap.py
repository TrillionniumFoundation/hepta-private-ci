"""Exact joint ceilings for a pair of bases, with primal and dual witnesses."""
from fractions import Fraction as F
from itertools import combinations,product
import json

from disc_data import HERE,BASES,check,load,h,js


def ceiling(points):
    # Each coordinate is a gain in 1/20 token units, a token is 1/16 hit.
    pure=max(min(v) for v in points)
    i=next(i for i,v in enumerate(points) if min(v)==pure)
    best=F(pure)
    left=right=i
    share=F(1)
    # Try one vertex on either side of the diagonal. Their convex combination
    # can only add a new maximum where the two coordinates agree.
    for (i,(a,b)),(j,(c,d)) in combinations(enumerate(points),2):
        if (a-b)*(c-d)>=0:
            continue
        f=F(d-c,(a-b)+(d-c))
        proposal=f*a+(1-f)*c
        check(0<f<1 and proposal==f*b+(1-f)*d,"diagonal")
        if proposal>best:
            best,left,right,share=proposal,i,j,f
    # Compute all prices such that every pure option has priced value <= best.
    lower,upper=F(0),F(1)
    for x,y in points:
        if x<y:
            lower=max(lower,(best-y)/(x-y))
        if x>y:
            upper=min(upper,(best-y)/(x-y))
        if x==y:
            check(y<=best,"balanced point")
    price=lower
    dual=max(price*x+(1-price)*y for x,y in points)
    mix=[share*x+(1-share)*y for x,y in zip(points[left],points[right],strict=True)]
    check(0<=price<=upper<=1 and min(mix)==dual==best,"exact maximin")
    return dict(pure=str(F(pure,20)),mixed=str(best/20),positive=[i for i,p in enumerate(points) if min(p)>0],
                witness=[left,right,str(share)],price=str(price),dual=str(dual/20),
                both=[str(x/20) for x in mix],separate=[str(F(max(v),20)) for v in zip(*points,strict=True)])


def points(source,mode,all_fields):
    review=source["review"]
    keys=source["access"]["ids"]
    grid=list(range(4,132)) if all_fields else keys
    columns=[]
    for b in BASES:
        row=review[b]
        threshold=max(20*row["before"][2],row["uniform_twenty"][2])
        if mode=="remaining":
            threshold=max(threshold,*(20*v[2] for v in row["comparison"].values()))
        totals=source["scores"]["bases"][b]["totals"]
        column=[20*totals[k][2]-threshold for k in grid]
        if not all_fields:
            groups=source["access"]["by_base"][b]
            check(all(len({column[j] for j in g})==1 for g in groups["always_equal"]),"equal net")
            check(all(k in groups[mode] for k,v in enumerate(column) if v>0),"pre-score dominance")
        columns.append(column)
    return list(zip(*columns,strict=True))


def cases():
    # Include all two- and three-item sets on a small integer lattice,
    # duplicates, pure optima and a forced nontrivial price / mixture.
    grid=list(product(range(-2,3),repeat=2))
    answers=[]
    for n in range(1,4):
        for group in combinations(grid,n):
            val=ceiling(group)
            prices={F(0),F(1)}
            for (a,b),(c,d) in combinations(group,2):
                div=(a-b)-(c-d)
                if div and 0<F(d-b,div)<1:
                    prices.add(F(d-b,div))
            value=min(max(p*a+(1-p)*b for a,b in group) for p in prices)
            check(F(val["mixed"])*20==value,"independent dual intersections")
            answers.append(val)
    check(ceiling([(3,-1),(3,-1),(-1,3)])["mixed"]=="1/20","forced mixing")
    return dict(cases=len(answers),digest=h(js(answers)))


def study():
    from disc_review import main as review
    access=load(HERE/"disc_access.json")
    scores=load(HERE/"disc_scores.json")
    lock=load(HERE/"disc_freeze.json")
    check(access["frozen"]==scores["predictions"]==h(js(lock)),"freeze")
    report=review()
    results={}
    shared={}
    for mode in ("two","remaining"):
        winners=set(range(20))
        for name,row in report["panels"].items():
            source=dict(review=row,access=access["sources"][name],scores=scores["panels"][name])
            check(source["access"]["ids"]==lock["panels"][name]["choice"]["rows"][3]["exact_random"],
                  "same twenty")
            constrained=ceiling(points(source,mode,False))
            full=ceiling(points(source,mode,True))
            check(F(full["mixed"])>=F(constrained["mixed"]) and F(full["pure"])>=F(constrained["pure"]),
                  "containment")
            check(set(constrained["positive"])<=set(source["access"]["matches"][mode]),"joint potential")
            winners.intersection_update(constrained["positive"])
            results.setdefault(name,{})[mode]=dict(triples=constrained,fields=full)
        shared[mode]=sorted(winners)
    return dict(entries=results,common_pure=shared,tests=cases())


if __name__=="__main__":
    print(json.dumps(study(),indent=2,sort_keys=True))
