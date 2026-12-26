"""Choose enrollment, independent evaluation and next-use captures before any grading."""

import argparse
from collections import Counter
import hashlib
import itertools
import json
import os
from pathlib import Path

import numpy as np

import catalogue as c
import extract_grid as x
import holdout as h
import recordings
import resume_range
import third
import third_grade

HERE=Path(__file__).resolve().parent
PLAN=HERE/"PLAN_ZH.md"
TOKENS=list(itertools.product("blps","bgrw"))
PEOPLE={"A":c.GROUPS["train"],"B":c.GROUPS["final"],"C":c.GROUPS["final"]}
SIZE={"A":136,"B":1536,"C":96}


def design():
    return dict(code=h.rg.sha(Path(__file__)),plan=h.rg.sha(PLAN),previous=third.version(),
                prior=h.rg.sha(third_grade.ADMISSION),decoder=x.code())


def select(home,n):
    records=c.members(home,n)
    prior=c.selected(home,n)
    if n in PEOPLE["B"]:
        prior=prior+recordings.selected(home,n)+third.selected(home,n)
    removed={t.filename for group in prior for t in group}
    if len(removed)!=len(prior)*8:
        raise ValueError("historical keys")
    result={}
    for stage,people in PEOPLE.items():
        if n not in people:
            continue
        groups=range(16) if stage=="B" else [people.index(n)%16]
        batch={}
        for i in groups:
            tag="".join(TOKENS[i])
            keys=sorted(k for k,v in records.items() if k.startswith(tag) and v.filename not in removed)
            if len(keys)<8:
                raise ValueError("capture capacity")
            data=f"GRID-OWNER-F0F51C/{stage}/{n}/{tag}".encode("ascii")
            j=int.from_bytes(hashlib.sha256(data).digest(),"big")%(len(keys)-7)
            batch[i]=[records[k] for k in keys[j:j+8]]
            removed.update(e.filename for e in batch[i])
        result[stage]=batch
    return result


def schedule(home):
    report={}
    for k,people in PEOPLE.items():
        digest=hashlib.sha256()
        length=pieces=count=0
        for n in people:
            for i,group in select(home,n)[k].items():
                pieces+=len(list(c.packs(group)))
                for m in group:
                    digest.update(m.filename.encode())
                    digest.update(m.CRC.to_bytes(4,"big"))
                    length+=m.compress_size
                    count+=1
        if count!=SIZE[k]:
            raise ArithmeticError("cohort size")
        report[k]=dict(selected=count,identity=digest.hexdigest(),compressed=length,requests=pieces)
    return dict(version=design(),panels=report)


def acquire(home,out,start,stride):
    if not 0<=start<stride:
        raise ValueError("partition")
    if schedule(home)!=h.read(HERE/"schedule_v1.json"):
        raise ValueError("selection")
    c.get=resume_range.read_range
    for stage,people in PEOPLE.items():
        dest=out/"captures"/stage
        dest.mkdir(parents=True,exist_ok=True,mode=0o700)
        for n in people[start::stride]:
            accepted=0
            for i,g in select(home,n)[stage].items():
                accepted+=x.process(home,dest,n,i,g)
            print("stage",stage,n,accepted,flush=True)


def take(home,out,stage):
    if stage not in PEOPLE or design()!=h.read(HERE/"schedule_v1.json")["version"]:
        raise ValueError("stage identity")
    labels=[]
    actor=[]
    wav=[]
    video=[]
    seen=set()
    failure=Counter()
    per=[]
    for n in PEOPLE[stage]:
        before=len(labels)
        for i,g in select(home,n)[stage].items():
            p=out/"captures"/stage/f"speaker{n:02d}"/f"batch{i:02d}.npz"
            with np.load(p,allow_pickle=False) as data:
                good=data["good"]
                if (
                    data["version"].item()!=x.code() or good.shape!=(8,) or good.dtype!=np.bool_
                    or not np.array_equal(good,data["reason"]=="")
                    or data["names"].tolist()!=[Path(e.filename).stem.lower() for e in g]
                    or data["crc"].tolist()!=[e.CRC for e in g]
                    or data["sha"].shape!=(8,)
                ):
                    raise ValueError("record")
                seen.update(data["sha"].tolist())
                failure.update(data["reason"][~good].tolist())
                labels.extend([divmod(i,4)]*int(good.sum()))
                actor.extend([n]*int(good.sum()))
                wav.append(data["wav"][good])
                video.append(data["frames"][good])
        per.append(len(labels)-before)
    if len(seen)!=SIZE[stage] or min(per)==0 or not set(failure)<={"clock","too short","sound gap","video gap"}:
        raise ValueError(("coverage",stage,len(seen),min(per),failure))
    arrays=dict(audio=np.concatenate(wav),video=np.concatenate(video),
                labels=np.asarray(labels),actor=np.asarray(actor))
    info=dict(selected=len(seen),usable=len(labels),omitted=dict(failure),
              sources=h.digest("".join(sorted(seen)).encode()),fields=h.stamp(arrays),
              people=len(per),minimum=min(per),maximum=max(per))
    return arrays,info,seen


def admit(home,out,second,last):
    if schedule(home)!=h.read(HERE/"schedule_v1.json"):
        raise ValueError("plan drift")
    prior=third.overlap(home,second)
    recent=set()
    for n in c.GROUPS["final"]:
        for i in range(16):
            with np.load(last/f"speaker{n:02d}"/f"batch{i:02d}.npz",allow_pickle=False) as a:
                recent.update(a["sha"].tolist())
    if (
        recent&prior or len(prior|recent)!=7296
        or h.digest("".join(sorted(recent)).encode())!=h.read(third_grade.ADMISSION)["sources"]
    ):
        raise ValueError("older panels")
    seen=prior|recent
    groups={}
    for stage in PEOPLE:
        _,info,keys=take(home,out,stage)
        if keys&seen:
            raise ValueError("overlap")
        groups[stage]=info
        seen|=keys
    summary=dict(schedule=h.rg.sha(HERE/"schedule_v1.json"),historical=7296,
                 panels=groups,overlap=0,distinct=len(seen))
    print(h.save(out/"admission.json",summary),flush=True)


def open_bank(home,out,stage,admission):
    raw,note,_=take(home,out,stage)
    record=h.read(out/"admission.json")
    if (
        record["schedule"]!=h.rg.sha(HERE/"schedule_v1.json")
        or admission!=h.rg.sha(out/"admission.json") or record["panels"][stage]!=note
    ):
        raise ValueError("admission")
    return raw


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("home",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("op",choices=("choose","get","admit"))
    parser.add_argument("inputs",nargs="*")
    a=parser.parse_args()
    os.umask(0o077)
    if a.op=="choose":
        print(json.dumps(schedule(a.home)))
    elif a.op=="get":
        acquire(a.home,a.out,*map(int,a.inputs))
    else:
        admit(a.home,a.out,*map(Path,a.inputs))
