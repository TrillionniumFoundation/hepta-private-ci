"""Pair an already frozen factorial tape. Compare each split to the entire smaller-source menu."""
from hashlib import sha256
from math import lcm
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import numpy as np

from .replay import (MODES,RANK,INTENTS,TEACHERS,PARTS,OLD,NEW,HERE,clock,require,hash_file)
from .model import FAMILIES,LEVELS,UNIFORM,SPLITS,invoice
from ..student_teacher_crossstream.audit import source,positions

RULES=("pure","price")
KEYS=tuple((a,b,q,r) for a in FAMILIES for b in LEVELS for q in SPLITS for r in RULES)
SIZE=len(KEYS)
COUNT=np.array([sum(n>0 for n in k[2]) for k in KEYS])
MAIN=KEYS.index(("demand","R",(8,8,8),"pure"))


def encode(key):
    arm,letter,parts,rule=key
    return f"{arm}/{letter}/"+",".join(map(str,parts))+"/"+rule


def unpack(data,n):
    codes=np.frombuffer(data,dtype=np.uint8).reshape(n*2,488)
    raw=np.unpackbits(codes,axis=1,bitorder="little")
    require(not raw[:,SIZE:].any())
    return raw[:,:SIZE].reshape(n,2,SIZE)


def score_task(y,x):
    require(len(y)==len(x)>0)
    marked=x[y>=2].sum(axis=0,dtype=np.int32)
    mistakes=x[y<2].sum(axis=0,dtype=np.int32)
    return marked*4-mistakes


