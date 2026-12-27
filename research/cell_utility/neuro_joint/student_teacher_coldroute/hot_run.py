"""Deploy immutable gates once per projected test order and bind their responses."""
from hashlib import sha256
from pathlib import Path
from struct import pack
from time import process_time_ns,perf_counter_ns
import json
import sys

from .adjacent import originals
from .bridge import prepare
from .hot_receiver import LABELS,Receiver
from .hot_train import models,packet,pins,save,TESTED
from .native import inventory
from .routes import HERE,CASES,valid


def projection(domain,n,train):
    allowed=set(range(1-train,n,2))
    seen=set()
    kept=[]
    for order in originals(domain,n):
        key=tuple(j for j in order if j in allowed)
        valid(set(key)==allowed)
        if key not in seen:
            kept.append(key)
            seen.update((key,key[::-1]))
    return kept


def deploy(stream,mask,tables,stamp,judge=None):
    machine=Receiver(mask,tables)
    # Each independent replay resets receiver and sender. Cold replay through the
    # j-th group uses each earlier packet once. Its prefix sum is exact.
    reads=traffic=keys=0
    reread=replayed=key_sum=0
    proposed=0
    sent=[0]*len(LABELS)
    stamp.update(pack("<H",len(stream)))
    for i,(bank,current,_) in enumerate(stream):
        data=packet(mask,bank)
        machine.accept(data)
        stamp.update(pack("<H",len(current))+data+current)
        reads+=data[0]
        traffic+=len(data)
        keys+=len(current)//2
        reread+=reads
        replayed+=traffic+1
        key_sum+=keys
        for j in range(0,len(current),2):
            action=machine.query(current[j:j+2])
            stamp.update(action.to_bytes(5,"little"))
            if action:
                valid(action&2 and not action&1)
                proposed+=1
                if judge is not None:
                    judge(i,j//2,action)
                while action:
                    b=action&-action
                    sent[b.bit_length()-1]+=1
                    action-=b
        machine.finish()
    valid(sent[1]==proposed and not sent[0])
    return [reads,traffic+1,keys,reread,replayed,key_sum,*sent]


def install(data,case,p,m,tables,indices,consume=None):
    stamp=sha256()
    totals=[0]*(6+len(LABELS))
    for j,ids in enumerate(indices):
        groups=[data[r] for r in ids]
        stamp.update(bytes(ids))
        callback=None if consume is None else consume(j,groups)
        values=deploy(prepare(groups),m,tables,stamp,callback)
        totals=[a+b for a,b in zip(totals,values,strict=True)]
    return dict(orders=len(indices),excluded=64-len(indices),groups=len(data[1-p::2]),
                actions=stamp.hexdigest(),traffic=totals[:6],alerts=totals[6:])


def frozen():
    raw=(HERE/"hot_train.json").read_bytes()
    old=json.loads(raw)
    valid(old["files"]==pins() and old["labels"]==list(LABELS))
    return sha256(raw).hexdigest(),old["cases"]


def run(repo):
    prior,proof=frozen()
    archive=inventory(repo)
    tasks={c:{} for c in TESTED}
    for case in TESTED:
        domain=CASES[case][0]
        data=archive[domain]
        for p,m,tables,info in models(data):
            key=f"{p}.{m}"
            valid(info==proof[case][key])
            indices=projection(domain,len(data),p)
            tasks[case][key]=install(data,case,p,m,tables,indices)
        print(case,flush=True)
    return dict(source=prior,traffic=["reads","packets","queries","cold_reads","cold_packets",
                                      "cold_queries"],cases=tasks)


if __name__=="__main__":
    wall,cpu=perf_counter_ns(),process_time_ns()
    save(Path(sys.argv[2]),"hot_actions",run(Path(sys.argv[1])),wall,cpu)
