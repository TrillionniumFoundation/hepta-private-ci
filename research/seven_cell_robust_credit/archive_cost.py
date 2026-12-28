"""Verify both hosts' fixed cold start permutations and account all archive bytes."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

from lineage_source import check,digest,wire


def run(root,prefix):
    signed=(root/"archive_proof.json").read_bytes()
    check(sha256(signed).hexdigest()=="c3eb38c902ce4991ebcc7851119591caaf1eadc8c9b42e18975fc0cb27d0a27e")
    original=json.loads(signed)["cold"]
    hosts={}
    records=None
    order=("MWD","MDW","WMD","WDM","DMW","DWM")
    for label in ("r","p"):
        raw=(root/(prefix+label+".json")).read_bytes()
        data=json.loads(raw)
        if records is None:
            records=data["records"]
        check(data["records"]==records)
        check(records["M"]["root"]==original["root"])
        check(records["M"]["index"]==original["metadata"])
        bodies=dict(M=original["packets"],W=9*(5+4*2304+5),D=5+28*312+9*(5+3))
        for key,info in records.items():
            check(info["packets"]==bodies[key] and info["index"]>0)
            check(info["refused"]==(47 if key=="D" else 45))
            check(info["answers"]==digest(original["answers"]) and info["distinct"]==28)
        check("".join(v[0] for v in data["runs"])=="".join((*order,*reversed(order))))
        metrics={}
        for key in "MWD":
            rows=[v for k,v in data["runs"] if k==key]
            check(len(rows)==12 and all(r["wall"]>0 and r["peak"]>0 and
                                      r["user"]+r["system"]>0 for r in rows))
            metrics[key]=dict(cpu_us=median(r["user"]+r["system"] for r in rows),
                              wall_ns=median(r["wall"] for r in rows),
                              peak_kib=median(r["peak"] for r in rows))
            if prefix=="archive_light_":
                check(all(type(r["image"]) is int and r["image"]>0 for r in rows))
                metrics[key]["image_kib"]=median(r["image"] for r in rows)
        hosts[label]=dict(sha256=sha256(raw).hexdigest(),cpu=data["cpu"],medians=metrics)
    return dict(hosts=hosts,records=records,bytes={k:v["index"]+v["packets"] for k,v in records.items()})


if __name__=="__main__":
    base=Path(sys.argv[1])
    initial=run(base,"archive_")
    separate=run(base,"archive_light_")
    check(initial["records"]==separate["records"] and initial["bytes"]==separate["bytes"])
    for name in ("r","p"):
        check(initial["hosts"][name]["cpu"]==separate["hosts"][name]["cpu"])
    initial["independent"]=separate["hosts"]
    sys.stdout.buffer.write(wire(initial))
