"""Compare the frozen device run and native HIA replay including decision identities."""
from hashlib import sha256
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("device evidence")


def load(key):
    return json.loads((HERE/("curvature_"+key+".json")).read_bytes())


def main():
    cpu,dev,receipt = map(load,("cpu","device","receipt"))
    check(receipt["stopped"] and receipt["release"]=="released" and not receipt["missing"])
    check(receipt["outcome"]["compute_succeeded"] and receipt["request"]=="T4")
    check(receipt["provider"]=="colab" and "T4" in dev["gpu"] and dev["peak"]>0)
    check(receipt["source"]==cpu["source"]==sha256((HERE/"curvature_offer.py").read_bytes()).hexdigest())
    raw = (HERE/"curvature_device.json").read_bytes()
    check(receipt["artifact"]==dict(sha256=sha256(raw).hexdigest(),size=len(raw)))
    check(cpu["calls"]=={"ndu_allow":114688})
    delta = []
    def compare(a,b):
        if type(a)==dict:
            check(type(b)==dict and set(a)==set(b))
            for k in a:
                compare(a[k],b[k])
        elif type(a)==float:
            check(type(b)==float and math.isfinite(a) and math.isfinite(b))
            delta.append(abs(a-b))
        else:
            check(type(a)==type(b) and a==b)
    passed = {}
    for a,b,name,seed in zip(cpu["data"],dev["data"],["generic","flat"],[795301,795302],strict=True):
        compare(a,b)
        check(a["n"]==8192 and a["kind"]==name and a["seed"]==seed and a["invalid"]==0)
        check(a["excess"]<1e-12 and b["excess"]<1e-12)
        check(set(a["results"])=={"normalized","armijo","best","envelope"})
        for variant in a["results"].values():
            check(len(variant["levels"])==8 and sum(variant["levels"])==8192)
        check(set(a["paired"])=={"normalized","armijo","best"})
        decisions = {k:v["mean"]>1e-12 and v["wins"]>v["losses"] for k,v in a["paired"].items()}
        passed[name] = dict(training=a["results"]["envelope"]["train_loss"]==0,later=decisions)
    check(max(delta)<1e-12)
    return dict(criteria=passed,pass_both=all(v["training"] and all(v["later"].values())
                for v in passed.values()),float_fields=len(delta),max_abs_difference=max(delta),
                same_discrete_fields=True,study="paired one-step synthetic, real device")


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
