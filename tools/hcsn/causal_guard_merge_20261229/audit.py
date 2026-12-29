"""Recompute the fixed acceptance predicate and exercise finite margin guards."""
import json
from fractions import Fraction
import numpy as np
from collect import HERE,REPOS,require
from margins import integral,certificate,restrict
from evaluate import load,TAGS


def synthetic():
    x = np.array([1.5,-0.,np.nextafter(np.float32(0),np.float32(1)),.333,1e-28,-.45],dtype="f")
    require(all(Fraction(v,1<<149)==Fraction.from_float(float(y)) for v,y in zip(integral(x),x)),"dyadic")
    w = np.eye(4,dtype="f")
    data = np.vstack((w,np.ones((1,4),"f")))
    result = certificate(data,data,w,w)
    require(result["k_or_41"]==[2]*4+[41],"strict bound and tie")
    delta = np.array([[-2.,0,0,0],[2.,0,0,0],[0,0,0,0],[0,0,0,0]])
    y,r = restrict(w[:1],w[:1].astype("d"),delta,np.empty((4,0)))
    require(r["active"]>=1 and np.linalg.norm(y)<1e-10,"projection")


def audit():
    synthetic()
    shards = json.loads((HERE/"EVENTS.json").read_bytes())
    events = shards["rows"]
    require(len({e["sha"] for e in events})==len(events),"duplicate")
    require(all(set(e)=={"repo","sha","events"} and 1<=len(e["events"])<=32 for e in events),"format")
    sizes = [sum(e["repo"]==k for e in events) for k in REPOS]
    report = json.loads((HERE/"EVIDENCE.json").read_bytes())
    for tag,r in zip(TAGS,report["sizes"],strict=True):
        cases = r["cases"]
        require(tag==r["tag"],"size")
        for name,entry in cases.items():
            require(entry["retained"]["n"]==sizes[0] and entry["cross"]["n"]==sizes[1]
                    and entry["synthetic"]["n"]==512 and entry["check"]["other"]==0,"scope")
        for log in (r["selection"],r["scale_only"]):
            tests = log["trials"]
            require(not any(t["accepted"] for t in tests[:-1]),"first passing exponent")
            if log["exponent"] is None:
                require(len(tests)==17 and not tests[-1]["accepted"],"fallback")
            else:
                require(log["exponent"]==len(tests)-1 and tests[-1]["accepted"],"choice")
        candidate = cases["guard"]
        impact = candidate["check"]
        start = cases["parent"]["loss"]
        gain = start-cases["bounded"]["loss"]
        success = (sizes[0]>=10 and r["selection"]["exponent"] is not None and
            1e-5<impact["norm"]<=2 and impact["bias"]==impact["other"]==candidate["retained"]["flips"]==0
            and impact["original_k"]<=1e-5 and start-candidate["loss"]>=.5*gain>0)
        require(success==r["pass_primary"],"primary")
        if success:
            load(tag)
        require(r["certificate"]["positive"]==sum(q<=40 for q in r["certificate"]["k_or_41"]),"radius count")
        print(tag,"pass",success,"gain",r["preserved"],"coverage",r["certificate"]["positive"],sizes)


if __name__=="__main__":
    audit()