def reduce(tasks):
    scale=lcm(*(n for n,t in tasks))
    arr=np.stack([t for _,t in tasks])
    total=arr.sum(axis=0)
    a=sum(values.astype(object)*(scale//n) for n,values in tasks)
    bad=(arr<0).sum(axis=0)
    return dict(raw=total,macro=a,scale=scale*len(tasks),loss=bad,units=len(tasks))


def confirm(policies,stage,ref):
    for mode in MODES:
        for order in RANK:
            for part in PARTS:
                name="/".join((mode,order,part))
                group=ref["results" if stage=="full" else "groups"][name]["cells"]
                for d in (*INTENTS,"all"):
                    data=policies[name+"/"+d]
                    for j,desc in enumerate(ref["models"]):
                        key,m,price=desc.split("/")
                        column=KEYS.index((stage,key,SPLITS[UNIFORM[int(m)-1]],price))
                        rows=[group[t+"/"+d]["metrics"][j] for t in TEACHERS]
                        require(sum(4*(r[4]+r[5])-r[6] for r in rows)==data["raw"][column])
                        require(sum(r[10] for r in rows)==data["loss"][column])
                        require(abs(sum(r[0] for r in rows)/3-data["macro"][column]/data["scale"])<1e-9)


def gather(repo,tape,lock):
    require(hash_file(tape)==lock["actions"] and tape.stat().st_size==lock["size"])
    for path,stamp in lock["hashes"].items():
        require(hash_file(HERE.parent/path)==stamp)
    sessions,index=source(repo)
    tails=[positions(sessions[t]) for t in TEACHERS]
    panels={}
    with tape.open("rb") as f:
        require(f.read(4)==b"CSH1")
        for mode in MODES:
            for order in RANK:
                joint=[[],[]]
                for d in INTENTS:
                    local=[[],[]]
                    groups=index[d] if order=="forward" else index[d][::-1]
                    for tasks,_ in groups:
                        flags=f.read(1)[0]
                        require(flags in (0,1,3))
                        for uid in tasks:
                            for who in range(3):
                                y=np.asarray([outcome for point,outcome in tails[who][mode,uid]])
                                decoded=unpack(f.read(len(y)*976),len(y))
                                moves=score_task(y,decoded)
                                for p in range(2):
                                    require(flags>>p&1 or not decoded[:,p].any())
                                    local[p].append((len(y),moves[p]))
                    for p,v in enumerate(PARTS):
                        panels["/".join((mode,order,v,d))]=reduce(local[p])
                        joint[p].extend(local[p])
                for p,v in enumerate(PARTS):
                    panels["/".join((mode,order,v,"all"))]=reduce(joint[p])
        require(not f.read(1))
    require(sum(data["units"] for k,data in panels.items() if k.endswith("/all"))==8*342)
    for path,arm in zip((OLD/"results.json",NEW/"demand.json",NEW/"matched.json"),FAMILIES):
        confirm(panels,arm,json.loads(path.read_bytes()))
    return panels


def fee_grid(lock,mode,order,part,domain):
    rows=[]
    for d in INTENTS:
        if domain in (d,"all"):
            entry=lock["entries"][mode+"/"+order+"/"+d]
            fees=invoice(np.asarray(entry["charges"][part],dtype=np.int64),entry["blocks"])
            rows.append(np.repeat(fees.reshape(-1,6),2,axis=0))
    return sum(rows)


def summarize(data):
    summary={}
    for title,row in data.items():
        stats={}
        for label in ("raw","macro"):
            values=row[label]
            denominator=1 if label=="raw" else row["scale"]
            def report(i):
                return dict(value=str(F(int(values[i]),denominator)),tag=encode(KEYS[i]),
                            loss=int(row["loss"][i]))
            def top(condition):
                winners=np.flatnonzero(condition)
                if not len(winners):
                    return None
                return report(winners[np.argmax(values[winners])])
            single=values[COUNT==1].max()
            dual=values[COUNT==2].max()
            strict=(values>max(0,single,dual))&(COUNT==3)
            stats[label]=dict(primary=report(MAIN),single=top(COUNT==1),dual=top(COUNT==2),
                       triple=top(COUNT==3),strict=int(strict.sum()),
                       clean=top((COUNT==3)&(row["loss"]==0)),passed=int((strict&(row["loss"]==0)).sum()))
        summary[title]=stats
    return summary


def joint(data):
    results={}
    for mode in MODES:
        for part in PARTS:
            for intent in (*INTENTS,"all","each"):
                items=[data["/".join((mode,o,part,k))] for o in RANK
                       for k in (INTENTS if intent=="each" else [intent])]
                margins=[r["raw"]-max(0,r["raw"][COUNT<3].max()) for r in items]
                m=np.minimum.reduce(margins)
                losses=np.maximum.reduce([x["loss"] for x in items])
                best=max(m[COUNT==3])
                strict=(m>0)&(COUNT==3)
                idx=np.flatnonzero((COUNT==3)&(m==best))[0]
                results[mode+"/"+part+"/"+intent]=dict(raw=int(best),tag=encode(KEYS[idx]),
                      strict=int(strict.sum()),passed=int((strict&(losses==0)).sum()))
    return results


def run(repo,path):
    lock=json.loads((HERE/"actions.json").read_bytes())
    data=gather(repo,path,lock)
    stored={k:dict(raw=v["raw"].tolist(),loss=v["loss"].tolist(),
                   macro_sha256=sha256(json.dumps(v["macro"].tolist()).encode()).hexdigest(),
                   scale=v["scale"],units=v["units"]) for k,v in data.items() if not k.endswith("/all")}
    stamp={x:hash_file(HERE/x) for x in ("actions.json","score.py","test_score.py")}
    return dict(summary=summarize(data),both=joint(data),files=stamp),dict(
             shape=[3,2,325,2],order=["arm","key","split","rule"],ledger=stored,files=stamp)


if __name__=="__main__":
    require(len(sys.argv)==5)
    begin=clock()
    choices,details=run(Path(sys.argv[3]),Path(sys.argv[4]))
    with Path(sys.argv[2]).open("x") as f:
        print(json.dumps(details,sort_keys=True,separators=(",",":")),file=f)
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(ns=[u-v for u,v in zip(clock(),begin)])),file=f)
    print(json.dumps(choices,sort_keys=True,indent=2))
