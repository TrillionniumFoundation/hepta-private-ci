"""Commit the experiment universe without reading any result file."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json,sys
from lineage_source import check,digest,wire

ROOT=Path(__file__).resolve().parent


def read(key):
    return json.loads((ROOT/("reg"+key+".json")).read_bytes())


def rank(word):
    return sha256(("HEPTA.84.repo.split.v1/"+word).encode("ascii")).digest()


def group(item):
    return item.rsplit("-",1)[0]


def make():
    meta=read("80_frame")
    full=read("84_frame")
    rows=read("84_inventory")
    previous=read("70_inventory")+read("72_inventory")
    prior=set(read("70_frame")+read("72_frame"))
    for item in meta.values():
        previous.extend(item["submissions"])
        prior.update(item["ids"])
    old={r[0].split("/")[2] for r in previous}
    novel=[i for i,row in enumerate(rows) if row[0].split("/")[2] not in old]
    check(len(full)==len(set(full))==2294 and len(novel)==8 and len(rows)==24)
    check(len({r[1] for r in rows})==24)
    groups=defaultdict(list)
    for i,t in enumerate(full):
        if t not in prior:
            groups[group(t)].append(i)
    drop=[]
    sets=[]
    for g in sorted(groups):
        data=sorted(groups[g],key=lambda i:rank(full[i]))
        n=4*(len(data)//4)
        drop.extend(data[n:])
        sets.extend(data[i:i+4] for i in range(0,n,4))
    ordered=sorted(sets,key=lambda item:rank("batch/"+full[item[0]]))
    split=[ordered[i::4] for i in range(4)]
    keep={v for batch in split for item in batch for v in item}
    check(len(keep)==1568 and len(drop)==19 and not keep.intersection(drop))
    check(all(len(g)==98 for g in split))
    check({full[i] for i in keep|set(drop)}==set(full)-prior)
    check(all(len({group(full[i]) for i in row})==1 for row in sets))
    return dict(source=digest(rows),frame=digest(full),stages=split,discard=sorted(drop),
                overlap=len(set(full)&prior),new=novel,reused=sorted(set(range(24))-set(novel)),
                counts={k:len(v) for k,v in groups.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(wire(make()))
