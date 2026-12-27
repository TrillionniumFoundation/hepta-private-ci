"""Causal read policies. Separate predictor, read-only backend and externally replayed charges."""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
from struct import Struct,pack,iter_unpack
import sys
from tempfile import TemporaryDirectory

from cohort_score import verify,STREAM,TARGETS
from crossing_score import keys
from lag_data import TRAIN,SIZE
from lag_native import Native,NA,MASK,P
from prefix_native import B,Clip
from room_data import check,digest,encode
from site_data import write

PLAN="6090f6eb64a58cab7c14fc935439c25dc49a8ea2"
ARMS=("local","outside","parent","joint","clock","adaptive","local_clock","no_clock",
      "protected","action_only")
FRAME=Struct("<10I10B10B")
N=SIZE-TRAIN-1
SLOTS=112*8


def group(prev,now,i):
    c=keys(prev,now,i,1)[2]
    return c*8+i%24//3


def fit(initial):
    check(len(initial)==TRAIN,"training cut")
    a=[0]*SLOTS
    for i,y in enumerate(initial[1:]):
        if y!=NA:
            k=group(initial[i-1] if i else NA,initial[i],i)
            a[k]+=1+(int(y>=75000)<<16)
    check(all((u>>16)<=(u&65535)<=3108 for u in a),"site clock bound")
    return a


def stage(dest,buf):
    with dest.open("xb") as f:
        f.write(buf)
    check(buf==dest.read_bytes(),"handoff")
    return digest(buf)


def exchange(dest,selected):
    packets={}
    origins={}
    for name,(series,_) in selected.items():
        body=pack("<896I",*fit(series[:TRAIN]))
        origins[name]=stage(dest/(name+".send"),body)
        packets[name]=[v for v, in iter_unpack("<I",(dest/(name+".send")).read_bytes())]
    total=[sum(items) for items in zip(*packets.values(),strict=True)]
    check(all((u>>16)<=(u&65535)<=12*3108 for u in total),"pooled clock bound")
    for name,own in packets.items():
        other=pack("<896I",*[a-b for a,b in zip(total,own,strict=True)])
        stage(dest/(name+".receive"),other)
    return origins


class Policy:
    def __init__(self,own,others,math,guard):
        self.math,self.guard=math,guard
        self.own=own
        self.online=own[:]
        self.by_cross=[sum(own[j:j+8]) for j in range(0,SLOTS,8)]
        self.others=others
        self.balances=[[B,2],[B,2]]
        self.step=TRAIN
        self.pending=None

    def issue(self,i,prev,now,fixed):
        check(self.pending is None and i==self.step,"only one unresolved step")
        k=group(prev,now,i)
        local,outside,parent,joint=(fixed[j] for j in (4,0,5,6))
        def shrink(word,prior):
            return self.math.call("lag_shrink",word,prior)
        prior=shrink(self.others[k],outside)
        initial=shrink(self.own[k],prior)
        update=shrink(self.online[k],prior)
        local_clock=shrink(self.online[k],local)
        no_clock=shrink(self.by_cross[k//8],outside)
        def clip(j):
            score,reads=self.balances[j]
            return self.guard.call(local,update,min(score,B),int(reads>0))
        safe=clip(0)
        sparse=local if (2*local>=P)==(2*update>=P) else clip(1)
        ps=(local,outside,parent,joint,initial,update,local_clock,no_clock,safe,sparse)
        self.pending=(k,ps)
        return ps

    def confirm(self,answers):
        k,ps=self.pending
        check(len(answers)==len(ps) and len(set(answers))==1,"independent read agreement")
        y=answers[0]
        if y is not None:
            self.online[k]=self.math.call("niche_word",self.online[k],1+y)&MASK
            self.by_cross[k//8]=self.math.call("niche_word",self.by_cross[k//8],1+y)&MASK
            a=ps[0]
            for credit,q in zip(self.balances,ps[-2:],strict=True):
                credit[0]+=(a-P*y)**2-(q-P*y)**2
                credit[1]+=int((2*a>=P)!=y)-int((2*q>=P)!=y)
                check(min(credit)>=0,"every prefix protected")
        self.pending=None
        self.step+=1


def partitions(directory,stack,future):
    handles=[]
    for side in (0,1):
        path=Path(directory)/str(side)
        with path.open("xb") as file:
            for j,y in enumerate(future):
                hit=y!=NA and int(y>=75000)==side
                file.write(STREAM.pack(j,side,int(hit)))
        handles.append(stack.enter_context(path.open("rb")).fileno())
    return handles


def lookup(handles,index,p,trace):
    first=int(2*p>=P)
    for i,side in enumerate((first,1-first)):
        raw=os.pread(handles[side],STREAM.size,index*STREAM.size)
        t,s,hit=STREAM.unpack(raw)
        check((t,s)==(index,side) and hit in (0,1),"partition and query")
        trace.update(raw)
        if hit:
            return side,i+1
    return None,2


def episode(dest,name,pair,math,guard):
    v,raw=pair
    def table(kind):
        return [u for u, in iter_unpack("<I",(dest/(name+"."+kind)).read_bytes())]
    agent=Policy(table("send"),table("receive"),math,guard)
    trace=sha256()
    path=dest/(name+".records")
    total=0
    with TemporaryDirectory() as tmp,ExitStack() as stack,path.open("xb") as ledger:
        handles=partitions(tmp,stack,v[TRAIN+1:])
        for j,fixed in enumerate(iter_unpack("<10I",raw)):
            i=j+TRAIN
            ps=agent.issue(i,v[i-1],v[i],fixed)
            replies,cost=zip(*(lookup(handles,j,p,trace) for p in ps),strict=True)
            agent.confirm(replies)
            ledger.write(FRAME.pack(*ps,*[2 if y is None else y for y in replies],*cost))
            total+=sum(cost)
    check(agent.step==SIZE-1 and path.stat().st_size==N*FRAME.size,"complete history")
    return dict(answers=digest(path.read_bytes()),reads=total,trace=trace.hexdigest(),final=agent.balances)


def run(source,prepared,libraries,output):
    inputs=verify(source,prepared)
    print("ten existing forecasts verified",flush=True)
    math=Native(libraries/"wordlibs",libraries/"laglibs")
    guard=Clip(libraries/"prefixlibs")
    output.mkdir()
    records={}
    for target in TARGETS:
        dest=output/target
        dest.mkdir()
        selected={n:d for (k,n),d in inputs.items() if k==target}
        pins=exchange(dest,selected)
        results={n:episode(dest,n,data,math,guard) for n,data in selected.items()}
        records[target]=dict(sent=pins,stations=results)
        print(target,len(results),guard.calls,flush=True)
    meta=dict(protocol=PLAN,arms=ARMS,arithmetic=math.report(),guard=guard.report(),records=records)
    write(output/"ledger.json",meta)
    print("finished",digest(encode(meta)),flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
