"""Recompute frozen summaries. Standard library only, with no native loading."""
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import random
import statistics


HERE=Path(__file__).resolve().parent
SIZES=(1,8,64,256,1024,4096)
ARMS=("no_change","fixed_routing","learned_routing","single_head","shared_encoder",
      "duplicated_encoder","context_lesion","zero_delta")


def quantile(values,p):
    return sorted(values)[math.ceil(p*len(values))-1]


def csv_bytes(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def bootstrap(values):
    rng=random.Random(1877)
    means=[]
    for _ in range(5000):
        means.append(sum(rng.choices(values,k=len(values)))/len(values))
    return quantile(means,.025),quantile(means,.975)


def fmt(v):
    return "%.9f"%v


def write(rows,record=False,verify=False):
    blocks=defaultdict(list)
    fixtures=defaultdict(dict)
    seen={}
    for r in rows:
        arm=r["arm"]
        size=int(r["size"])
        item={k:int(v) for k,v in r.items() if k not in ["arm","series","digest","latency_ns"]}
        item.update(series=r["series"],digest=r["digest"],lat=list(map(int,r["latency_ns"].split())))
        assert len(item["lat"])==item["m"]==54 and item["n"] in (53,54)
        key=(item["seed"],r["series"],item["window"],size)
        assert arm not in fixtures[key]
        fixtures[key][arm]=item
        assert item["cell_bytes"]==8*(0 if arm=="no_change" else 1 if arm=="single_head" else size)
        if arm in ("learned_routing","shared_encoder","duplicated_encoder","zero_delta","context_lesion"):
            assert item["uses"]==item["updates"]==(item["m"]+item["n"])*size
            assert item["encodes"]==(item["uses"] if arm=="duplicated_encoder" else (item["m"]+item["n"]))
        if arm=="fixed_routing":
            assert item["updates"]==item["n"]*size and item["uses"]==item["updates"]+item["head_selected"]
        if arm=="no_change":
            assert item["hits"]==item["gate_hits"] and item["uses"]==item["encodes"]==0
        if arm=="single_head":
            assert item["uses"]==item["encodes"]==item["n"]+item["m"]
        k=(r["series"],item["window"],size,arm)
        comparable=(item["digest"],item["hits"],item["gate_hits"],item["uses"],item["updates"],item["encodes"])
        assert seen.setdefault(k,comparable)==comparable
        blocks[size,arm].append(item)
    assert len(rows)==6912 and len(fixtures)==864 and len(seen)==2304
    for f in fixtures.values():
        assert set(f)==set(ARMS)
        assert f["shared_encoder"]["digest"]==f["duplicated_encoder"]["digest"]
        assert f["no_change"]["digest"]==f["zero_delta"]["digest"]
        assert len({v["gate_hits"] for v in f.values()})==1
    summaries,paired=[],[]
    for size in SIZES:
        for arm in ARMS:
            b=blocks[size,arm]
            assert len(b)==144
            all_lat=[n for x in b for n in x["lat"]]
            early=[x for x in b if x["window"]==1 and x["seed"]==7369]
            future=[x for x in b if x["window"]==6 and x["seed"]==7369]
            assert len(early)==len(future)==24
            total=sum(x["m"] for x in b)
            time=sum(x["audit_ns"] for x in b)
            train=sum(x["cal_ns"] for x in b)
            uses=sum(x["uses"] for x in b)
            encodes=sum(x["encodes"] for x in b)
            hits=sum(x["hits"] for x in future)
            delta=[100*(x["hits"]-x["gate_hits"])/x["m"] for x in future]
            lo,hi=bootstrap(sorted(delta))
            summaries.append(dict(size=size,arm=arm,early_hits=sum(x["hits"] for x in early),
                future_hits=hits,future_n=1296,future_pct=fmt(100*hits/1296),
                delta_pp=fmt(statistics.fmean(delta)),lo_pp=fmt(lo),hi_pp=fmt(hi),
                improved=sum(d>0 for d in delta),regressed=sum(d<0 for d in delta),
                negative_transfer_rate=fmt(sum(d<0 for d in delta)/len(delta)),
                changed=sum(x["changed"] for x in future),
                p50_ms=fmt(quantile(all_lat,.5)/1e6),p95_ms=fmt(quantile(all_lat,.95)/1e6),
                p99_ms=fmt(quantile(all_lat,.99)/1e6),audit_per_s=fmt(1e9*total/time),
                including_cal_per_s=fmt(1e9*total/(time+train)),
                cpu_us_per_audit_with_cal=fmt(sum(x["cpu_ns"] for x in b)/total/1e3),
                encodes=encodes,head_calls=uses,updates=sum(x["updates"] for x in b),
                reuse=fmt(1-encodes/uses) if uses else "",cell_bytes=b[0]["cell_bytes"],
                sampled_rss_max=max(x["rss_bytes"] for x in b)))
        groups=defaultdict(list)
        for (seed,tag,window,n),f in fixtures.items():
            if n==size:
                a,d=f["shared_encoder"],f["duplicated_encoder"]
                groups[tag].append((a["audit_ns"],d["audit_ns"]))
        diff=[sum(d-a for a,d in values) / len(values) / 54 / 1000 for values in groups.values()]
        assert len(groups)==24 and all(len(v)==6 for v in groups.values())
        ratios=[d/a for values in groups.values() for a,d in values]
        lo,hi=bootstrap(sorted(diff))
        paired.append(dict(size=size,windows=len(ratios),shared_faster=sum(x>1 for x in ratios),
                           median_ratio=fmt(statistics.median(ratios)),
                           saved_us_per_step=fmt(statistics.fmean(diff)),lo_us=fmt(lo),hi_us=fmt(hi)))
    for path,values in (("summary.csv",summaries),("paired.csv",paired)):
        material=csv_bytes(values)
        if record:
            (HERE/path).write_bytes(material)
        if verify:
            assert (HERE/path).read_bytes()==material
    print(csv_bytes(paired).decode(),end="")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Keep assertions enabled")
    meta=json.loads((HERE/"build.json").read_bytes())
    for name,tag in [("measure.csv.gz","samples_sha256"),("host.c","host_sha256")]:
        assert hashlib.sha256((HERE/name).read_bytes()).hexdigest()==meta[tag]
    assert hashlib.sha256((HERE/"table_head.hepta").read_bytes()).hexdigest()==meta["native"]["src"]
    with gzip.open(HERE/"measure.csv.gz","rt") as src:
        write(list(csv.DictReader(src)),verify=True)
