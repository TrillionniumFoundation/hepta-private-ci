"""Check source overlap, fixed fields, gain decomposition and both preregistered predicates."""
import json
import numpy as np
import confirm as c
from source import HERE,REPOS,sha,require,verify


def score_check(item,scope):
    n = item["guard"]["end"]["n"]
    initial = item["parent"]["loss"]
    before = initial-item["bounded"]["loss"]
    after = initial-item["guard"]["loss"]
    retention = after/before if before>0 else None
    require(retention==item["retained_gain"],"gain reconstruction")
    f = item["guard"]["end"]["flips"]
    strong = item["guard"]["end"]["strong_flips"]
    require((n>=10 and 10*f<=n and strong==0 and after>=.5*before>0)==item["pass"],"scope "+scope)
    return [n,f,strong,retention]


def conditions(row):
    report = row["report"]
    out = {}
    for scope in ("all","novel","repeat"):
        out[scope] = score_check(report[scope],scope)
    for key in ("parent","bounded","scaled","guard"):
        all_,novel,repeated = [report[s][key] for s in ("all","novel","repeat")]
        require(abs(all_["loss"]-novel["loss"]-repeated["loss"])<1e-10,"partition sum")
        require(all_["steps"]==novel["steps"]+repeated["steps"],"valid positions")
        for time in ("end","earlier"):
            for value in ("n","flips","strong","strong_flips","ties"):
                require(all_[time][value]==novel[time][value]+repeated[time][value],"disjoint events")
    return out


def load_comparison(tag,kind="guard"):
    verify("PRE.sha256")
    verify("SUPPORT.sha256")
    require(tag in c.TAGS and kind in ("guard","bounded","scaled","parent"),"known field")
    model = c.f.Stem.load(c.STEM/"results"/tag/"weights.npz")
    with np.load(HERE/(tag+"_FIXED.npz"),allow_pickle=False) as fields:
        require(set(fields.files)=={"guard","scaled","bounded","parent"} and
                np.array_equal(fields["parent"],model.head[c.VERIFY]),"parent")
        w = fields[kind]
        require(w.dtype==np.float32 and np.isfinite(w).all() and
                w.shape==model.head[c.VERIFY].shape and
                np.array_equal(w[:,-1],model.head[c.VERIFY,-1]),"four rows")
        model.head[c.VERIFY] = w
    return model


def audit():
    verify("PRE.sha256")
    verify("SUPPORT.sha256")
    first = json.loads((HERE/"SUPPORT.json").read_bytes())
    final = json.loads((HERE/"TRANSFER.json").read_bytes())
    for phase,report in (("A",first),("B",final)):
        require(c.load_source(phase)[-1]==report["source"] and report["phase"]==phase,"source")
        print(phase,report["source"]["stats"],report["passed"])
    for tag,a,b in zip(c.TAGS,first["sizes"],final["sizes"],strict=True):
        require(tag==a["size"]==b["size"] and a["fields"]==b["fields"]==
                sha((HERE/(tag+"_FIXED.npz")).read_bytes()),"immutable field")
        load_comparison(tag)
        training = conditions(a)
        test = conditions(b)
        steps = a["selection"]
        require(not any(t["accepted"] for t in steps[:-1]),"first admissible weight")
        last = steps[-1]
        ok = (last["changes"]==last["bias"]==last["other"]==0 and
              last["norm"]<=2 and last["drift"]<=1e-5)
        require(ok==last["accepted"],"admissibility")
        costs = a["old_loss"]
        reference = costs["parent"]-costs["bounded"]
        improvement = costs["parent"]-costs["guard"]
        required = bool(training["all"][0]>=10 and ok and last["norm"]>1e-5 and
                        improvement>=.5*reference>0)
        require(a["pass_support"]==b["pass_support"]==required,"A pass")
        require(b["pass_joint"]==(required and b["report"]["all"]["pass"] and
                                  b["report"]["novel"]["pass"]),"B pass")
        require(a["certificate"]["positive"]==sum(t<41 for t in a["certificate"]["k_or_41"]),"certificates")
        print(tag,"A",a["old_gain_retained"],a["pass_support"],"B",test,b["pass_joint"])
    require(first["passed"]==all(r["pass_support"] for r in first["sizes"]) and
            final["passed"]==all(r["pass_joint"] for r in final["sizes"]),"all sizes")


if __name__=="__main__":
    audit()
