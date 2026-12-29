"""Post-hoc diagnostics and explicitly separate loader for the non-preregistered field."""
import json
import io
import numpy as np
from collect import HERE,STEM,require,read,OLD
from upstream import TAGS,VERIFY,f,a


def get(tag):
    require(tag in TAGS,"unknown size")
    base = next(x for x in json.loads((HERE/"EVIDENCE.json").read_bytes())["sizes"] if x["tag"]==tag)
    post = next(x for x in json.loads((HERE/"POSTHOC.json").read_bytes()) if x["tag"]==tag)
    return base,post


def load_diagnostic(tag):
    baseline,report = get(tag)
    require(report["post_hoc"] and report["exponent"] is not None and
            baseline["tag"]==report["tag"],"missing diagnostic field")
    buf = (HERE/(tag+"_DIAGNOSTIC.npy")).read_bytes()
    require(f.sha(buf)==report["patch"]["sha256"],"diagnostic bytes")
    w = np.load(io.BytesIO(buf),allow_pickle=False)
    m = f.Stem.load(STEM/"results"/tag/"weights.npz")
    require(w.dtype==np.float32 and w.shape==(4,m.d+1) and np.isfinite(w).all(),"invalid readout")
    require(f.digest(w)==report["comparison"]["posthoc"]["weight"] and
            f.digest(m.head[VERIFY])==baseline["cases"]["parent"]["weight"],"stale pair")
    require(np.array_equal(w[:,-1],m.head[VERIFY,-1]) and
            1e-5<a.norm(w.astype("d")-m.head[VERIFY])<=2,"weight limits")
    m.head[VERIFY] = w
    return m


def audit():
    old = json.loads(read("commits.json",OLD))
    history = {x["sha"] for x in old}
    rows = json.loads((HERE/"EVENTS.json").read_bytes())["rows"]
    require(not history.intersection(x["sha"] for x in rows),"old SHA reused")
    for tag in TAGS:
        source,post = get(tag)
        load_diagnostic(tag)
        require(not source["pass_primary"] and source["preserved"]<.5,"unexpected primary")
        check = post["selection"][-1]
        require(check["drift"]<=1e-5 and check["flips"]==0 and check["exponent"]==0,"admissible")
        for key,item in post["comparison"].items():
            for subset in ("retained","cross"):
                for name in ("flips","n"):
                    require(item[subset][name]==item[subset+"_novel"][name]+item[subset+"_repeated"][name],
                            "split")
            if key!="posthoc":
                original = source["cases"]["guard" if key=="primary" else key]
                require(original["weight"]==item["weight"] and original["loss"]==item["loss"],
                        "initial evidence")
        variant = post["comparison"]["posthoc"]
        qp = post["calculation"]
        require(variant["retained"]["flips"]==0 and variant["cross_novel"]["flips"]>0,"scope")
        require(qp["winner_lower"]<=qp["half_gap_lower"]<=qp["ideal_loss"] and
                qp["ideal_weight_norm"]<=1.97 and qp["min_half_slack"]>=-1e-9,"numeric relaxation")
        require(abs(qp["ideal_loss"]-variant["loss"])<1e-5,"ideal versus physical")
        print(tag,"primary",source["preserved"],"diagnostic",variant["retention"],
              "cross novel changes",variant["cross_novel"]["flips"])


if __name__=="__main__":
    audit()
