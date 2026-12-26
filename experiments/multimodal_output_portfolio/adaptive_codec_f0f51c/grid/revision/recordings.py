"""Prospective, source-disjoint recordings from the same twelve test speakers."""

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
import resume_range
import roster_grid as rg

PLAN=Path(__file__).resolve().with_name("PLAN_ZH.md")
FIRST=rg.HERE/"sources_v1.json"


def selected(home,n):
    records=c.members(home,n)
    past={e.filename for group in c.selected(home,n) for e in group}
    if len(past)!=128 or n not in c.GROUPS["final"]:
        raise ValueError("earlier sample")
    new=[]
    for a,k in itertools.product("blps","bgrw"):
        keys=sorted(t for t in records if t.startswith(a+k))
        starts=[i for i in range(len(keys)-7)
                if not any(records[s].filename in past for s in keys[i:i+8])]
        if not starts:
            raise ValueError("no nonoverlapping block")
        token=f"GRID-RECHECK-F0F51C/{n}/{a}{k}".encode("ascii")
        i=starts[int.from_bytes(hashlib.sha256(token).digest(),"big")%len(starts)]
        new.append([records[s] for s in keys[i:i+8]])
    return new


def version():
    return {
        "plan":rg.sha(PLAN),"choice":rg.sha(Path(__file__)),
        "original":rg.sha(FIRST),"decoder":x.code(),
    }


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


def overlap(home):
    known=set()
    previous=json.loads(FIRST.read_text())["split"]
    for stage,who in c.GROUPS.items():
        seen=set()
        for n in who:
            for i in range(16):
                path=home/"standardized"/f"speaker{n:02d}"/f"batch{i:02d}.npz"
                with np.load(path,allow_pickle=False) as z:
                    seen.update(z["sha"].tolist())
        if (
            known&seen or len(seen)!=len(who)*128
            or hashlib.sha256("".join(sorted(seen)).encode()).hexdigest()!=previous[stage]["sources"]
        ):
            raise ValueError("changed old roster")
        known.update(seen)
    return known


def roster(home,work):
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
    if not min(counts) or len(seen)!=1536 or seen&overlap(home):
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
    p.add_argument("start",type=int)
    p.add_argument("step",type=int)
    a=p.parse_args()
    os.umask(0o077)
    if a.step>0:
        run(**vars(a))
    elif a.start==0:
        print(json.dumps(list_members(a.home)))
    else:
        _,info=roster(a.home,a.work)
        print(json.dumps(info))
