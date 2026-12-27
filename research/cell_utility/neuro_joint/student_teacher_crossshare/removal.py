"""Hold positions fixed, remove sources, and delete evaluation families without retraining."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from math import factorial,lcm
from pathlib import Path
import json
import sys
import numpy as np

from .score import KEYS,COUNT,SIZE,encode,fee_grid,LEVELS,MODES,HERE,RANK,INTENTS,PARTS,TEACHERS
from .replay import clock,require,hash_file
from ..student_teacher_crossstream.audit import source,positions

FIXED={
    "mobile_data_issue":(("full","H",(1,3,20),"pure"),[F(0)]*4),
    "mms_issue":(("demand","H",(7,10,7),"pure"),[F(602,117301),F(5,22888),F(0),F(0)])
}


def subset_actions(lanes,limit,method,events,ready):
    # For a fixed quota a lane can support, veto, or be absent on a given key.
    columns=np.zeros((len(events),3),dtype=np.int8)
    if ready:
        for t,(lane,k) in enumerate(zip(lanes,limit)):
            if method=="full":
                votes=defaultdict(set)
                for j in range(k):
                    key,y=lane[(2*j+1)*len(lane)//(2*k)]
                    votes[key].add(int(y>=2))
                candidate={x:1 if q=={1} else -1 for x,q in votes.items()}
            else:
                require(method=="demand")
                latest={key:(1 if outcome>=2 else -1) for key,outcome in lane}
                candidate={}
            for n,key in enumerate(events):
                if method=="demand" and len(candidate)<k and key in latest:
                    candidate.setdefault(key,latest[key])
                columns[n,t]=candidate.get(key,0)
    answers=[]
    for mask in range(8):
        active=np.asarray([bool(mask&(1<<t)) for t in range(3)])
        signals=columns[:,active]
        answers.append(np.any(signals==1,axis=1)&np.all(signals>=0,axis=1))
    return np.stack(answers,axis=1)


def terms(prices):
    den=lcm(*(q.denominator for q in prices))
    integers=np.asarray([int(x*den) for x in prices],dtype=np.int64)
    return den,integers


def bills(config,charge,blocks):
    arm,_,lengths,_=config
    line=np.asarray(charge)[int(arm=="demand"),0]
    report=np.zeros((8,4),dtype=np.int64)
    for subset in range(1,8):
        for t,k in enumerate(lengths):
            if (1<<t)&subset:
                report[subset]+=line[t,k,:4]
        if arm=="full":
            report[subset,1]+=blocks+1
    return report


def distribution(actions,y,meta,level):
    counts=defaultdict(lambda:np.zeros(8,dtype=np.int64))
    for row,value,desc in zip(actions,y,meta,strict=True):
        counts[desc[level]]+=row*(4 if value>=2 else -1)
    arr=np.stack(list(counts.values()))
    return dict(groups=len(counts),wins=(arr>0).sum(axis=0).tolist(),losses=(arr<0).sum(axis=0).tolist(),
                min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())


def shapley(values):
    answer=[]
    for t in range(3):
        total=F(0)
        for base in range(8):
            if (1<<t)&base:
                continue
            k=base.bit_count()
            total+=F(factorial(k)*factorial(2-k),6)*(values[base|(1<<t)]-values[base])
        answer.append(total)
    require(sum(answer)==values[-1]-values[0])
    return list(map(str,answer))


def margins(totals,reference,tariff,subject):
    den,rates=terms(tariff)
    require(max([den,*rates])<10**9 and abs(totals).max()<100000 and abs(reference).max()<100000000)
    fee=reference[:,:4]@rates
    smaller=np.flatnonzero(COUNT<3)
    require(len(smaller)==864)
    def hit(values):
        pay=values*den-fee
        j=smaller[np.argmax(pay[smaller])]
        return F(int(pay[subject])-max(0,int(pay[j])),den),encode(KEYS[j]) if pay[j]>0 else "silent"
    raw=totals.sum(axis=0)
    all_gap,comparator=hit(raw)
    gaps=[hit(raw-deleted)[0] for deleted in totals]
    return dict(full=str(all_gap),rival=comparator,minimum=str(min(gaps)),maximum=str(max(gaps)),
                strict=sum(x>0 for x in gaps),ties=sum(x==0 for x in gaps),loss=sum(x<0 for x in gaps))


def combine(records,meta,price,load,reference,index):
    y=np.array([e[0] for e in records])
    decisions=np.stack([e[1] for e in records])
    covered=np.array([(y==k)@decisions.astype(np.int64) for k in range(4)])
    gross=4*covered[2:].sum(axis=0)-covered[:2].sum(axis=0)
    net=[F(int(x))-sum(F(int(n))*p for n,p in zip(line,price)) for x,line in zip(gross,load)]
    deleted={}
    for t,name in enumerate(TEACHERS):
        off=7^(1<<t)
        gained=decisions[:,7]&~decisions[:,off]
        lost=decisions[:,off]&~decisions[:,7]
        deleted[name]=dict(added=np.bincount(y[gained],minlength=4).tolist(),
                           removed=np.bincount(y[lost],minlength=4).tolist(),
                           raw=int(gross[7]-gross[off]),net=str(net[7]-net[off]))
    require(np.all(load[-1]==reference[index,:4]) and not decisions[:,0].any())
    return dict(covered=covered.tolist(),gross=gross.tolist(),net=list(map(str,net)),load=load.tolist(),
                gross_shapley=shapley(list(map(int,gross))),net_shapley=shapley(net),
                marginal=deleted,cases=distribution(decisions,y,meta,0),roots=distribution(decisions,y,meta,1),
                families=distribution(decisions,y,meta,2))


def run(repo,tape):
    approved=json.loads((HERE/"actions.json").read_bytes())
    baseline=json.loads((HERE/"ledger.json").read_bytes())["ledger"]
    require(hash_file(tape)==approved["actions"])
    peers,board=source(repo)
    rows=[positions(peers[name]) for name in TEACHERS]
    report={}
    with tape.open("rb") as raw:
        require(raw.read(4)==b"CSH1")
        for mode in MODES:
            for order in RANK:
                for intent in INTENTS:
                    label="/".join((mode,order,intent))
                    old=approved["entries"][label]
                    if intent not in FIXED:
                        raw.seek(old["blocks"]+976*old["events"],1)
                        continue
                    config,prices=FIXED[intent]
                    subject=KEYS.index(config)
                    groups=board[intent][::1 if order=="forward" else -1]
                    seen=[]
                    effects=[[],[]]
                    scores=[[],[]]
                    metadata=[]
                    for g,(keys,sig) in enumerate(groups):
                        flags=raw.read(1)[0]
                        staged=[[],[],[]]
                        observations=[]
                        labels=[]
                        for uid in keys:
                            for t,lane in enumerate(rows):
                                for (h,_),y in lane[mode,uid]:
                                    staged[t].append((h,y))
                                    observations.append(h)
                                    labels.append(y)
                                    metadata.append(((t,uid),uid,g))
                        data=np.frombuffer(raw.read(976*len(labels)),dtype=np.uint8).reshape(-1,2,488)
                        decisions=np.unpackbits(data,axis=2,bitorder="little")[:,:,:SIZE]
                        for i in (0,1):
                            candidates=[[event for s,released in seen if not i or sig.isdisjoint(s)
                                         for event in released[t]] for t in range(3)]
                            ready=min(map(len,candidates))>=24
                            require(ready==bool(flags&(1<<i)))
                            variants=subset_actions(candidates,config[2],config[0],observations,ready)
                            require(np.array_equal(variants[:,-1],decisions[:,i,subject]))
                            effects[i].extend(zip(labels,variants))
                            value=np.where(np.asarray(labels)>=2,4,-1)
                            scores[i].append(value@decisions[:,i].astype(np.int64))
                        seen.append((sig,staged))
                    for i,part in enumerate(PARTS):
                        section="/".join((mode,order,part,intent))
                        all_fees=fee_grid(approved,mode,order,part,intent)
                        sub=bills(config,old["charges"][part],old["blocks"])
                        totals=np.stack(scores[i])
                        require(totals.sum(axis=0).tolist()==baseline[section]["raw"])
                        output=combine(effects[i],metadata,prices,sub,all_fees,subject)
                        output["family_holdout"]=margins(totals,all_fees,prices,subject)
                        output["config"]=encode(config)
                        output["tariff"]=list(map(str,prices))
                        report[section]=output
        require(raw.tell()==approved["size"])
    return dict(files={file:hash_file(HERE/file) for file in ("REMOVAL.md","actions.json","ledger.json",
                 "removal.py","test_removal.py")},cases=report)


if __name__=="__main__":
    require(len(sys.argv)==4)
    start=clock()
    result=run(Path(sys.argv[2]),Path(sys.argv[3]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(ns=[u-v for u,v in zip(clock(),start)])),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
