"""Independently price frozen choices, including transitions through both controls."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from gram_forecast import PHASES
from return_fit import NAMES,MODELS,SEEDS
from return_predict import ARMS,FIT,read
from sense_prepare import HERE,check,digest,dump,put
from set_value_score import actual
from set_value_surface import load_rows

PAIRS = (("GP","pool"),("G4","GP"),("D0","G4"),("D","D0"),
         ("D","G4"),("D","GP"),("D","pool"),("D1","D"))
FIELDS = ["points","exact","macro","false_calls","misses"]
CHANGES = ["from_empty","to_empty","other","improved","worse","neutral","gained","lost"]


def metrics(act,y,weight):
    scores = [actual(pred,gold) for pred,gold in zip(act,y,strict=True)]
    return [sum(scores),scores.count(10000),str(F(sum(w*s for w,s in zip(weight,scores,strict=True)),sum(weight))),
            sum(bool(z) and not truth for z,truth in zip(act,y,strict=True)),
            sum(not z and bool(truth) for z,truth in zip(act,y,strict=True))]


def paired(a,b,y):
    # First minus second. Establish the integer value of every action change.
    v = Counter()
    for selected,prior,truth in zip(a,b,y,strict=True):
        if selected==prior:
            continue
        v["from_empty" if not prior else "to_empty" if not selected else "other"] += 1
        gap = actual(selected,truth)-actual(prior,truth)
        v["improved" if gap>0 else "worse" if gap<0 else "neutral"] += 1
        v["gained"] += max(gap,0)
        v["lost"] += max(-gap,0)
    return [v[k] for k in CHANGES]


def row_values(data,records):
    y = [r[1] for r in records]
    weight = [r[0] for r in records]
    check(len(y)==len(data),"case count")
    stats = {k:[] for k in ARMS}
    for row,z,diff in data:
        check(len(row)==6 and len(diff)==3,"shape")
        check(row[3:]==[z if value>0 else 0 for value in diff] and row[2] in (z,0),"signed rule")
        for k,act in zip(ARMS,row,strict=True):
            stats[k].append(act)
    points = {k:metrics(s,y,weight) for k,s in stats.items()}
    deltas = {}
    for k,ref in PAIRS:
        r = paired(stats[k],stats[ref],y)
        check(r[-2]-r[-1]==points[k][0]-points[ref][0],"score identity")
        if k in ("D","D1","D0") and ref in ("G4","D","D0"):
            check(not r[2],"fixed proposal")
        deltas[k+"-"+ref] = r
    return dict(values=points,changes=deltas)


def avg(rows):
    return [sum(map(F,col))/len(rows) for col in zip(*rows,strict=True)]


def diff(a,b):
    return [x-y for x,y in zip(a,b,strict=True)]


def display(row):
    return [round(float(v),8) for v in row]

def summarize(records,values,stage):
    means = {}
    output = {}
    for m in MODELS:
        samples = [values[f"{s}_{m}"] for s in SEEDS]
        av = {k:avg([r["values"][k] for r in samples]) for k in ARMS}
        for v in av.values():
            v[0] /= len(records)
        means[m] = av
        delta = {k+"-"+ref:diff(av[k],av[ref]) for k,ref in PAIRS}
        check([sum(t) for t in zip(*list(delta.values())[:4],strict=True)]==delta["D-pool"],"decomposition")
        pool = delta["D-pool"]
        main = pool[0]>=(0 if stage=="S" else 100) and min(pool[1:3])>=0
        lead = min(delta["D-GP"][0],delta["D-G4"][0])
        control = lead>=0 if stage=="S" else lead>0
        changes = {pair:[sum(col) for col in zip(*(r["changes"][pair] for r in samples),strict=True)]
                   for pair in delta}
        output[m] = dict(means={k:display(v) for k,v in av.items()},gap={k:display(v) for k,v in delta.items()},
                         change_totals=changes,pass_pool=main,pass_control=control,
                         positive_seeds={k:sum(r["values"]["D"][0]>r["values"][k][0] for r in samples)
                                         for k in ("pool","GP","G4")})
    for m,other in (("extra","forest"),("forest","extra")):
        output[m]["vs_other"] = {k:display(diff(means[m]["D"],means[other][k])) for k in ("pool","GP","G4","D")}
    return dict(n=len(records),methods=output)


def run(folder,analysis,out):
    note = json.loads((HERE/"return_predict.json").read_bytes())
    check(note["fit"]==FIT==digest(HERE/"return_fit.json") and note["arms"]==list(ARMS) and
          note["source"]==digest(HERE/"return_predict.py") and note["helper"]==digest(HERE/"return_native.py")
          and note["old"]==digest(HERE/"division_predict.json"),"prediction evidence")
    data = {name:read(folder/name,note["outputs"][name]["output"]) for name in NAMES}
    check(all(sorted(v)==list(PHASES) for v in data.values()),"development groups only")
    prior = read(HERE/"division_rows.json",json.loads((HERE/"division_score.json").read_bytes())["rows"])
    details,summary = {},{}
    for stage in PHASES:
        rows = load_rows(analysis,stage)
        cases = {k:row_values(v[stage],rows) for k,v in data.items()}
        for k,v in cases.items():
            for j,name in [(0,"pool"),(4,"GP")]:
                check(prior["rows"][stage][k][0][j]==v["values"][name],"full baseline recovery")
        details[stage] = cases
        summary[stage] = summarize(rows,cases,stage)
    put(out,dump(dict(fields=FIELDS,changes=CHANGES,rows=details)))
    passed = {m:all(v["methods"][m]["pass_pool"] and v["methods"][m]["pass_control"]
                    for v in summary.values()) for m in MODELS}
    return dict(source=digest(Path(__file__)),predictions=digest(HERE/"return_predict.json"),
                records=digest(out),fields=FIELDS,transitions=CHANGES,stages=summary,
                passed=passed,primary="extra",development_only=True)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
