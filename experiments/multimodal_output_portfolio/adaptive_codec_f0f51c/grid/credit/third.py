"""Prospective, source-disjoint recordings for the marginal-credit experiment."""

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
import recordings
import resume_range
import roster_grid as rg

PLAN=Path(__file__).resolve().with_name("PLAN_ZH.md")
SECOND=recordings.PLAN.with_name("admission_v1.json")


def selected(home,n):
    records=c.members(home,n)
    first=c.selected(home,n)
    later=recordings.selected(home,n)
    excluded={k.filename for group in first+later for k in group}
    if n not in c.GROUPS["final"] or len(excluded)!=256:
        raise ValueError("previous selections")
    new=[]
    for a,k in itertools.product("blps","bgrw"):
        keys=sorted(t for t in records if t.startswith(a+k) and records[t].filename not in excluded)
        if len(keys)<8:
            raise ValueError("insufficient new material")
        token=f"GRID-CREDIT-F0F51C/{n}/{a}{k}".encode("ascii")
        i=int.from_bytes(hashlib.sha256(token).digest(),"big")%(len(keys)-7)
        new.append([records[s] for s in keys[i:i+8]])
    return new


def version():
    return dict(
        plan=rg.sha(PLAN),choice=rg.sha(Path(__file__)),
        previous=recordings.version(),admission=rg.sha(SECOND),decoder=x.code(),
    )


def list_members(home):
    h=hashlib.sha256()
    requests=total=0
    names=set()
    for n in c.GROUPS["final"]:
        for group in selected(home,n):
            requests+=len(list(c.packs(group)))
            for member in group:
                key=Path(member.filename).stem.lower()
                if key in names:
                    raise ValueError("duplicate")
                names.add(key)
                h.update(key.encode())
                h.update(member.CRC.to_bytes(4,"big"))
                total+=member.compress_size
    if len(names)!=1536:
        raise ValueError("size")
    return {"design":version(),"identity":h.hexdigest(),"selected":len(names),
            "compressed_bytes":total,"request_groups":requests}


def run(home,work,start,step):
    if not 0<=start<step:
        raise ValueError("partition")
    c.get=resume_range.read_range
    snapshot=version()
    work.mkdir(mode=0o700,parents=True,exist_ok=True)
    for n in c.GROUPS["final"][start::step]:
        count=0
        for i,group in enumerate(selected(home,n)):
            if snapshot!=version():
                raise ValueError("capture changed")
            count+=x.process(home,work,n,i,group)
        print("processed",n,count,flush=True)


def overlap(home,prior):
    known=recordings.overlap(home)
    previous=json.loads(SECOND.read_text())
    if recordings.version()!=previous["design"]:
        raise ValueError("previous design")
    seen=set()
    for n in c.GROUPS["final"]:
        for i in range(16):
            path=prior/f"speaker{n:02d}"/f"batch{i:02d}.npz"
            with np.load(path,allow_pickle=False) as bank:
                seen.update(bank["sha"].tolist())
    if (
        len(known)!=4224 or len(seen)!=1536 or known&seen
        or hashlib.sha256("".join(sorted(seen)).encode()).hexdigest()!=previous["sources"]
    ):
        raise ValueError("previous cohort")
    return known|seen


def roster(home,work,prior):
    seen=set()
    failure=Counter()
    labels=[]
    actors=[]
    wav=[]
    video=[]
    counts=[]
    for n in c.GROUPS["final"]:
        count=0
        for i,group in enumerate(selected(home,n)):
            p=work/f"speaker{n:02d}"/f"batch{i:02d}.npz"
            with np.load(p,allow_pickle=False) as d:
                accepted=d["good"]
                if (
                    d["version"].item()!=x.code() or accepted.shape!=(8,)
                    or accepted.dtype!=np.bool_
                    or not np.array_equal(accepted,d["reason"]=="")
                    or d["names"].tolist()!=[Path(e.filename).stem.lower() for e in group]
                    or d["crc"].tolist()!=[e.CRC for e in group]
                ):
                    raise ValueError("candidate")
                failure.update(d["reason"][~accepted].tolist())
                seen.update(d["sha"].tolist())
                wav.append(d["wav"][accepted])
                video.append(d["frames"][accepted])
                k=int(accepted.sum())
                count+=k
                actors.extend([n]*k)
                labels.extend([divmod(i,4)]*k)
        counts.append(count)
    if not min(counts) or len(seen)!=1536 or seen&overlap(home,prior):
        raise ValueError("coverage")
    if not set(failure)<={"clock","too short","sound gap","video gap"}:
        raise ValueError(("review admission",failure))
    arrays=dict(audio=np.concatenate(wav),video=np.concatenate(video),
                actor=np.asarray(actors),labels=np.asarray(labels))
    info=dict(**list_members(home),min=min(counts),max=max(counts),per_speaker=counts,
              admitted=len(labels),omissions=dict(failure),overlap=0,
              sources=hashlib.sha256("".join(sorted(seen)).encode()).hexdigest(),
              arrays={k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in arrays.items()})
    return arrays,info


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("home",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("prior",type=Path)
    p.add_argument("start",type=int)
    p.add_argument("step",type=int)
    a=p.parse_args()
    os.umask(0o077)
    if a.step>0:
        run(a.home,a.work,a.start,a.step)
    elif a.start==0:
        print(json.dumps(list_members(a.home)))
    else:
        _,info=roster(a.home,a.work,a.prior)
        print(json.dumps(info))
