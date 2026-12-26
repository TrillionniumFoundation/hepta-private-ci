"""Full budget-matched comparisons and prior receipts on the exposed public tasks."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..direct_line.solver import METHODS as LINE,PRIMARY as MAIN_LINE
from ..direct_shards.scoring import compare,metrics
from ..fit import stamp
from ..model import check
from ..teacher_transfer.streams import ARMS,TEACHERS,inventory,target_rows
from .basis import NAMES,PRIMARY
from .lock import HERE,bind


def old_records():
    def load(name,stage):
        return json.loads((HERE/("..")/("direct_"+name)/(stage+".json")).read_text())["panels"]
    return {name:(load(name,"frozen"),load(name,"results")) for name in ("pcg","blocks","line")}


def previous(records,key,average):
    overview = {}
    fit,scored = records["pcg"]
    for name,v in fit[key].items():
        overview["pcg_"+name] = (v["spent"],scored[key]["variants"][name]["brier"])
    fit,scored = records["blocks"]
    for name,v in fit[key].items():
        overview["block_"+name] = (v["fresh"][0][0],scored[key]["variants"][name]["fresh"][0]["brier"])
    fit,scored = records["line"]
    for name in LINE:
        overview["line_"+name] = (fit[key]["variants"][name]["spent"],scored[key][name]["brier"])
    for width in ("4","8"):
        overview["a"+width] = (fit[key]["anchors"][width]["spent"],scored[key]["a"+width]["brier"])
    overview["average"] = (average,scored[key]["average"]["brier"])
    return overview


def summarize(panels,training,tag):
    def method(key):
        if tag in ("scale","affine"):
            return tag
        name,mode = tag.split("_")
        return name+"_"+str(training[key]["widths"][mode])

    table = {k:v["variants"][method(k)] for k,v in panels.items() if method(k) in v["variants"]}
    rows = [training[k]["variants"][method(k)] for k in table]
    error = [abs(v["brier"]-panels[k]["center"]["brier"]) for k,v in table.items()]
    def wins(name):
        return sum(v["brier"]<panels[k][name]["brier"] for k,v in table.items())

    return dict(attempted=len(panels),count=len(table),under_tight=sum(r["under_tight"] for r in rows),
                under_old=sum(r["under_old"] for r in rows),spent=sum(r["spent"] for r in rows),
                accepted=sum(r["accepted"] for r in rows),repairs=sum(r["repairs"]>0 for r in rows),
                anchor=wins("anchor"),average=wins("average"),line=wins("line"),
                within=sum(e<=.001 for e in error),worst=max(error,default=None),
                mean=float(np.mean(error)) if error else None,
                flips=sum(v["flips"] for v in table.values()),exact=sum(v["flips"]==0 for v in table.values()),
                maximum=max((v["absolute"] for v in table.values()),default=None))


def reports(panels,training):
    tags = ["scale","affine"]+[name+"_"+mode for name in NAMES for mode in ("fixed","tight","old")]
    summary = {tag:summarize(panels,training,tag) for tag in tags}
    matched = {}
    for name in NAMES[1:]:
        label = name+"_26"
        keys = [k for k,v in panels.items() if label in v["variants"] and PRIMARY in v["variants"]]
        matched[name] = dict(count=len(keys),wins=sum(
            panels[k]["variants"][PRIMARY]["brier"]<panels[k]["variants"][label]["brier"] for k in keys))
    return dict(summary=summary,matched=matched)


def prior_table(panels,training,records,costs):
    ref = {k:previous(records,k,costs[k]["average"]) for k in panels}
    result = {}
    for tag in next(iter(ref.values())):
        modes = {}
        for cap in ("tight","old"):
            common = [k for k,v in ref.items() if v[tag][0]<=training[k][cap]
                      and PRIMARY in panels[k]["variants"] and training[k]["variants"][PRIMARY]["under_"+cap]]
            modes[cap] = dict(count=len(common),prior_bytes=sum(ref[k][tag][0] for k in common),
                              primary_bytes=sum(training[k]["variants"][PRIMARY]["spent"] for k in common),
                              wins=sum(panels[k]["variants"][PRIMARY]["brier"]<ref[k][tag][1] for k in common))
        result[tag] = modes
    return result


def score(archive,relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    source,prior,old,costs,anchors = bind(relay,reduction,compact,teacher,stack,direct,pcg,line)
    frozen = json.loads((HERE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((HERE/"source.json").read_text()),"binding")
    folder = Path(folder)
    with np.load(folder/"span.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"coefficients")
    start = perf_counter_ns()
    records = old_records()
    panels = {}
    for domain in DOMAINS:
        rows,roster,_ = inventory(archive,domain,False)
        check(roster==prior["inventory"][domain]["roster"],"roster")
        for target in TEACHERS:
            x,y,ids,_,_ = target_rows(rows[target],set())
            a = np.c_[np.ones(len(x)),x]
            for arm in ARMS:
                key = f"{domain}_{target}_{arm}"
                reference = records["line"][1][key]
                center = np.clip(a@old[key+"_center"],0.,1.)
                check(metrics(center,y,ids)==reference["center"],"prior")
                variants = {}
                for name,r in frozen["panels"][key]["variants"].items():
                    if r["failed"]:
                        continue
                    v = models[key+"_"+name]
                    if not r["accepted"]:
                        check(v.tobytes()==anchors[key+"_a8"].tobytes(),"rejection")
                    p = np.clip(a@v.astype(float),0.,1.)
                    variants[name] = dict(**metrics(p,y,ids),**compare(p,center))
                panels[key] = dict(center=reference["center"],anchor=reference["a8"],
                                   average=reference["average"],line=reference[MAIN_LINE],variants=variants)
    pairs = {k:v for k,v in panels.items() if k.endswith("_pair")}
    training = frozen["panels"]
    result = dict(stamp=frozen["stamp"],primary=PRIMARY,panels=panels,
                  all_arms=reports(panels,training),mixtures=reports(pairs,training),
                  prior=prior_table(panels,training,records,costs["panels"]))
    log = dict(score=perf_counter_ns()-start,fit=json.loads((folder/"fit.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(log,sort_keys=True,separators=(",",":")))
    return result


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
