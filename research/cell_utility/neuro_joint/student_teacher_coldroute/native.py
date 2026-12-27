"""Batch prediction digest. No matching step is needed to make commitments."""
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from struct import pack
import subprocess
import sys
import json
import zlib
import numpy as np

from .routes import HERE,OLD,SIZES,valid
from ..student_teacher_crossstream.audit import source,positions,TEACHERS


def inventory(repo):
    data,groups=source(repo)
    table=[positions(data[t]) for t in TEACHERS]
    archive={}
    for name,blocks in groups.items():
        result=[]
        unit=0
        for ids,_ in blocks:
            group=[]
            for uid in ids:
                for t,index in enumerate(table):
                    for (h,_),y in index["service_lookup",uid]:
                        group.append((h,t,unit,int(y>=2)))
                    unit+=1
            result.append(group)
        archive[name]=result
    return archive


def executable(target):
    subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                    str(HERE/"predict.cc"),"-o",str(target)],check=True)


def native(binary,history):
    message=bytearray(pack("<H",len(history)))
    for rows in history:
        message+=pack("<H",len(rows))
        for h,t,_,y in rows:
            message+=pack("<HHH",t,h,y)
    result=subprocess.run([str(binary)],input=message,stdout=subprocess.PIPE,check=True)
    n=sum(map(len,history))
    dtype=np.dtype([("fees","<u4",16),("mask","<u2",n)])
    cases=np.frombuffer(result.stdout,dtype=dtype)
    valid(len(cases)==454 and int(cases["mask"].max())<1<<12)
    return sha256(result.stdout).hexdigest(),cases


def compare_old(history,cases,record):
    valid(record["families"]==list(map(len,history)))
    valid(zlib.decompress(b64decode(record["meters"],validate=True))==cases["fees"].tobytes())
    prefix=sha256()
    lanes=[[],[],[]]
    frames=[]
    for rows in history:
        choices=None
        if min(map(len,lanes))>=24:
            choices=[]
            for t,lane in enumerate(lanes):
                options=[b""]
                for k in range(1,13):
                    options.append(b"".join(lane[len(lane)*(2*j+1)//(2*k)] for j in range(k)))
                choices.append(options)
        frames.append(choices)
        block=sha256()
        for h,t,_,yes in rows:
            sid=t*16384+len(lanes[t])
            block.update(pack("<HH",sid,h))
            lanes[t].append(pack("<HBH",sid,yes,h))
        prefix.update(block.digest())
    for q,marks in zip(SIZES,cases["mask"],strict=True):
        offset=0
        for menu,n in zip(frames,record["families"],strict=True):
            option=b"\0" if menu is None else bytes([sum(q)])+b"".join(
                menu[j][k] for j,k in enumerate(q))
            prefix.update(bytes(q)+option+marks[offset:offset+n].tobytes())
            offset+=n
    valid(prefix.hexdigest()==record["actions"])
    return prefix.hexdigest()


def scored(history,cases):
    # Matching is a second operation, performed only after the digest is fixed.
    events=np.asarray([event for rows in history for event in rows],dtype=np.int64)
    split=np.r_[0,np.flatnonzero(np.diff(events[:,2]))+1]
    valid(len(split)==len(set(events[:,2])))
    reward=(5*events[:,3]-1).astype(np.int16)
    result=[]
    for k in range(12):
        active=((cases["mask"]>>k)&1).astype(np.int16)
        net=np.add.reduceat(active*reward,split,axis=1,dtype=np.int32)
        value=net.sum(axis=1)
        count=active.sum(axis=1)
        hits=(value+count)//5
        result.append(np.column_stack([value,(net<0).sum(axis=1),count,hits]))
    return np.stack(result,axis=1).astype("<i4")


def previous(repo,binary):
    executable(binary)
    locks=json.loads((OLD/"actions.json").read_bytes())["conditions"]
    labels=json.loads((OLD/"scores.json").read_bytes())["conditions"]
    for name,blocks in inventory(repo).items():
        for d,rows in (("forward",blocks),("reverse",blocks[::-1])):
            tag=name+"/"+d
            digest,cases=native(binary,rows)
            old=compare_old(rows,cases,locks[tag])
            actual=sha256(scored(rows,cases).tobytes()).hexdigest()
            valid(actual==labels[tag][0])
            yield tag,digest,old,actual


if __name__=="__main__":
    print(json.dumps(list(previous(Path(sys.argv[1]),Path(sys.argv[2]))),sort_keys=True))
