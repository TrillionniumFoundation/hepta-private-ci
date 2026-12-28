"""Predict official recorded resolutions in a fixed issue order, one isolated stream per submission."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg67_pool import load,Pool,U
from reg68_trial import History,EXPERTS,ALL,rd,bern,exponential
from reg70_share import leaf,share
from reg70_source import records,inputs

ARMS=ALL+("mid","kt_switch","kt_last32","share")
G=125
T=4*G
UNIT=4*U**2
ROOT=Path(__file__).resolve().parent


def trajectory(labels,fns,fn):
    check(len(labels)==T and all(type(v) is int and v in (0,1) for v in labels))
    history=History()
    old=Pool(fns,EXPERTS)
    weights=None
    flips=0
    previous=[]
    blocks=[]
    for g in range(4):
        reset=Pool(fns,EXPERTS)
        new=Pool(fns,EXPERTS)
        if g:
            new.weights=share(fn,weights)
        sums=[0]*len(ARMS)
        changed=0
        trace=sha256()
        for j in range(G):
            t=g*G+j
            x=history.propose()
            p=list(x.values())
            z=old.loss[1:]
            r=reset.propose(x)
            h=old.propose(x)
            s=new.propose(x)
            switch=bern((flips,max(t-1,0)))
            if t and previous[-1]:
                switch=U-switch
            last=bern((sum(previous),len(previous)))
            q=[2*v for v in [*p,rd(sum(p),len(p)),exponential(p,z),p[z.index(min(z))],r,h]]
            q.extend([r+h,2*switch,2*last,2*s])
            check(len(q)==len(ARMS) and all(0<=v<=2*U for v in q))
            check(g>0 or s==r==h)
            changed+=int(s!=r)
            trace.update(b"".join(v.to_bytes(3,"big") for v in q))
            # Commit this complete row before exposing the current label.
            y=labels[t]
            if t:
                flips+=int(previous[-1]!=y)
            previous=(previous+[y])[-32:]
            history.observe(y)
            for pool in [reset,old,new]:
                pool.observe(y)
            sums=[a+(b-y*2*U)**2 for a,b in zip(sums,q,strict=True)]
        weights=new.weights
        check(sums[-1]==4*new.loss[0] and sums[ALL.index("reset")]==4*reset.loss[0])
        check(new.round==reset.round==G and old.round==(g+1)*G)
        blocks.append(dict(sums=sums,changed=changed,trace=trace.hexdigest(),weights=digest(weights)))
    return blocks


def lock(streams,meta,fns,fn):
    traces=[(i,[p["trace"] for p in trajectory(y,fns,fn)]) for i,y in streams]
    return dict(meta=meta,arms=ARMS,unit=UNIT,count=len(streams),traces=traces)


def add(vectors):
    return list(map(sum,zip(*vectors,strict=True)))


def summarize(streams,meta,fns,fn,prior):
    check(meta==prior["meta"] and tuple(prior["arms"])==ARMS and prior["unit"]==UNIT)
    check(len(streams)==prior["count"]==len(prior["traces"]))
    groups=[[] for _ in range(4)]
    changes=[0]*4
    rows=[]
    entries=[]
    equal=[]
    seen=set()
    for (i,bits),(other,expected) in zip(streams,prior["traces"],strict=True):
        blocks=trajectory(bits,fns,fn)
        check(i==other and [a["trace"] for a in blocks]==expected)
        for k,a in enumerate(blocks):
            groups[k].append(a["sums"])
            changes[k]+=a["changed"]
        values=add(a["sums"] for a in blocks)
        rows.append(values)
        entries.append([i,sum(bits),digest(blocks),values[-1],values[ALL.index("reset")],values[ALL.index("inherit")]])
        key=tuple(bits)
        if key not in seen:
            seen.add(key)
            equal.append(values)
    full=add(rows)
    stage=[add(v) for v in groups]
    check(full==add(stage))
    deltas=[[row[-1]-x for x in row[:-1]] for row in rows]
    omit_stage=[[t-x for t,x in zip(full,v,strict=True)] for v in stage]
    omit_worst=[max(sum(d)-x for x in d) for d in zip(*deltas,strict=True)]
    def leads(v):
        return v[-1]<min(v[:-1])
    idx=ALL.index("reset")
    criteria=dict(overall=leads(full),every_stage_omission=all(map(leads,omit_stage)),
                  every_submission_omission=max(omit_worst)<0,unique=leads(add(equal)),
                  vs_reset=all(v[-1]<v[idx] for v in stage[1:]))
    return dict(proof=digest(prior),arms=ARMS,unit=UNIT,total=full,stages=stage,
                changed=changes,unique=add(equal),unique_count=len(equal),rows=entries,
                omission_stage=omit_stage,worst_diff_omit_submission=omit_worst,
                wins=[sum(v<0 for v in d) for d in zip(*deltas,strict=True)],
                ties=[sum(v==0 for v in d) for d in zip(*deltas,strict=True)],
                criteria=criteria,numeric_gate=all(criteria.values()),authority=False)


def verify(fns,fn):
    inventory,frame=inputs()
    labels=[int((i%9 in (1,2,3))!=(i//37%2)) for i in range(T)]
    cases=[labels,[0]*T,[1]*T,[i%2 for i in range(T)],labels]
    streams=list(enumerate(cases))
    before=trajectory(labels,fns,fn)
    labels2=labels[:-1]+[1-labels[-1]]
    after=trajectory(labels2,fns,fn)
    check([a["trace"] for a in before]==[a["trace"] for a in after] and before!=after)
    prior=json.loads(wire(lock(streams,{},fns,fn)))
    summary=summarize(streams,{},fns,fn,prior)
    check(summary["unique_count"]==4 and summary["changed"][0]==0)
    return dict(test=digest(summary),shape=[len(inventory),len(frame)],arms=ARMS)


if __name__=="__main__":
    mode=sys.argv[1]
    handles,fn=leaf(Path(sys.argv[2]))
    fns=load(Path(sys.argv[3]))
    if mode=="verify":
        answer=verify(fns,fn)
    else:
        check(mode in ("lock","score"))
        streams,meta=records(Path(sys.argv[4]))
        if mode=="lock":
            answer=lock(streams,meta,fns,fn)
        else:
            prior=json.loads((ROOT/"reg70_lock.json").read_bytes())
            answer=summarize(streams,meta,fns,fn,prior)
    sys.stdout.buffer.write(wire(answer))
