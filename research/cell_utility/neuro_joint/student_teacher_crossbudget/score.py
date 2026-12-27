"""Open only a digest-locked action tape. Ledger for every fixed allocation, including withdrawals."""
from hashlib import sha256
from math import lcm
from fractions import Fraction as F
from pathlib import Path
from base64 import b64encode,b64decode
import zlib
import gzip
import gc
import resource
import json
import sys
import numpy as np
from .replay import (BUDGETS,SIZE,WIDTH,HERE,LEGACY,PARTS,MODES,RANK,INTENTS,TEACHERS,
                     require,hash_file,key,name,clock)
from ..student_teacher_crossstream.audit import source,positions

ORIGINS=np.array([sum(k>0 for k in key(i)[2]) for i in range(SIZE)],dtype=np.int8)
NAMES=[name(i) for i in range(SIZE)]
MINOR=np.flatnonzero(ORIGINS<3)
GROUP=np.flatnonzero(ORIGINS==3)
ORDER=[key(i) for i in range(SIZE)]
FULL=np.array([i for i,z in enumerate(ORDER) if sum(z[2])==24])
require((len(MINOR),len(GROUP),len(FULL))==(10800,24288,3900))


def bundle(arrays):
    matrix=np.asarray(arrays,dtype="<i4")
    require(matrix.shape==(2,SIZE))
    raw=matrix.tobytes(order="C")
    return dict(digest=sha256(raw).hexdigest(),data=b64encode(zlib.compress(raw,6)).decode())


def rebuild(tag):
    raw=zlib.decompress(b64decode(tag["data"],validate=True))
    require(tag["digest"]==sha256(raw).hexdigest())
    return np.frombuffer(raw,dtype="<i4").reshape(2,SIZE).astype(np.int64)


