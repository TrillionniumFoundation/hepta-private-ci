"""Construct observable partitions from previously completed families only."""
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from hashlib import sha256
from base64 import b64encode
from itertools import product
import json
import resource
import sys
import zlib
import numpy as np

from ..student_teacher_crossstream.audit import TEACHERS, source, positions
from ..student_teacher_crossbudget.score import ORDER, rebuild
from ..student_teacher_crossbudget.replay import charges
from .margin import need, solve

HERE=Path(__file__).resolve().parent
BUDGET=HERE.parent/"student_teacher_crossbudget"
SHARE=HERE.parent/"student_teacher_crossshare"
DIRECTIONS=("forward","reverse")
INTENT="service_issue"
MODE="service_lookup"
SLOTS=12
USERS=87
QUOTAS=sorted([q for q in product(range(SLOTS+1),repeat=3) if sum(q)<=SLOTS],
              key=lambda q:(sum(q),q))


def project(repo):
    archive,groups=source(repo)
    seen=[positions(archive[t]) for t in TEACHERS]
    blocks=groups[INTENT]
    index={uid:i for i,uid in enumerate(sorted(uid for ids,_ in blocks for uid in ids))}
    need(len(blocks)==21 and len(index)==29)
    rows=[]
    book={}
    for d,name in enumerate(DIRECTIONS):
        streams=[[] for _ in TEACHERS]
        activated=starts=events=0
        for ids,_ in blocks[::1-2*d]:
            active=min(map(len,streams))>=24
            if active:
                activated+=1
                votes={}
                for t,history in enumerate(streams):
                    for k in range(1,SLOTS+1):
                        for j in range(k):
                            pos=(2*j+1)*len(history)//(2*k)
                            h,positive=history[pos]
                            if h not in votes:
                                votes[h]=np.zeros((3,SLOTS+1,2),dtype=np.int64)
                            votes[h][t,k,int(not positive)]+=1
                blank=np.zeros((3,SLOTS+1,2),dtype=np.int64)
            fresh=[[] for _ in TEACHERS]
            for uid in ids:
                for t,items in enumerate(seen):
                    for (h,_),y in items[MODE,uid]:
                        events+=1
                        fresh[t].append((h,y>=2))
                        if active:
                            rows.append((h,votes.get(h,blank),d*USERS+3*index[uid]+t,4 if y>=2 else -1))
                            starts+=1
            for stream,add in zip(streams,fresh):
                stream.extend(add)
        book[name]=[len(blocks),activated,events,starts]
    h,bank,unit,values=map(np.asarray,zip(*rows))
    need(h.min()>=0 and h.max()<1440)
    return (h,bank,unit,values),book


def past():
    position={key:i for i,key in enumerate(ORDER)}
    ledger=json.loads((BUDGET/"ledger.json").read_bytes())["groups"]
    fixed=json.loads((SHARE/"actions.json").read_bytes())["entries"]
    for name in DIRECTIONS:
        raw,loss=rebuild(ledger[f"{MODE}/{name}/prior/{INTENT}"])
        cost=charges(fixed[f"{MODE}/{name}/{INTENT}"],"prior")
        yield position,raw,loss,cost


def to_blocks(keys,unit,values):
    unique,rev=np.unique(keys,return_inverse=True)
    a=np.zeros((2*USERS,len(unique)),dtype=np.int64)
    np.add.at(a,(unit,rev),values)
    return a.reshape(2,USERS,-1)


def baseline(unit,values,totals,quota,refs,book):
    positive,negative=totals.T
    result={}
    for gate,actions in (("pure",(positive>0)&(negative==0)),("price",4*positive>negative)):
        incomes=np.zeros(USERS*2,dtype=np.int64)
        np.add.at(incomes,unit,values*actions)
        pairs=[]
        for name,(position,raw,loss,cost),earned in zip(DIRECTIONS,refs,incomes.reshape(2,-1)):
            index=position["full","H",quota,gate]
            payoff,bad=int(earned.sum()),int((earned<0).sum())
            need((payoff,bad)==(raw[index],loss[index]))
            blocks,active,*_=book[name]
            labels=active*sum(quota)
            need(cost[index,:4].tolist()==[labels,blocks+1+5*labels,0,0])
            pairs.append([payoff,bad])
        result[gate]=pairs
    return result


def prove(a):
    answers=[]
    for g in (a[:1],a[1:],a):
        for protect in (False,True):
            answers.append(solve(g,protect))
    return [a.shape[2],answers]


def measure(repo):
    (h,bank,unit,values),book=project(repo)
    refs=list(past())
    h=h.astype(np.int64)
    output=[]
    for q in QUOTAS:
        if not sum(q):
            output.append([list(q),None,prove(to_blocks(h,unit,values)),None])
            continue
        visible=np.column_stack([bank[:,t,k,:] for t,k in enumerate(q)])
        together=visible.reshape(len(h),3,2).sum(axis=1)
        record=baseline(unit,values,together,q,refs,book)
        proofs=[]
        for fields in (together,visible):
            key=h
            for count in fields.T:
                need(0<=count.min() and count.max()<=SLOTS)
                key=key*13+count
            proofs.append(prove(to_blocks(key,unit,values)))
        output.append([list(q),record,*proofs])
    return book,output


def freeze(data):
    return json.dumps(data,sort_keys=True,separators=(",",":")).encode()


def main(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    book,proofs=measure(repo)
    payload=freeze(proofs)
    bundle={"solver":"vote-v1","events":book,"sha256":sha256(payload).hexdigest(),
            "proofs":b64encode(zlib.compress(payload,9)).decode()}
    with (out/"certificate.json").open("xb") as f:
        f.write(freeze(bundle)+b"\n")
    timing={"wall_ns":perf_counter_ns()-start,"cpu_ns":process_time_ns()-cpu,
            "peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    with (out/"runtime.json").open("xb") as f:
        f.write(freeze(timing)+b"\n")
    print(timing,book,bundle["sha256"])
    print("intervals",sum(p[0]!=p[1] for row in proofs for level in row[2:] if level for p in level[1]))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
