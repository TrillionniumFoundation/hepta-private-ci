"""All 224 remaining GRID recordings per final speaker. No post-score selection."""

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
import repeat_panel as prev
import study as s


HERE=Path(__file__).resolve().parent
OUT=Path("last2")
PEOPLE=prev.PEOPLE
SCHEDULE=OUT/"choice.json"
CERT=OUT/"admission.json"
PLAN=HERE/"LAST_PLAN_ZH.md"
EARLIER="b75d8f7056ed4d04fa076c01256979002684b9e88e24204dfafd1d9924169359"


def selected(n):
    members=c.members(s.DATA,n)
    old=c.selected(s.DATA,n)+prev.recordings.selected(s.DATA,n)+prev.third.selected(s.DATA,n)
    old+=prev.fifth.selected(n)+prev.selected(n)
    used={v.filename for row in old for v in row}
    for groups in cohorts.select(s.DATA,n).values():
        used.update(v.filename for row in groups.values() for v in row)
    items=sorted((v for v in members.values() if v.filename not in used),key=lambda v:v.header_offset)
    if len(used)!=776 or len(members)!=1000 or len(items)!=224:
        raise ValueError("remaining source files")
    return [items[i:i+8] for i in range(0,224,8)]


def classify(name):
    return ("blps".index(name[0]),"bgrw".index(name[1]))


def choice():
    if s.sha(prev.CERT)!=EARLIER:
        raise ValueError("previous admission")
    tag=hashlib.sha256()
    size=packets=records=0
    counts=[]
    for n in PEOPLE:
        groups=selected(n)
        hist=np.zeros((4,4),dtype=int)
        for row in groups:
            packets+=len(list(c.packs(row)))
            for v in row:
                hist[classify(Path(v.filename).stem.lower())]+=1
                tag.update(v.filename.encode())
                tag.update(v.CRC.to_bytes(4,"big"))
                size+=v.compress_size
                records+=1
        counts.append(hist.tolist())
    if records!=2688 or np.min(counts)!=2 or np.max(counts)!=16:
        raise ArithmeticError("size")
    return dict(plan=s.sha(PLAN),source=s.sha(__file__),loader=s.sha(prev.__file__),
                prior=EARLIER,decoder=x.code(),identity=tag.hexdigest(),counts=counts,
                compressed=size,packets=packets,scheduled=records)


def fetch(pin,offset,stride):
    if not 0<=offset<stride or s.sha(SCHEDULE)!=pin or choice()!=h.read(SCHEDULE):
        raise ValueError("selection or shard")
    c.get=prev.split
    dest=OUT/"captures"
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    for n in PEOPLE[offset::stride]:
        count=0
        for j,g in enumerate(selected(n)):
            count+=x.process(s.DATA,dest,n,j,g)
        print("done",n,count,flush=True)


def previous():
    keys=prev.previous()
    checked=prev.verified(EARLIER)
    recent=set()
    for n in PEOPLE:
        for j in range(16):
            with np.load(prev.OUT/"captures"/f"speaker{n:02d}"/f"batch{j:02d}.npz",allow_pickle=False) as block:
                recent.update(block["sha"].tolist())
    if len(checked["labels"])!=1525 or len(keys|recent)!=12136:
        raise ValueError("sixth coverage")
    if h.digest("".join(sorted(recent)).encode())!=h.read(prev.CERT)["sources"]:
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
                labels.extend(classify(v) for v in data["names"][good])
        sizes.append(len(labels)-before)
    if (
        len(x0)!=2688 or min(sizes)<=0
        or not set(errors)<={"clock","too short","sound gap","video gap"}
        or (audit and x0&previous())
    ):
        raise ValueError("coverage")
    raw=dict(audio=np.concatenate(audio),video=np.concatenate(frames),
             actor=np.asarray(actor),labels=np.asarray(labels))
    info=dict(schedule=pin,prior=12136,overlap=0,sources=h.digest("".join(sorted(x0)).encode()),
              admitted=len(labels),selected=len(x0),errors=dict(errors),speakers=len(PEOPLE),
              minimum=min(sizes),maximum=max(sizes),incomplete=sum(i<224 for i in sizes),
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
