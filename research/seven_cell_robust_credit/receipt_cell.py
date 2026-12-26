"""A bounded read cell. Only the preceding validated replies can supply exact features."""
import json
from pathlib import Path
import struct
import sys

from joint_read_build import HIGH, load
from receipt_views import CUTS, NONE, RECORD
from share_core import HERE, W, digest, encode, require

ARMS=("latest","level","motion","direct","boost","extra","coarse")
PROJECTED=("level","motion","boost","extra","coarse")
PROPOSALS={"direct":"motion","coarse":"level"}
TRAIN="4947b24a5e20399bdf82ad41ca8e3b87c3c3720465c913704250ad42cbb6da76"


def open_table(root,arm):
    meta=HERE/"receipt_train.json"
    require(digest(meta)==TRAIN and arm in ARMS,"A or method")
    a=json.loads(meta.read_bytes())
    require(digest(root/"config.json")==a["config"],"training summaries")
    config=json.loads((root/"config.json").read_bytes())
    if arm=="latest":
        return config,None
    name=PROPOSALS.get(arm,arm)
    file=root/(name+".bin")
    require(digest(file)==a["models"][name]["sha256"],"training table")
    return config,struct.unpack("<7889I",file.read_bytes())


def validate(stamp,action,frames):
    require(len(frames) in (1,2),"charges")
    for i,frame in enumerate(frames):
        part,key,x=RECORD.unpack(bytes.fromhex(frame))
        side=action^i
        require(part==(b"PMR1" if side else b"PMR0") and key==stamp,"key")
        if x != NONE:
            require(i+1==len(frames) and int(x>=75000)==side,"wrong side or redundant second read")
            return x
    require(len(frames)==2,"incomplete")
    return None


def live(arm,root,lib):
    config,table=open_table(root,arm)
    guard=load(lib) if arm in PROJECTED else None
    source=sys.stdin.buffer
    previous=None
    expected=0
    stopped=False
    memory=[]
    for line in source:
        city,stamp,k=json.loads(line)
        require(k in range(7),"bin")
        day=(city,stamp//100)
        if day!=previous:
            require(previous is None or (day>previous and (expected==19 or stopped)),"window")
            reads,loss=1,W*W//8
            memory=[]
            expected=9
            stopped=False
        previous=day
        require(not stopped and 9<=expected<19 and stamp%100==expected,"order")
        b=config["rates"][k]
        idx=-1
        if expected==9 or arm=="latest" or k==6:
            raw=b
        else:
            if arm=="coarse":
                u=config["median"][k]
                v=0
            else:
                require(memory and sum(memory[-1]>=a for a in CUTS)==k,"observed value")
                u=min(memory[-1]//1000,160)
                v=0 if len(memory)<2 else max(-24,min(24,u-min(160,memory[-2]//1000)))
            idx=min(160,u)*49+v+24
            raw=table[idx]
        p=guard(b,raw,reads,loss) if guard else raw
        require(0<=p<=W,"action")
        sys.stdout.buffer.write(encode([city,stamp,idx,raw,p]))
        sys.stdout.buffer.flush()
        frames=json.loads(source.readline())
        x=validate(stamp,int(p>=HIGH),frames)
        expected+=1
        stopped=x is None
        if not stopped:
            y=int(x>=75000)
            if guard:
                reads+=int(y!=int(b>=HIGH))-int(y!=int(p>=HIGH))
                loss+=(W*y-b)**2-(W*y-p)**2
                require(min(reads,loss)>=0,"budget")
            if arm not in ("latest","coarse"):
                memory=(memory+[x])[-2:]
    require(previous is not None and (expected==19 or stopped),"terminal")


if __name__=="__main__":
    live(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
