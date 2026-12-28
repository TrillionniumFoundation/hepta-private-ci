"""Extract the preregistered label sets without replacing missing observations."""
from pathlib import Path
import json
import sys
from lineage_source import check,digest,wire
from reg80_fetch import inventory,verify


def bit(v):
    return type(v) in (int,bool) and v in (0,1)


def parse(name,ids,item):
    if name=="multilingual":
        if type(item) is not dict or set(item)-set(ids):
            return dict(status="unknown_id")
        if any(type(v) is not dict or not bit(v.get("resolved")) for v in item.values()):
            return dict(status="invalid_status")
        positive={k for k,v in item.items() if v["resolved"]}
        if len(item)<len(ids):
            return dict(status="incomplete",reported=len(item),positive=len(positive))
    else:
        entries=item.get("resolved") if type(item) is dict else None
        if type(entries) is int and 0<=entries<=len(ids):
            return dict(status="count_only",reported=entries)
        if type(entries) is not list or not all(type(k) is str for k in entries):
            return dict(status="no_list")
        positive=set(entries)
        if len(positive)!=len(entries) or positive-set(ids):
            return dict(status="invalid_list")
    return dict(status="complete",bits="".join(str(int(k in positive)) for k in ids))


def read(folder):
    data=inventory()
    meta={}
    for name,sub in data.items():
        stats=[]
        for i,(path,h,n) in enumerate(sub["submissions"]):
            f=folder/h
            if not f.exists():
                stats.append(dict(index=i,status="unavailable"))
                continue
            blob=f.read_bytes()
            pin=verify(blob,h,n)
            item=json.loads(blob)
            record=parse(name,sub["ids"],item)
            stats.append(dict(index=i,content=pin,**record))
        meta[name]=stats
    return dict(frame=digest(data),records=meta)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(read(Path(sys.argv[1]))))
