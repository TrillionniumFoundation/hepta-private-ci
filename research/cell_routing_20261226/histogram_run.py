"""Instrument all eight sweeps. No feedback from the held-out text."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns as clock
import sys

from block_sources import SIZES,trajectory
from block_trial import evaluate,language_task
from context_checks import Full
from context_edit import Edit,Editor
from context_histogram import Histogram,NativeHistogram,pack_counts
from context_reference import scores
from histogram_link import controlled,source
from massive_panel import body,digest,require


def train(task,rows,frame,kernel):
    w=task.w
    history=[]
    ns=0
    for epoch in range(8):
        start=clock()
        f=frame(task.v,task.d,w,rows)
        code,data=kernel(f)
        require(code==0,"training")
        w,_=f.parse(data)
        ns+=clock()-start
        history.append((w,sha256(data).hexdigest(),ns))
    return history


def decision(w):
    y={}
    for a in range(28):
        for b in range(28):
            z=scores(w,28,8,a,b)
            y[a,b]=max(range(len(z)),key=z.__getitem__)
    return y


def compare(a,b):
    u,v=decision(a),decision(b)
    step=sum(u[p]!=v[p] for p in u)
    path=sum(trajectory(u,p,5)!=trajectory(v,p,5) for p in u)
    return dict(weight=max(abs(x-y) for x,y in zip(a,b,strict=True)),top=step,path=path)


def run(src,out,hist,edit,decoder):
    out.mkdir()
    for group in (range(4),range(4,6)):
        for n in SIZES:
            for i in group:
                task=language_task(i,n,src)
                start=clock()
                plan,rows,raws=controlled(src,n,4)
                cpu=clock()-start
                require(rows==pack_counts(28,task.lessons),"membership")
                doc=dict(size=n,seed=i,init=digest(task.w),training=digest(task.lessons),
                         counted=digest(rows),events=len(task.lessons),pairs=len(rows),
                         prep_ns=cpu,packets=list(map(len,raws)),
                         histogram_bytes=len(Histogram(28,8,task.w,rows).input()),
                         expanded_bytes=len(Edit(28,8,task.w,task.lessons).input()))
                arms=("weighted",) if i<4 else (("weighted","expanded") if i%2==0
                                                     else ("expanded","weighted"))
                history={}
                for k in arms:
                    history[k]=(train(task,rows,Histogram,hist) if k=="weighted"
                                else train(task,task.lessons,Edit,edit))
                    steps=history[k]
                    doc[k]=dict(states=[z[1] for z in steps],ns=[z[2] for z in steps],
                                scores=evaluate(task,steps[-1][0],decoder))
                if i>=4:
                    doc["comparison"]=[compare(u[0],v[0]) for u,v in
                                       zip(history["weighted"],history["expanded"],strict=True)]
                with (out/f"{n}_{i}.json").open("xb") as dest:
                    dest.write(body(doc)+b"\n")
                print(n,i,len(rows),cpu,doc["weighted"]["ns"][-1],
                      doc.get("expanded",{}).get("ns",[None])[-1],flush=True)


if __name__=="__main__":
    run(source(sys.argv[1]),Path(sys.argv[2]),NativeHistogram(sys.argv[3]),
        Editor(sys.argv[4]),Full(sys.argv[5]))