class Tally:
    def __init__(self):
        self.raw=np.zeros(SIZE,dtype=np.int64)
        self.bad=np.zeros(SIZE,dtype=np.int64)
        self.den=1
        self.macro=np.zeros(SIZE,dtype=object)
        self.units=0

    def append(self,n,delta):
        self.raw+=delta
        self.bad+=delta<0
        shared=lcm(n,self.den)
        if shared!=self.den:
            self.macro*=shared//self.den
        self.den=shared
        self.macro+=delta.astype(object)*(shared//n)
        self.units+=1

    def pay(self):
        return self.macro,self.den*self.units


def winners(row):
    outcome={}
    macro,scale=row.pay()
    for tag,table,den in (("raw",row.raw,1),("macro",macro,scale)):
        def best(mask):
            ids=np.flatnonzero(mask)
            if not len(ids):
                return None
            index=ids[np.argmax(table[ids])]
            return dict(tag=NAMES[index],value=str(F(int(table[index]),den)),loss=int(row.bad[index]))
        low=max(0,table[MINOR].max())
        wins=(ORIGINS==3)&(table>low)
        outcome[tag]=dict(single=best(ORIGINS==1),dual=best(ORIGINS==2),triple=best(ORIGINS==3),
                 strict=int(wins.sum()),clean=best((ORIGINS==3)&(row.bad==0)),passed=int((wins&(row.bad==0)).sum()))
    outcome["units"]=row.units
    return outcome


def read_labels(raw,digest,labels):
    n=len(labels)
    payload=raw.read(n*2*WIDTH)
    require(len(payload)==n*2*WIDTH)
    digest.update(payload)
    packed=np.frombuffer(payload,dtype=np.uint8).reshape(n,2,6,WIDTH//6)
    pos=np.asarray(labels)>=2
    delta=np.empty((2,6,len(BUDGETS)*2),dtype=np.int32)
    begin=0
    for total in range(1,25):
        # Only expand this total budget. The six independent arm/key blocks
        # share the same 2*2924-bit layout, padded at neither boundary.
        end=begin+(total+1)*(total+2)
        slab=packed[:,:,:,begin//8:(end+7)//8]
        decisions=np.unpackbits(slab,axis=3,bitorder="little")[:,:,:,begin%8:begin%8+end-begin]
        delta[:,:,begin:end]=decisions[pos].sum(axis=0,dtype=np.int32)*5-decisions.sum(axis=0,dtype=np.int32)
        begin=end
    require(begin==len(BUDGETS)*2)
    return delta.reshape(2,SIZE)


def score(repo,path,by_family):
    approved=json.loads((HERE/"actions.json").read_bytes())
    for file,digest in approved["files"].items():
        require(hash_file(HERE/file)==digest)
    require(hash_file(LEGACY/"actions.json")==approved["source"])
    old=json.loads((LEGACY/"ledger.json").read_bytes())["ledger"]
    # Verify in a separate pass before any matching.
    with gzip.open(path,"rb") as f:
        check=sha256()
        for buf in iter(lambda:f.read(1<<20),b""):
            check.update(buf)
        require(check.hexdigest()==approved["digest"] and f.tell()==approved["records"])
    origin,ordered=source(repo)
    logs=[positions(origin[t]) for t in TEACHERS]
    del origin
    gc.collect()
    receipts={}
    summary={}
    gross=sha256()
    trace=sha256()
    with gzip.open(path,"rb") as stream, gzip.open(by_family,"xb",compresslevel=1) as detail:
        require(stream.read(4)==b"CBU1")
        trace.update(b"CBU1")
        for mode in MODES:
            for order in RANK:
                joint=[Tally(),Tally()]
                for domain in INTENTS:
                    current=[Tally(),Tally()]
                    for keys,_ in ordered[domain][::1 if order=="forward" else -1]:
                        flags=stream.read(1)
                        require(flags in (b"\0",b"\1",b"\3"))
                        trace.update(flags)
                        raw=np.zeros((2,SIZE),dtype=np.int64)
                        for uid in keys:
                            for index in range(3):
                                answers=[y for point,y in logs[index][mode,uid]]
                                delta=read_labels(stream,trace,answers)
                                raw+=delta
                                for j in (0,1):
                                    require(flags[0]>>j&1 or not delta[j].any())
                                    current[j].append(len(answers),delta[j])
                                    joint[j].append(len(answers),delta[j])
                        require(np.abs(raw).max()<2**31)
                        block=raw.astype("<i4").tobytes()
                        gross.update(block)
                        detail.write(block)
                    for j,part in enumerate(PARTS):
                        key=mode+"/"+order+"/"+part+"/"+domain
                        row=current[j]
                        require(old[key]["raw"]==row.raw[FULL].tolist() and old[key]["loss"]==row.bad[FULL].tolist())
                        macro,scale=row.pay()
                        require(scale==old[key]["scale"])
                        require(old[key]["macro_sha256"]==sha256(json.dumps(macro[FULL].tolist()).encode()).hexdigest())
                        receipts[key]=bundle([row.raw,row.bad])
                        summary[key]=winners(row)
                        require(np.array_equal(rebuild(receipts[key]),np.stack((row.raw,row.bad))))
                for j,part in enumerate(PARTS):
                    summary[mode+"/"+order+"/"+part+"/all"]=winners(joint[j])
        require(not stream.read(1) and trace.hexdigest()==approved["digest"])
    return (dict(groups=summary,receipts=sorted(receipts),family_digest=gross.hexdigest(),
                 files={f:hash_file(HERE/f) for f in ("actions.json","score.py","test_score.py")}),
            dict(order=["arm","feature","quota","gate"],shape=[2,SIZE],columns=["raw","loss"],
                 codec="base64(zlib(i32 little-endian C-order))",groups=receipts))


if __name__=="__main__":
    require(len(sys.argv)==6)
    start=clock()
    overview,ledger=score(*map(Path,sys.argv[3:]))
    with Path(sys.argv[2]).open("x") as f:
        print(json.dumps(ledger,sort_keys=True,separators=(",",":")),file=f)
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(ns=[u-v for u,v in zip(clock(),start)],peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),file=f)
    print(json.dumps(overview,sort_keys=True,indent=2))
