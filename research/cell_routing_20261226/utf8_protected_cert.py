"""Recompute only the non-text aggregate checks. Report the original execution times separately."""
import json
from math import fsum
from pathlib import Path
from statistics import median
import sys

from massive_panel import body,require
from utf8_protected import IMAGE
from utf8_switch_fixture import FROZEN,verified
from hashlib import sha256
from utf8_suffix import JOINED


def read(path,source=None):
    expected=FROZEN
    if source:
        raw=source.read_bytes()
        verified(raw)
        expected=sha256(raw).hexdigest()
    doc=json.loads(path.read_bytes())
    runs=doc["runs"]
    require(doc["image"]==IMAGE and doc["source"]==expected and [r["index"] for r in runs]==list(JOINED),"pins")
    samples=[x["draws"] for x in runs]
    require(all(x["events"]==1024 and 0<=x["novel"]<=x["complete"]<=1024
                and len(x["outputs"])==64 for x in samples),"draws")
    panels={}
    total=[]
    for part,(size,count) in {"test":(58372,1440),"dev":(100337,2500),"b":(118445,3000)}.items():
        checks=doc["checks"][part]
        group=[r["panels"][part] for r in runs]
        require(all((x["rows"],x["octets"],x["events"])==(count,size,size+count) for x in group),"queries")
        require(checks["max_error"]<1e-8 and all(p["gaps"][0]<1e-8 and p["gaps"][1]<=2+1e-8
                                                  for p in group),"guard")
        total.extend([duration for p in group for duration in p["elapsed"]])
        rates=[fsum(items)/size/10 for items in zip(*(r["totals"] for r in group),strict=True)]
        agg=[v/size for v in checks["totals"]]
        require(max(abs(agg[2]-p["totals"][2]/size) for p in group)<1e-12,"fallback")
        wins=[sum(p["totals"][4]<p["totals"][j] for p in group) for j in range(4)]
        panels[part]=dict(means=rates,combined=agg,individual_wins=wins,
            largest=max(p["gaps"][1] for p in group),mixture=max(p["gaps"][0] for p in group),
            prior_discrepancy=checks["max_error"])
    train=[x["train"] for x in runs]
    draws=[x["elapsed"] for x in samples]
    require(min(*total,*train,*draws,doc["wall_ns"])>0,"durations")
    return dict(panels=panels,raw_events=sum(r["events"] for p in runs for r in p["panels"].values()),
        generated={k:sum(x[k] for x in samples) for k in ("events","complete","novel","remaining")},
        wall_s=doc["wall_ns"]/1e9,training_ms=median(train)/1e6,draw_s=median(draws)/1e9,
        queries=len(total),evaluation_sum_s=sum(total)/1e9,
        probe=max(r["depth"] for r in runs))


if __name__=="__main__":
    sys.stdout.buffer.write(body(read(*map(Path,sys.argv[1:])))+b"\n")
