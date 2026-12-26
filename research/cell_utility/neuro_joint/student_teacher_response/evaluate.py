"""Separate the forecast of an arm's value from its measured switching utility."""
from fractions import Fraction as Q
import json

from . import train as r

b,p,t,m,x,check = r.b,r.p,r.t,r.m,r.x,r.check
a,prev,old = b.a,b.prev,b.prev.old
PREVIOUS = (prev.BASELINE,prev.ANCHOR,prev.MAIN,prev.FAST,prev.SOLO,prev.SHARE)


def traffic(key):
    return prev.SENDS if key==b.PEER else prev.price(key)


def predicted(rows):
    forecast = [v for row in rows for v in row["value"]]
    alternate = [v for row in rows for v in row["nearest"]]
    arms = [v for row in rows for v in row["arms"]]
    gap = [v for row in rows for v in row["gap"]]
    check(len(forecast)==len(alternate)==len(arms)==len(gap))
    check(all(u>=max(v,0) for u,v in zip(forecast,alternate,strict=True)))
    return dict(value=str(old.mean(forecast)/a.PRICE),nearest=str(old.mean(alternate)/a.PRICE),
                improvement=str((old.mean(forecast)-old.mean(alternate))/a.PRICE),
                allocation=[arms.count(i) for i in range(-1,m.K)],certified=sum(v>2*b.RADIUS for v in gap))


def group(trial,name,records,old_panels,archive,structure,prior):
    check(len(records)==len(old_panels)==len(archive)==len(structure)==t.PANELS)
    margins = []
    for index,session in enumerate(archive):
        profiles,order = t.setup(trial,name,index)
        check(session["binding"]==t.digest(profiles,order))
        margins.extend(old.gain(*pair) for pair in profiles)
    reports,values = {},{}
    for key in PREVIOUS+b.FIXED+b.LEARNED:
        if key==prev.BASELINE:
            selected = [panel["selected"]["records"][key] for panel in archive]
        elif key==prev.FAST:
            selected = [panel["variants"]["fast"]["half"] for panel in structure]
        elif key in PREVIOUS:
            selected = [panel[key] for panel in old_panels]
        else:
            selected = [panel["records"][key] for panel in records]
        stops = [v for row in selected for v in row["first"]]
        result,outcome = prev.metrics(stops,margins,None)
        if key in PREVIOUS:
            check(all(prior["data"][key][k]==v for k,v in result.items()))
        if key in b.LEARNED:
            result["prediction"] = predicted(selected)
            result["real_minus_forecast"] = str(Q(result["within"])-Q(result["prediction"]["value"]))
        result["bytes_per_device"] = traffic(key)
        reports[key],values[key] = result,outcome
    check(reports[b.FIXED[m.ANCHOR]]["within"]==reports[prev.ANCHOR]["within"])
    check(values[b.FIXED[m.ANCHOR]]==values[prev.ANCHOR])
    best = max(b.FIXED,key=lambda key:Q(reports[key]["within"]))
    compare = {}
    for method in b.LEARNED:
        compare[method] = {other:old.comparison(values[method],values[other],traffic(method)-traffic(other))
                           for other in PREVIOUS+b.LEARNED+(best,) if other!=method}
    return dict(methods=reports,pairs=compare,best_fixed=best,events=len(margins)*m.N,users=len(margins),
                teacher_cost=prior["teacher_cost"],additional_calls=0)


def run():
    raw = (a.HERE/"selection.json").read_bytes()
    selected = json.loads(raw)
    check(selected["files"]==r.identity() and selected["radius"]==b.RADIUS and selected["denominator"]==a.PRICE)
    previous,scores,(trial,structure,archive) = r.sources()
    reports = {key:group(trial,key,selected["panels"][key],previous["panels"][key],archive["panels"][key],
                         structure["panels"][key],scores["classes"][key]) for key in t.CONDITIONS}
    check(raw==(a.HERE/"selection.json").read_bytes() and selected["files"]==r.identity())
    pairs = reports[t.HIDDEN]["pairs"][b.PEER]
    return dict(selection=x.digest(raw),classes=reports,main=Q(pairs[prev.SHARE]["delta"])>0,
                sharing=Q(pairs[b.SOLO]["delta"])>0,logical_sends=len(reports)*t.PANELS*m.P*(m.P-1))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
