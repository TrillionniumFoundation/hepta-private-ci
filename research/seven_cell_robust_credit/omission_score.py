"""Paired component and row comparison. All comparisons use exact fractions until reporting."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from gram_forecast import PHASES
from omission_fit import ARMS,MODELS,NAMES,ROWS,SEEDS
from return_predict import read
from return_score import FIELDS,avg,diff,display,metrics
from sense_prepare import HERE,check,digest,dump,put
from set_value_surface import load_rows

STEPS = (("stream","full"),("row","stream"),("component","row"))
COMPARATORS = ("pool","full","stream","row",*ROWS)


def values(forecast,sheet):
    check(len(forecast)==len(sheet) and all(len(trial)==len(ARMS) for trial in forecast),"alignment")
    weight = [r[0] for r in sheet]
    target = [r[1] for r in sheet]
    return {k:metrics(seq,target,weight) for k,seq in zip(ARMS,zip(*forecast,strict=True),strict=True)}


def summarize(panel,model,stage,records):
    samples = []
    for s in SEEDS:
        row = {k:list(map(F,v)) for k,v in panel[f"{s}_{model}"].items()}
        row["row"] = avg([row[k] for k in ROWS])
        for v in row.values():
            v[0] /= len(records)
        samples.append(row)
    mean = {k:avg([row[k] for row in samples]) for k in (*ARMS,"row")}
    gaps = {}
    for k in COMPARATORS:
        delta = [diff(row["component"],row[k])[0] for row in samples]
        score = diff(mean["component"],mean[k])
        check(F(sum(delta),len(delta))==score[0],"paired shift")
        gaps[k] = dict(gap=display(score),points=str(score[0]),
                       wins=sum(v>0 for v in delta),ties=delta.count(0),losses=sum(v<0 for v in delta))
    changes = [diff(mean[k],mean[ref]) for k,ref in STEPS]
    check([sum(v) for v in zip(*changes,strict=True)]==diff(mean["component"],mean["full"]),
          "seed + omitted size + identity")
    baseline = diff(mean["component"],mean["pool"])
    pool_ok = baseline[0]>=(0 if stage=="S" else 100) and min(baseline[1:3])>=0
    low = min(diff(mean["component"],mean[k])[0] for k in ("full","stream","row"))
    controls_ok = low>=0 if stage=="S" else low>0
    return dict(means={k:display(v) for k,v in mean.items()},comparisons=gaps,steps=list(map(display,changes)),
                pool_ok=pool_ok,controls_ok=controls_ok)


def run(predictions,analysis,export):
    receipt = json.loads((HERE/"omission_predict.json").read_bytes())
    check(receipt["source"]==digest(HERE/"omission_predict.py") and receipt["arms"]==list(ARMS),
          "model output identity")
    fit = read(HERE/"omission_fit.json",receipt["fit"])
    pred = {k:read(predictions/k,receipt["results"][k]["output"]) for k in NAMES}
    check(all(sorted(rows)==list(PHASES) for rows in pred.values()),"development splits")
    details,summary = {},{}
    for stage in PHASES:
        rows = load_rows(analysis,stage)
        details[stage] = {k:values(v[stage],rows) for k,v in pred.items()}
        summary[stage] = {m:summarize(details[stage],m,stage,rows) for m in MODELS}
    tables = fit["objects"]
    sizes = {}
    for arm in ARMS:
        roles = ("L","M") if arm=="pool" else ("G",arm)
        amounts = {field:sum(tables[k][field] for k in roles) for field in ("nodes","bytes","pairs")}
        amounts["branches"] = sum(receipt["counts"]["branches"][k] for k in roles)
        amounts["leaf_queries"] = 96*receipt["counts"]["pooled"]["queries"]
        sizes[arm] = amounts
    check(len({sizes[k]["pairs"] for k in ("component",*ROWS)})==1,"matched training")
    put(export,dump(dict(fields=FIELDS,panel=details)))
    decisions = {m:all(p[m]["pool_ok"] and p[m]["controls_ok"] for p in summary.values()) for m in MODELS}
    return dict(source=digest(Path(__file__)),prediction=digest(HERE/"omission_predict.json"),
                fields=FIELDS,primary="extra",exposed=True,steps=STEPS,summary=summary,
                publication=digest(export),budget=sizes,passed=decisions)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
