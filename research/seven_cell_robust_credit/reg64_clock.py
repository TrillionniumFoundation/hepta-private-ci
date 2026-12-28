"""Freeze the ordered run calendars before receiving any labels."""
import base64
import json
from pathlib import Path
import re
import sys
import zlib

from reg64_source import check,digest,wire,IDS,run,summary

HERE=Path(__file__).resolve().parent
CLOCK_SHA="499d61f701116eff9ad298b8d39834d5bd704b94bdea35282f9f9e6ee350938e"
WIDTH=195


def pack(rows):
    check(digest(rows)==CLOCK_SHA)
    return dict(summary=summary(rows),data=base64.b64encode(zlib.compress(wire(rows),9)).decode())


def unpack(blob):
    check(len(blob)<=74000)
    item=json.loads(blob)
    s=zlib.decompressobj()
    raw=s.decompress(base64.b64decode(item["data"],validate=True),512001)
    check(len(raw)<=512000 and s.eof and not s.unconsumed_tail and not s.unused_data)
    rows=json.loads(raw)
    check(digest(rows)==CLOCK_SHA and wire(rows)==raw)
    check(wire(summary(rows))==wire(item["summary"]))
    return rows


def windows(rows):
    check(len(rows)==1000 and digest(rows)==CLOCK_SHA)
    check({r["workflow_id"] for r in rows}==IDS)
    check(len({r["id"] for r in rows})==len(rows))
    spec={}
    heads=[]
    for wid in sorted(IDS):
        group=[r for r in rows if r["workflow_id"]==wid]
        seq=[r["head_sha"] for r in group]
        check(len(seq)==len(set(seq))==500)
        check(all(re.fullmatch("[a-f0-9]{40}",k) for k in seq))
        heads.append(set(seq))
        tasks=[]
        for idx,r in enumerate(group):
            check(r["run_attempt"]==1 and r["status"]=="completed")
            older=[q["id"] for q in group[:idx]
                   if q["updated_at"]<r["created_at"] and q["head_sha"]!=r["head_sha"]]
            if len(older)>=WIDTH:
                tasks.append([r["id"],older[-WIDTH:]])
        check(len(tasks)==304 and all(len(set([x]+h))==196 for x,h in tasks))
        spec[wid]=tasks
    check(heads[0]==heads[1])
    return spec


def describe(rows):
    index={r["id"]:r for r in rows}
    tasks=windows(rows)
    info={}
    valid=[]
    for w,v in tasks.items():
        valid.append({index[x]["head_sha"] for x,h in v})
        info[w]=dict(n=len(v),ids=[x for x,h in v],hash=digest(v),
                     since=index[v[0][0]]["created_at"],through=index[v[-1][0]]["created_at"])
    return dict(ordered=digest(tasks),overlap=len(valid[0]&valid[1]),workflows=info)


def calendar():
    rows=unpack((HERE/"reg64_clock.json").read_bytes())
    check(wire(describe(rows))==(HERE/"reg64_ids.json").read_bytes())
    return rows


if __name__=="__main__":
    if len(sys.argv)==2:
        rows=run(Path(sys.argv[1]),False)
        with (HERE/"reg64_clock.json").open("xb") as f:
            f.write(wire(pack(rows)))
        with (HERE/"reg64_ids.json").open("xb") as f:
            f.write(wire(describe(rows)))
    sys.stdout.buffer.write(wire(describe(calendar())))
