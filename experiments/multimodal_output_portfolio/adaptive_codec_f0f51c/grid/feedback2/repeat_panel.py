"""Sixth GRID panel. Only disjoint source objects, never selection by score."""

import argparse
from collections import Counter
import hashlib
import os
from pathlib import Path

import numpy as np

import catalogue as c
import cohorts
import extract_grid as x
import holdout as h
import recordings
import panel as fifth
import resume_range
import study as s
import third


HERE=Path(__file__).resolve().parent
OUT=Path("repeat1")
OLD="35489d4e693daead2199bd566b954901dfea1a7467b5c01665e1dff1da98b589"
PRIOR=Path("recheck1")
RECENT=Path("third1")
PEOPLE=c.GROUPS["final"]
SCHEDULE=OUT/"choice.json"
CERT=OUT/"admission.json"
PLAN=HERE/"REPLICATION_PLAN_ZH.md"
FIFTH="14781cb994c959424a75fd8836b62f3ddc732ca9fd2958853728464e19f30d84"


def selected(n):
    members=c.members(s.DATA,n)
    old=c.selected(s.DATA,n)+recordings.selected(s.DATA,n)+third.selected(s.DATA,n)
    used={v.filename for row in old for v in row}
    for groups in cohorts.select(s.DATA,n).values():
        used.update(v.filename for row in groups.values() for v in row)
    used.update(v.filename for g in fifth.selected(n) for v in g)
    if len(used)!=648:
        raise ValueError("previous captures")
    result=[]
    for t in cohorts.TOKENS:
        key="".join(t)
        names=sorted(k for k,v in members.items() if k.startswith(key) and v.filename not in used)
        if len(names)<8:
            raise ValueError("insufficient unused material")
        token=f"GRID-REPEAT-F0F51C/{n}/{key}".encode("ascii")
        start=int.from_bytes(hashlib.sha256(token).digest(),"big")%(len(names)-7)
        result.append([members[k] for k in names[start:start+8]])
    return result


def choice():
    if s.sha(s.ADMISSION)!=OLD or s.sha(fifth.CERT)!=FIFTH:
        raise ValueError("earlier admission")
    tag=hashlib.sha256()
    size=packets=records=0
    for n in PEOPLE:
        for row in selected(n):
            packets+=len(list(c.packs(row)))
            for v in row:
                tag.update(v.filename.encode())
                tag.update(v.CRC.to_bytes(4,"big"))
                size+=v.compress_size
                records+=1
    if records!=1536:
        raise ArithmeticError("size")
    return dict(plan=s.sha(PLAN),source=s.sha(__file__),loader=s.sha(resume_range.__file__),
                prior=FIFTH,decoder=x.code(),previous=cohorts.design(),identity=tag.hexdigest(),
                compressed=size,packets=packets,scheduled=records)


def split(url,extent):
    # Exact byte ranges validated by the same reader. Try the unsplit request first.
    lo,hi,total=extent
    try:
        return resume_range.read_range(url,extent)
    except OSError as exc:
        if str(exc)!="source interrupted" or hi-lo<=65536:
            raise
    step=min(524288,(hi-lo+1)//2)
    return b"".join(resume_range.read_range(url,(i,min(i+step,hi),total))
                    for i in range(lo,hi,step))


def fetch(pin,offset,stride):
    if not 0<=offset<stride or s.sha(SCHEDULE)!=pin or choice()!=h.read(SCHEDULE):
        raise ValueError("selection or shard")
    c.get=split
    dest=OUT/"captures"
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    for n in PEOPLE[offset::stride]:
        count=0
        for j,g in enumerate(selected(n)):
            count+=x.process(s.DATA,dest,n,j,g)
        print("done",n,count,flush=True)


def previous():
    keys=fifth.previous()
    checked=fifth.verified(FIFTH)
    recent=set()
    for n in PEOPLE:
        for j in range(16):
            with np.load(fifth.OUT/"captures"/f"speaker{n:02d}"/f"batch{j:02d}.npz",allow_pickle=False) as block:
                recent.update(block["sha"].tolist())
    if len(checked["labels"])!=1525 or len(keys|recent)!=10600:
        raise ValueError("fifth coverage")
    if h.digest("".join(sorted(recent)).encode())!=h.read(fifth.CERT)["sources"]:
        raise ValueError("capture identity")
    return keys|recent


def read(pin,audit=False):
    if s.sha(SCHEDULE)!=pin or choice()!=h.read(SCHEDULE):
        raise ValueError("changed panel")
    x0=set()
    errors=Counter()
    audio=[]
    frames=[]
    actor=[]
    labels=[]
    sizes=[]
    for n in PEOPLE:
        before=len(labels)
        for j,g in enumerate(selected(n)):
            p=OUT/"captures"/f"speaker{n:02d}"/f"batch{j:02d}.npz"
            with np.load(p,allow_pickle=False) as data:
                good=data["good"]
                if (
                    data["version"].item()!=x.code() or good.shape!=(8,) or good.dtype!=np.bool_
                    or not np.array_equal(good,data["reason"]=="")
                    or data["names"].tolist()!=[Path(v.filename).stem.lower() for v in g]
                    or data["crc"].tolist()!=[v.CRC for v in g] or data["sha"].shape!=(8,)
                ):
                    raise ValueError("different extract")
                x0.update(data["sha"].tolist())
                errors.update(data["reason"][~good].tolist())
                audio.append(data["wav"][good])
                frames.append(data["frames"][good])
                actor.extend([n]*int(good.sum()))
                labels.extend([divmod(j,4)]*int(good.sum()))
        sizes.append(len(labels)-before)
    if (
        len(x0)!=1536 or min(sizes)<=0
        or not set(errors)<={"clock","too short","sound gap","video gap"}
        or (audit and x0&previous())
    ):
        raise ValueError("coverage")
    raw=dict(audio=np.concatenate(audio),video=np.concatenate(frames),
             actor=np.asarray(actor),labels=np.asarray(labels))
    info=dict(schedule=pin,prior=10600,overlap=0,sources=h.digest("".join(sorted(x0)).encode()),
              admitted=len(labels),selected=len(x0),errors=dict(errors),speakers=len(PEOPLE),
              minimum=min(sizes),maximum=max(sizes),incomplete=sum(i<128 for i in sizes),
              fields=h.stamp(raw))
    return raw,info


def verified(admission):
    if s.sha(CERT)!=admission:
        raise ValueError("admission")
    d=h.read(CERT)
    raw,actual=read(d["schedule"])
    if d!=actual:
        raise ValueError("bank")
    return raw


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("choice","fetch","admit"))
    p.add_argument("schedule",nargs="?")
    p.add_argument("offset",nargs="?",type=int)
    p.add_argument("stride",nargs="?",type=int)
    os.umask(0o077)
    opts=p.parse_args()
    if opts.mode=="choice":
        print(h.save(SCHEDULE,choice()),flush=True)
    elif opts.mode=="fetch":
        fetch(opts.schedule,opts.offset,opts.stride)
    else:
        print(h.save(CERT,read(opts.schedule,True)[1]),flush=True)
