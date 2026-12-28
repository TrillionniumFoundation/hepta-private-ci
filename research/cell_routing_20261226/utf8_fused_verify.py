"""Verify the released build and paired trials, ignoring clocks alone on reproduction."""
from pathlib import Path
import json
import sys
from statistics import median

from utf8_native_sparse_check import verify as sparse,require,load

TRIAL="15172fce0bfc464c1845ca065cb87666c419eace8e0abfe67c849e2fdd9e0efc"
PREV="01cb9e0497a4df2428cb5fc1087829d8fa68c6005692287c8d44d55d5665ce1e"


def check(t,c,old,image):
    require(t["image"]==c["image"]==image and t["prior"]==old["image"]
            and c["trial"]==TRIAL and len(t["runs"])==len(c["runs"])==2,"lineage")
    require(len(t["cells"])==len(set(t["cells"]))==10 and t["train_bytes"]==562712,"training")
    report=[]
    for i,name in enumerate(("main","alt")):
        a,b,o=t["runs"][i],c["runs"][i],old["plans"][name]
        require(a["mode"]==b["mode"]==i and a["old"]==o["outputs"] and
                a["visits"]==o["tally"]["visits"] and a["requests"]==6940 and
                a["events"]==o["events"]==277154,"batch")
        require(len(a["maximum_bits"])==4 and
                all(0<=x<1.e-8 for x in [*a["maximum_bits"],b["maximum_request_error"]]),"loss")
        sums=[0,0]
        ratios=[]
        wire=0
        for x,y,z in zip(a["samples"],b["samples"],o["samples"],strict=True):
            require(x["n"]==y["events"]==z["events"] and x["old_wire"]==z["sparse_bytes"]
                    and x["wire"]==65888+t["train_bytes"]+8*x["n"],"input")
            wire+=x["wire"]
            stamps=x.pop("ns")
            wall=y.pop("wall")
            core=y.pop("kernel")
            require(set(stamps)=={"old","new"} and set(wall)=={"hia","python"} and
                    all(type(v) is int and v>0 for v in [core,*stamps.values(),*wall.values()])
                    and core<=wall["hia"],"clock")
            sums[0]+=wall["hia"]
            sums[1]+=wall["python"]
            ratios.append(wall["hia"]/wall["python"])
        require(wire==9131832 and len(ratios)==11,"accounting")
        report.append((name,wire,*[round(v/1e9,3) for v in sums],round(median(ratios),4)))
    return report


def verify(trial=None,cost=None):
    require(sparse()=={"main":17713584,"alt":19960096},"baseline")
    for src,pin in (
        ("utf8_fused.hepta","5d219366ab651ce7a083146480ca50e8a8015a957849584be33c47ed61dec7c9"),
        ("utf8_fused.py","8c4861444535e675be877d4ad044bec44e536d1879dc8d2287f05f8377d5366a"),
        ("utf8_fused_check.py","4ef54903d043cccf658937f8fe05bc681d34b20414f32bec9c8fe12ed2eba7a9"),
        ("utf8_fused_trial.py","f2fa717752d3e7cce189e27e0d456d9fa12f7dc423a5abf0a9c4bb8abd4ab449"),
        ("utf8_fused_cost.py","4f8191ef540babeba8d3b220b90c90f3dd53a66997421f6220b271959239a9fd")):
        load(src,pin)
    n=load("utf8_fused_build.json","bfb311d902cfdc4d810c57af2a1f8d924762be57eaf3cf78a440229ea7275da8")["native"]
    tests=load("utf8_fused_check.json","15c39d9ba843f23f27f07f457c335af174aea154ede21e6ffd1bcca1c290d16a")
    require(n["artifact_sha256"]==tests["image"] and n["fallback_used"] is False
            and n["python_emitter_used"] is False and tests["valid"]==6 and tests["invalid"]==22
            and tests["causal"] and tests["resets"] and 0<=tests["maximum_bits"]<1.e-8,"source")
    t=load("utf8_fused_trial.json",TRIAL)
    c=load("utf8_fused_cost.json","ef4d74bc4553497049d42e1c0383d59fcf6bdca4e1ca94d395e3e0697b4516e5")
    args=load("utf8_native_sparse_trial.json",PREV),tests["image"]
    summary=check(t,c,*args)
    if trial is not None or cost is not None:
        require(trial is not None and cost is not None,"provide both reports")
        u,v=(json.loads(p.read_bytes()) for p in (trial,cost))
        check(u,v,*args)
        require((u,v)==(t,c),"data changed")
    return summary


if __name__=="__main__":
    print(verify(*map(Path,sys.argv[1:])))
