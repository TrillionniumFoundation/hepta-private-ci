"""One disjoint training stream per domain, direction and equal source subset."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack
from time import process_time_ns,perf_counter_ns
import json
import sys

from .bridge import prepare
from .commit import elapsed
from .hot_receiver import LABELS,KEYS,RULES,choices,quota,code,read_prior,decode
from .native import inventory
from .routes import HERE,CASES,valid,encode

TESTED=("mms12","mobile12","service")


def packet(mask,previous):
    if not previous:
        return b"\x00"
    return b"\x0c"+b"".join(lane[q] for q,lane in zip(quota(mask),previous,strict=True))


def digest(tables):
    h=sha256()
    for body in tables:
        h.update(pack("<I",len(body))+body)
    return h.hexdigest()


def fit(groups,mask):
    stream=prepare(groups)
    samples=[]
    reads=packets=queries=0
    for records,(bank,_,_) in zip(groups,stream,strict=True):
        body=packet(mask,bank)
        z,propose=read_prior(mask,body)
        packets+=len(body)
        reads+=body[0]
        queries+=len(records)
        seen=[]
        first=None
        for h,_,_,truth in records:
            seen.append(h)
            if h not in propose:
                continue
            keys=choices(z,tuple(seen))
            if first is None:
                first=keys
            samples.append((keys,first,truth))
    plain=[r[2] for r in samples]
    shuffled=plain.copy()
    Random(0).shuffle(shuffled)
    tables=[b"",code(mask,"all",set())]
    size=[0,0]
    for tag,(time,key,method) in zip(LABELS[2:],RULES,strict=True):
        n=Counter()
        correct=Counter()
        for (occ,group,_),label in zip(samples,shuffled if method=="shuffle" else plain,strict=True):
            k=(occ if time=="query" else group)[KEYS.index(key)]
            n[k]+=1
            correct[k]+=label
        table={k for k,v in n.items() if method=="seen" or
               (5*correct[k]>v if method=="gain" else correct[k]==v)}
        body=code(mask,tag,table)
        valid(decode(mask,tag,body)==table)
        tables.append(body)
        size.append(len(table))
    return tables,dict(digest=digest(tables),sizes=list(map(len,tables)),entries=size,
                       groups=len(groups),reads=reads,packets=packets+1,keys=queries,
                       eligible_labels=len(plain))


def models(groups):
    for parity in range(2):
        train=groups[parity::2]
        for mask in range(1,8):
            tables,info=fit(train,mask)
            yield parity,mask,tables,info


def pins():
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in (
        "HOT.md","hot_receiver.py","hot_train.py","hot_run.py","hot_score.py",
        "test_hot.py","bridge.py","orders.py","seed.txt")}


def build(repo):
    source=inventory(repo)
    models_summary={}
    for case in TESTED:
        models_summary[case]={f"{p}.{m}":info for p,m,_,info in models(source[CASES[case][0]])}
    return dict(files=pins(),labels=LABELS,cases=models_summary)


def save(target,name,value,initial,cpu):
    for suffix,result in (("",value),("_time",elapsed(initial,cpu))):
        with (target/(name+suffix+".json")).open("xb") as f:
            f.write(encode(result))


if __name__=="__main__":
    wall,cpu=perf_counter_ns(),process_time_ns()
    save(Path(sys.argv[2]),"hot_train",build(Path(sys.argv[1])),wall,cpu)
