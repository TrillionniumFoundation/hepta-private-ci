"""Separate label-side scoring. No test answer is needed to create a prediction packet."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from context_score import goals
from set_value_cases import PLAN,split
from set_value_math import MASS,D
from set_value_native import Native
from set_value_predict import METHODS,installed,read
from sense_prepare import HERE,check,digest,dump,pin


def actual(z,y):
    size = z.bit_count()+y.bit_count()
    distance = (z^y).bit_count()
    pts = (10000*(size-distance))//size if size else 10000
    check((pts==10000)==(z==y),"exact match")
    return pts


def summary(out,labels,blocks):
    scores,stats,loss = [],Counter(),Counter()
    for z,y in zip(out,labels,strict=True):
        value = actual(z,y)
        scores.append(value)
        key = "match" if z==y else "unneeded" if not y else "silent" if not z else (
              "partial" if z&y else "disjoint")
        stats[key] += 1
        stats.update(extra=(z&~y).bit_count(),miss=(y&~z).bit_count(),selected=z.bit_count())
        loss[key] += 10000-value
    means = [Fraction(sum(scores[i] for i in ids),len(ids)) for ids in blocks]
    macro = sum(means)/len(means)
    check(sum(loss.values())+sum(scores)==len(labels)*10000,"F1 identity")
    return dict(n=len(scores),total=sum(scores),hits=stats["match"],mean=round(sum(scores)/(len(scores)*10000),10),
                errors=stats,lost=loss,group_fraction=str(macro),group_mean=round(float(macro)/10000,10),
                digest=pin(dump(out))),scores


def contrast(a,b,totals,scores,blocks):
    x,y = totals[a],totals[b]
    diff = [u-v for u,v in zip(scores[a],scores[b],strict=True)]
    component = [sum(diff[i] for i in ids) for ids in blocks]
    group_gap = Fraction(x["group_fraction"])-Fraction(y["group_fraction"])
    check(group_gap==sum(Fraction(d,len(ids)) for d,ids in zip(component,blocks,strict=True))/len(blocks),
          "component weights")
    win,lose = sum(d>0 for d in diff),sum(d<0 for d in diff)
    n = len(diff)
    more = x["hits"]-y["hits"]
    return dict(total=sum(diff),gap=round(sum(diff)/(n*10000),10),hits=more,
        group_gap=round(float(group_gap)/10000,10),win=win,lose=lose,tie=n-win-lose,
        group_win=sum(x>0 for x in component),group_lose=sum(x<0 for x in component),
        passed=sum(diff)>100*n and group_gap>100 and more>=0 and win>lose,
        noninferior=sum(diff)>=0 and more>=0)


def validate(root,phase,forecast):
    check(phase in ("B","C","S"),"no reserved evaluation")
    path = HERE/f"set_value_forecast_{phase}.json"
    expected = read(path.name)
    note = read(f"set_value_input_{phase}.json")
    frozen = digest(HERE/"set_value_fit.json")
    check(expected["output"]==digest(forecast) and expected["model"]==frozen and
          expected["tasks"]==digest(HERE/f"set_value_input_{phase}.json") and
          expected["plan"]==note["plan"]==PLAN and
          expected["phase"]==note["phase"]==phase and expected["method"]==installed(phase),"forecast")
    check(all(digest(HERE/k)==v for k,v in expected["code"].items()),"prediction code")
    check(expected["prior"]==(None if phase=="B" else digest(HERE/"set_value_B.json")),"B continuity")
    rows = json.loads(forecast.read_bytes())
    raw,names,groups,parts,refs = split(root)
    keys = parts[phase]
    check(len(keys)==len(rows)==expected["n"] and note["order"]==pin(dump(keys)) and
          pin(dump(parts))==note["partition"]==read("set_value_input_A.json")["partition"],"group order")
    private = defaultdict(list)
    for i,(k,v) in enumerate(zip(keys,rows,strict=True)):
        possible = 1<<min(12,len(raw[k][1]))
        check(set(v["choices"])==set(METHODS) and all(0<=z<possible for z in v["choices"].values()),"scope")
        check(0<=v["loss"]<MASS and max(v["expected"])==v["expected"][0]<=MASS*D,"conditional optimum")
        if phase!="B":
            check(v["used"]==v["choices"][expected["method"]],"exact use")
        private[groups[k]].append(i)
    y = goals(root,keys,raw,names)
    return rows,[y[k] for k in keys],list(private.values()),digest(path)


def report(root,phase,forecast,image):
    rows,labels,blocks,receipt = validate(root,phase,forecast)
    outputs = {k:[r["choices"][k] for r in rows] for k in METHODS}
    if phase!="B":
        outputs["used"] = [r["used"] for r in rows]
    totals,scores = {},{}
    for k,v in outputs.items():
        totals[k],scores[k] = summary(v,labels,blocks)
    def compare(key):
        return {k:contrast(key,k,totals,scores,blocks) for k in METHODS if k!="joint"}
    proposal = compare("joint")
    n = len(rows)
    a,b = totals["majority"],totals["joint"]
    robust = b["hits"]>=a["hits"] and Fraction(b["group_fraction"])>=Fraction(a["group_fraction"])
    if phase=="B":
        api = Native(image)
        try:
            accepted = api.admit(a["total"],b["total"],n,robust)
        finally:
            api.close()
        check(accepted==(robust and b["total"]-a["total"]>=100*n),"joint gate")
        pairs = {}
    else:
        accepted = installed(phase)=="joint"
        pairs = compare("used")
    means = {k:round(sum(r["expected"][i] for r in rows)/(n*MASS*D),10) for i,k in enumerate(METHODS)}
    return dict(phase=phase,plan=PLAN,model=digest(HERE/"set_value_fit.json"),forecast=receipt,
             stage_code=digest(HERE/"set_value_score.py"),labels=pin(dump(labels)),counts=Counter(y.bit_count() for y in labels),
             outside=sum(y>>12!=0 for y in labels),components=len(blocks),largest=max(map(len,blocks)),
             units=n,adopt=accepted,preference=means,totals=totals,proposal=proposal,used=pairs,
             criterion=None if phase=="B" else (all(v["passed"] for v in pairs.values()) if phase=="C"
             else pairs["majority"]["noninferior"]))


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1]),sys.argv[2],*map(Path,sys.argv[3:])),indent=2,sort_keys=True))
