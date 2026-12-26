"""Offline checks of split hashes, original controls, BP, block edits and CCA."""
import json
import gradient
import write
from common import np,HERE,ROOT,BRANCHES,SEEDS,TASKS


def read(name):
    return json.loads((HERE/name).read_text(encoding="utf8"))


def near(a,b):
    np.testing.assert_allclose(a,b,atol=2.5e-6,rtol=0,equal_nan=False)


def validate_summary(group):
    summary = group["summary"]
    for key,d in summary.items():
        a = np.asarray(d["recall"]).reshape(2,3)
        if not ((a>=0).all() and (a<=100).all() and (np.diff(a,axis=1)>=0).all()):
            raise ValueError(key)
        near(d["mr"],a.mean())
    for reference in ("A/put","B/put"):
        changes = group["paired_pp"][reference]
        if set(changes) != set(summary)-{reference}:
            raise ValueError("incomplete comparisons")
        for key,(point,lo,hi) in changes.items():
            near(point,summary[reference]["mr"]-summary[key]["mr"])
            if not lo<=hi:
                raise ValueError("reversed interval")


def complete(rows,controls):
    expected = {(k,s) for k in [*BRANCHES,*controls] for s in SEEDS}
    pairs = {(r["branch"],r["seed"]) for r in rows}
    if pairs!=expected or len(rows)!=len(expected):
        raise ValueError("missing runs")


def validate(task):
    bp,fit = read(task+"_bp.json"),read(task+"_write.json")
    historical = json.loads((ROOT/("vision_cpu" if task=="photo" else "paired_cpu")/"result.json").read_text())
    if not (bp["data"]==fit["data"]==historical["data"]):
        raise ValueError("data split changed")
    complete(bp["rows"],("old","leak","attention","lif"))
    complete(fit["rows"],("old","leak"))
    for group in (bp,fit["cca"],fit["ridge"]):
        validate_summary(group)
    if task == "pen":
        validate_summary(bp["same_width"])
        validate_summary(fit["same_width"])
    for key,score in bp["summary"].items():
        rows = [r for r in bp["rows"] if r["branch"]==key]
        near(score["recall"],np.mean([r["recall"][:6] for r in rows],axis=0))
        if task=="pen":
            near(bp["same_width"]["summary"][key]["recall"],np.mean([r["recall"][6:] for r in rows],axis=0))
        else:
            near(min(1.,score["p_perm"]*len(bp["summary"])),score["bonf"])
        if {r["params"] for r in rows}!={8744 if task=="photo" else 1384}:
            raise ValueError("parameter count changed")
    for key in fit["cca"]["summary"]:
        rows = [r for r in fit["rows"] if r["branch"]==key]
        for r in rows:
            write.validate_row(r)
        near(fit["cca"]["summary"][key]["recall"],np.mean([r["cca"] for r in rows],axis=0))
        near(fit["ridge"]["summary"][key]["recall"],np.mean([r["recall"][:6] for r in rows],axis=0))
        if task == "pen":
            near(fit["same_width"]["summary"][key]["recall"],np.mean([r["recall"][6:] for r in rows],axis=0))
    name = "name" if task=="photo" else "method"
    old = {(r[name],r["seed"]):r for r in historical["rows"]}
    for group,field,kind in [(bp,"recall","bp/"),(fit,"cca","cca/")]:
        for row in group["rows"]:
            if row["branch"] in BRANCHES:
                continue
            mode = "hx" if row["branch"]=="old" else row["branch"]
            label = kind+mode+("_time" if group is fit else "")
            actual = row[field]
            near(actual,old[(label,row["seed"])]["recall"][:len(actual)])
    if fit["start_n"] + sum(fit["batches"]) != (160 if task=="photo" else 1429):
        raise ValueError("missing update rows")
    if task=="photo":
        prior = json.loads((ROOT/"vision_cpu/edits.json").read_text())
        near(prior["base"],fit["ridge"]["summary"]["base"]["recall"])
        for a,b in (("old","hx"),("leak","leak")):
            near(prior["retrieval"][b]["recall"],fit["ridge"]["summary"][a]["recall"])
    print(task,"validated",len(bp["rows"]),"BP and",len(fit["rows"]),"CCA and edit runs")
    for label in ("A/put","B/put"):
        print(label, bp["summary"][label]["mr"],fit["cca"]["summary"][label]["mr"],
              fit["ridge"]["summary"][label]["mr"])


def main():
    grads = read("gradient.json")
    if set(grads)!=set(BRANCHES):
        raise ValueError("missing derivatives")
    for row in grads.values():
        gradient.validate(row)
    for task in TASKS:
        validate(task)
    strict = read("matched.json")
    history = json.loads((ROOT/"paired_cpu/duration.json").read_text())["conditional"]
    if strict["n"]!=history["n"] or strict["groups"]!=sum(history["group_counts"].values()):
        raise ValueError("duration subgroups")
    near(strict["chance"],history["chance"])
    for key,prev in (("old","hx_time"),("leak","leak_time")):
        near(strict["cca"]["r1_pct"][key],history["models"][prev]["r1"])
    for method in ("cca","ridge"):
        data = strict[method]
        for key,comparisons in data["paired_pp"].items():
            for other,(delta,lo,hi) in comparisons.items():
                near(data["r1_pct"][key]-data["r1_pct"][other],delta)
                if not lo<=hi:
                    raise ValueError("duration CI")
    print("validated matched-duration retrieval and all 10 derivative checks")


if __name__=="__main__":
    main()
