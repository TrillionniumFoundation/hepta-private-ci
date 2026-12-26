"""Validate every paid symbol pair under the native implementation and replay old histories only."""
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from . import device as d
from . import price as audit
from ..student_teacher_survey import replay as prior

HERE,t,check,np=d.HERE,d.t,d.check,d.np
FILES=("PLAN.md","device.py","test_device.py","receiver.cc","replay.py","test_replay.py","fit.json",
       "price.json","power.json","../student_teacher_survey/replay.py","../student_teacher_survey/receiver.cc",
       "../student_teacher_survey/device.py","../student_teacher_survey/results.json",
       "../student_teacher_duo/selection.json","../student_teacher_likelihood/device.cc")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def edges(payload,scores):
    check(type(payload)==bytes and len(payload)==142)
    x=struct.unpack("<7H64h",payload)
    check(list(x[7:])==scores and x[0]==0 and x[6]==2139 and sorted(x[:7])==list(x[:7]))
    return [v-1070 for v in x[:7]]


def classify(words,edges):
    return {key:bisect_left(edges,key-1070) for key in words}


def index_pair(j,k,states,scores):
    return scores[8*states[j]+states[k]]


def scan(dll,packet,registry,signals,states,scores,controls):
    # All 2059 x 2059 reachable steps, blocked into legal histories. The last
    # block repeats its final pair. Padding is tracked and excluded from counts.
    params=4096,4096,0
    blob=registry[params]
    thresholds=controls["records"]["4096"]["application"]["4096"]["0"]["cuts"]
    keys=np.asarray(sorted(signals))
    pairs=np.array([signals[k] for k in keys],np.uint16)
    classes=np.asarray([states[k] for k in keys])
    matrix=np.asarray(scores,np.int64).reshape(8,8)
    total=len(keys)**2
    n=params[0]
    digest=sha256()
    for start in range(0,total,n):
        i,j=np.divmod(np.minimum(np.arange(start,start+n),total-1),len(keys))
        idx=np.column_stack((i,j)).reshape(-1)
        fields=d.old.observation(pairs[idx,0],pairs[idx,1])
        value=int(matrix[classes[i],classes[j]].sum())
        result=d.old.recommend(dll,packet,registry,params,blob,fields,0,True)
        check(result==(prior.lookup(value,thresholds),value))
        digest.update(value.to_bytes(8,"little",signed=True))
    return dict(total=total,pad=(-total)%n,blocks=(total+n-1)//n,checksum=digest.hexdigest())


def corners(dll,packet,all_tables,signals,states,scores,book):
    mapping={}
    for k,v in states.items():
        mapping.setdefault(v,signals[k])
    check(len(mapping)==8)
    maximum=scores.index(max(scores))
    minimum=scores.index(min(scores))
    def pair(j):
        x,y=divmod(j,8)
        return [mapping[x],mapping[y]]
    large,small=pair(maximum),pair(minimum)
    cells=0
    timed={}
    out={}
    for size,registry in all_tables.items():
        counters=Counter()
        for key,blob in registry.items():
            n,k,shift=key
            thresholds=book[size]["records"][str(n)]["application"][str(k)][str(shift)]["cuts"]
            if key==(16,64,0):
                for j in range(64):
                    ranks,tags=zip(*(pair(j)*16),strict=True)
                    fields=d.old.observation(ranks,tags)
                    _,value=d.old.apply(dll,packet,blob,fields,k,shift)
                    check(value==16*scores[j])
                    cells+=1
            for j in prior.possible(n,min(scores),max(scores),thresholds):
                ranks,tags=zip(*(large*j+small*(n-j)),strict=True)
                fields=d.old.observation(ranks,tags)
                got=d.old.recommend(dll,packet,registry,key,blob,fields,shift,True)
                check(got==(prior.lookup(j*max(scores)+(n-j)*min(scores),thresholds),j*max(scores)+(n-j)*min(scores)))
                counters[got[0]]+=1
                if j==n and k==16384 and shift==0 and size=="166":
                    trials=[]
                    for _ in range(9):
                        start=t.start()
                        for _ in range(8):
                            check(got==d.old.recommend(dll,packet,registry,key,blob,fields,0,True))
                        trials.append(t.elapsed(start))
                    timed[n]=trials
        out[size]=dict(counters)
    return dict(sets=out,pure=cells),timed


def archive(dll,packet,registry,ranks,tags,seen,states,scores,control):
    # Reuse exactly the disclosed adjacent windows of the historical survey.
    output={}
    length=len(ranks)//64
    check(length==104 and ranks.shape==tags.shape==(6656,48))
    for n in (16,64):
        cfg=registry[n,4096,0]
        cuts=control["records"][str(n)]["application"]["4096"]["0"]["cuts"]
        count=Counter()
        totals=[]
        for j in range(length+1-n):
            rows=((np.arange(j,j+n)*64)[:,None]+[31,32]).reshape(-1)
            x=[seen[int(u),int(v)] for u,v in zip(ranks[rows,0],tags[rows,0],strict=True)]
            tally=sum(index_pair(a,b,states,scores) for a,b in zip(x[::2],x[1::2],strict=True))
            expected=prior.lookup(tally,cuts)
            for endpoint in range(48):
                fields=d.old.observation(ranks[rows,endpoint],tags[rows,endpoint])
                got=d.old.recommend(dll,packet,registry,(n,4096,0),cfg,fields,0,True)
                check(got==(expected,tally))
            count[expected]+=1
            totals.append(tally)
        output[n]=dict(low=min(totals),high=max(totals),recommendations=dict(count),replicas=48)
    return output


def run(packet,raw):
    now=t.start()
    files=identity()
    read=audit.read
    check(sha256(packet).hexdigest()==read("../student_teacher_duo/selection")["packet"]["digest"])
    profile=read("fit")
    price=read("price")
    check(price["files"]["fit.json"]==files["fit.json"] and price["files"]["power.json"]==files["power.json"])
    controls=price["options"]
    payload=bytes.fromhex(profile["packet"])
    tables={key:d.roster(record,payload) for key,record in controls.items()}
    check(set(tables)=={"0","166","304"})
    before=prior.old.r.prior.archive.t.a.TRAIN
    ranks,tags,_,_=prior.old.r.group.visible(raw)
    scores=profile["score"]
    with d.compiled() as (dll,meta):
        reverse,keys=prior.reverse(dll,packet)
        states=classify(keys,edges(payload,scores))
        examples,timing=corners(dll,packet,tables,keys,states,scores,controls)
        full=scan(dll,packet,tables["166"],keys,states,scores,controls["166"])
        old=archive(dll,packet,tables["166"],ranks[before:],tags[before:],reverse,states,scores,controls["166"])
    check(files==identity())
    return dict(files=files,compiler=meta,corners=examples,pairs=full,exposed=old),dict(
        total=t.elapsed(now),timed=timing,batch=8)


if __name__=="__main__":
    result,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
