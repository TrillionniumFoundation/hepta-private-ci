"""Verify the published aggregate and its committed sources without private worlds."""
from pathlib import Path
import json

from nine_iut_check import (ANCHOR,N,H,DOMAIN,LAWS,REV,digest,publication,indices,
                            require,dump)

ROOT = Path(__file__).resolve().parent
SUMMARY = "829667ee1582023d0fae31f73462c1c39b65320d9b8cbee6cafd3f0e05f1f94c"


def audit():
    receipt,intent = publication(ROOT)
    raw = (ROOT/"nine_iut_result.json").read_bytes()
    pin = digest(raw)
    require(pin==dict(bytes=71821,sha256=SUMMARY),"reported result")
    d = json.loads(raw)
    require(d["receipt"]==receipt and d["anchor"]==ANCHOR and d["revision"]==REV and
            d["source"]==intent["files"],"receipt and program")
    require(d["pairs"]==N and d["worlds"]==2*N and len(d["blocks"])==256 and
            d["active"] is False and d["settlement"] is False,"sample")
    for i,r in enumerate(d["blocks"]):
        require(r["index"]==i and r["worlds"]==1024 and r["pmfs"]==6144 and
                r["anchor"]==ANCHOR,"block")
    for k in ["pmfs","forwards","worlds"]:
        require(d[k]==sum(row[k] for row in d["blocks"]),"counts")
    for tag in ("recheck","replay"):
        v = json.loads((ROOT/f"nine_iut_{tag}.json").read_bytes())
        require(v["anchor"]==ANCHOR and v["summary"]==pin,"check binding")
        if tag=="recheck":
            require(v["matched"] is True and v["pmfs"]==d["pmfs"] and v["blocks"]==256
                    and v["risk_coordinates"]==13812,"full crosscheck")
        else:
            require(v["matched"]==indices() and v["worlds"]==1024*len(indices()) and
                    v["pmfs"]==6144*len(indices()),"trace replay")
    test = d["comparison"]
    rows = test["rows"]
    require(test["threshold"]==5 and test["log_scale"]==10**12 and
            test["display_scale"]==10**18 and test["joint"] is False,"joint gate")
    require([(r["cohort"],r["law"]) for r in rows]==[(s,l) for s in H for l in LAWS],"panels")
    for r in rows:
        s = r["cohort"]
        require(r["pairs"]==N and r["eta"]==H[s] and
                r["thresholds"]==r["risk_above"]==DOMAIN.get(s,1641)+801,"all k")
        require(r["above"]==[v>5*10**12 for v in r["log_lower_floor"]]==[s!="iid",True,True],
                "strict cutoff away from rounding boundary")
        require(all(0<lo<=hi for lo,hi in r["empirical"]),"descriptive signs")
        print("|",s,"|",r["law"],"|",
              " | ".join("%.8f"%(lo/10**18) for lo,hi in r["empirical"]),"|",
              " / ".join("%.4f"%(v/10**12) for v in r["log_lower_floor"]),"|")


if __name__=="__main__":
    audit()
