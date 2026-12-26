"""Exact post hoc feasibility for continuous stress and arbitrary switching prices."""
from fractions import Fraction
from itertools import combinations,product
import json

from london_compare import OPTIONS,aggregate,read,require,step


def lines(past):
    values = {}
    for arm in OPTIONS:
        s = w = 0
        for item in past:
            e = [(g[arm]["loss"]-g["D"]["loss"])//185 for g in item["groups"]]
            s += sum(e)
            w += max(e)
        values[arm] = (16*s,10*w-s)
    return values


def select(prior,affine,x,fee):
    def key(arm):
        a,b = affine[arm]
        return a+b*x+fee*int(prior!=arm),arm!=prior
    return min(OPTIONS,key=key)


def range_of(past,prior,flexible):
    affine = lines(past)
    fee = len(past)*16000
    if not flexible:
        for x in range(17):
            require(select(prior,affine,x,fee)==step(past,x,prior),"integer grid")
    else:
        fee = 0
    knots = {Fraction(0),Fraction(16)}
    for i,j in combinations(OPTIONS,2):
        a,b = affine[i]
        c,d = affine[j]
        change = ((i!=prior)-(j!=prior))*fee
        if b!=d:
            boundary = Fraction(c-a-change,b-d)
            if 0<=boundary<=16:
                knots.add(boundary)
    ordered = sorted(knots)
    tests = ordered+[(a+b)/2 for a,b in zip(ordered,ordered[1:])]
    results = {prior} if flexible else set()
    for t in tests:
        results.add(select(prior,affine,t,fee))
    return [a for a in OPTIONS if a in results]


def summarize(data,cases,target):
    paths = [aggregate(data,case) for case in sorted(cases)]
    best = min(paths,key=lambda x:(x["loss"],-x["hits"]))
    return dict(count=len(paths),best=best,gap=best["loss"]-target["loss"],
                beating=sum(k["loss"]<target["loss"] and k["hits"]>=target["hits"] for k in paths))


def check():
    data = [read(f"london_results{n}.json")[0] for n in range(4)]
    frozen = read("london_compare.json")[0]
    target = min((frozen["fixed"][a] for a in OPTIONS),key=lambda x:(x["loss"],-x["hits"]))
    results = {"target":target}
    for flexible in (False,True):
        graph = []
        paths = {("M0",)}
        for n in (1,2,3):
            links = {a:range_of(data[:n],a,flexible) for a in OPTIONS}
            graph.append(links)
            paths = {row+(new,) for row in paths for new in links[row[-1]]}
        summary = summarize(data,paths,target)
        require(summary["count"]>=frozen["posthoc"]["free_model"]["number"],"relaxation")
        results["free_price" if flexible else "continuous"] = dict(summary=summary,links=graph)
    results["unrestricted_after_first"] = summarize(data,
        [("M0",*tail) for tail in product(OPTIONS,repeat=3)],target)
    return results


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True,indent=2))
