"""One HIA-controlled path. No targets or unpurchased signals at inference time."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import assess
import capacity
import decision
import delivery_log
import feedback
import holdout as h
import live_io
import menu
import native_capacity as cap
import native_heads
import policy_lock as policy
import recordings
import stage


def ingest(home,old,out,metadata,media,version):
    plan=policy.approved(home,old,out,version)
    raw,info=recordings.roster(metadata,media)
    if info!=h.read(assess.ADMISSION):
        raise ValueError("roster")
    a=raw["audio"][:,:7]
    v=raw["video"][:,:7]
    if (
        h.stamp(dict(audio=a[:,:4],video=v[:,:4]))!=h.read(out/"counts.json")["prefix"]
        or sum(plan["counts"])!=len(a)*2
    ):
        raise ValueError("prefix")
    allowed=np.random.default_rng(policy.FAIL).integers(8,size=(2*len(a),2))!=0
    note=dict(
        policy=version,
        audio=[h.digest(s[4:].tobytes()) for s in a],
        video=[h.digest(s[4:].tobytes()) for s in v],
        outcomes=allowed.astype(int).tolist(),
    )
    tag=h.digest(h.text(note))
    folder=out/"intake"
    live_io.store(folder,a,v,allowed,tag)
    if h.save(folder/"reference.json",note)!=tag:
        raise ValueError("provider manifest")
    manifest=dict(
        source=h.rg.sha(Path(__file__)),policy=version,admission=h.rg.sha(assess.ADMISSION),
        stamp=tag,prefix=h.rg.sha(folder/"prefix.npz"),failure=policy.FAIL,
    )
    print(h.save(out/"intake.json",manifest),flush=True)


def trials():
    return [(k,"fixed") for k in policy.SLOTS]+[
        (k,str(units)+mode) for k in policy.HP for units in (2,3,4) for mode in policy.SCOPE
    ]


def plan_for(plans,name,task):
    if (name,task) not in trials():
        raise ValueError("unpriced strategy")
    if task=="fixed":
        return "market",plans["market"]
    return "heads",plans["heads"][name][task[0]][task[1]]


class Schedule(decision.Schedule):
    def __init__(self,folder,plan,roots,units):
        self.family="heads"
        self.plan=plan
        self.roots=tuple(map(int,roots))
        counts=np.bincount(roots,minlength=4).tolist()
        n=len(roots)
        if counts!=plan["counts"] or 2*plan["budget"]!=n*units:
            raise ValueError("terms")
        capacity.mix(plan)
        self.native=native_heads.Native(folder/"option1")
        gate=cap.Gate(folder/"capacity1",units)
        rng=np.random.default_rng(policy.ASSIGN)
        ticket=int(rng.integers(2**32,dtype=np.int64))
        self.draw=int(np.searchsorted(np.cumsum(plan["tickets"]),ticket,side="right"))
        table=plan["histograms"][self.draw]
        buf=native_heads.pack(table)
        pairs=[None]*n
        for b,row in enumerate(table):
            members=np.flatnonzero(roots==b).tolist()
            rng.shuffle(members)
            rules=(j for j,num in enumerate(row) for _ in range(num))
            for rank,(i,j) in enumerate(zip(members,rules,strict=True)):
                code=gate.admit(buf,b,rank,counts)
                if code!=menu.COST[j]*256+j:
                    raise ArithmeticError("native assignment")
                cost,action=divmod(code,256)
                pairs[i]=(action,cost)
        self.assign=tuple(pairs)
        self.held=sum(t[1] for t in pairs)
        if self.held>plan["budget"]:
            raise ArithmeticError("overspend")
        self.signature=decision.digest(
            decision.canonical([self.family,policy.ASSIGN,ticket,plan,self.roots,pairs,units]),
            cap.LOCK.read_bytes(),native_heads.LOCK.read_bytes(),
        )


class Generator(live_io.Generator):
    def __init__(self,folder,assets,path,sha,kind,family,task,identity):
        super().__init__(folder,assets,path,sha,kind,family)
        self.reference=h.reference(assets)
        self.task=task
        self.calls=0
        self.reference_cpu=0.
        self.last=None
        self.release=decision.digest(
            self.release.encode(),task.encode(),identity.encode(),
            *(Path(p).read_bytes() for p in (
                __file__,feedback.__file__,cap.__file__,stage.__file__,policy.__file__,
                capacity.__file__,native_heads.__file__,
            ))
        )

    def receipt(self,i,seq,order,payload):
        if self.family=="market" or not payload or seq:
            return super().receipt(i,seq,order,payload)
        # An extra reference word is computed on successful first delivery
        # in all three arms. Replays inside adjacent SQLite transactions may
        # reuse the very same payload and request, even on a cold replay.
        key=(i,order,payload)
        if self.last is None or self.last[0]!=key:
            t=time.process_time()
            view=self.view(i,{order:payload})
            changed,energy=feedback.disclose(view,self.draft[i:i+1],self.reference)
            self.reference_cpu+=time.process_time()-t
            self.calls+=1
            answer=changed if self.task[1]=="D" else energy
            self.last=(key,2+int(answer[0]))
        return self.last[1]


def open_service(home,old,out,assets,native,token,name,task,run):
    file=out/"intake.json"
    meta=h.read(file)
    root=out/"intake"
    if (
        h.rg.sha(file)!=token or meta["prefix"]!=h.rg.sha(root/"prefix.npz")
        or meta["admission"]!=h.rg.sha(assess.ADMISSION)
        or meta["failure"]!=policy.FAIL or meta["source"]!=h.rg.sha(Path(__file__))
    ):
        raise ValueError("intake revision")
    plans=policy.approved(home,old,out,meta["policy"])
    family,plan=plan_for(plans,name,task)
    model=h.read(home/"models.json")["models"][name]
    svc=Generator(root,assets,h.weights(home,assets,name),model,name[-2],family,task,token)
    if (
        svc.tag!=meta["stamp"]
        or h.stamp(dict(root=svc.roots,draft=svc.draft))!=h.read(out/"counts.json")["draft"]
    ):
        raise ValueError("media source")
    if family=="market":
        schedule=decision.Schedule(family,native/"native1",plan,svc.roots,policy.ASSIGN)
        schedule.draw=0
    else:
        schedule=Schedule(native,plan,svc.roots,int(task[0]))
    folder=out/"served"/(name+"_"+task)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    log=delivery_log.Log(folder/"delivery.db",schedule,svc.release,new=run=="fresh")
    port=stage.Provider(root,svc.tag,meta["policy"])
    return folder,svc,log,port


def serve(home,old,out,assets,native,token,name,task,run):
    cpu=time.process_time()
    t0=time.perf_counter()
    folder,svc,log,port=open_service(home,old,out,assets,native,token,name,task,run)
    cold=run=="cold"
    dest=folder/("cold.json" if cold else "delivery.json")
    if dest.exists():
        raise FileExistsError(dest)
    before=log.audit()
    if cold and before["outputs"]!=svc.n:
        raise ValueError("no previous delivery")
    pieces=[None]*svc.n
    size=np.zeros(4,dtype=np.int64)
    reused=0
    for i in (reversed(range(svc.n)) if cold else range(svc.n)):
        status,files=log.final(i,svc,port)
        reused+=int(status=="reused")
        size+=np.array(list(map(len,files)))
        pieces[i]=decision.digest(*files).encode()
    a=log.audit()
    failed,ingress,visible=log.db.execute(
        "SELECT coalesce(SUM(value=1),0),coalesce(SUM(length(data)),0),"
        "coalesce(SUM(seq=0 AND value>1),0) FROM readings"
    ).fetchone()
    log.close()
    port.close()
    if (
        a["outputs"]!=svc.n or a["orders"]!=svc.n+a["readings"]
        or svc.calls!=(visible if svc.family=="heads" else 0)
        or reused!=before["outputs"] or reused+svc.renders!=svc.n
        or port.attempts!=a["readings"]-before["readings"]
        or (run=="fresh" and port.bytes!=ingress)
    ):
        raise ArithmeticError("costs")
    result=dict(
        digest=decision.digest(*pieces),slot=name,task=task,source=token,
        accounting=a,draw=log.schedule.draw,binding=log.binding,bytes=size.tolist(),
        failed=failed,ingress=ingress,words=svc.calls,
    )
    if cold:
        if (
            h.read(folder/"delivery.json")["result"]!=result or before!=a
            or port.attempts or port.bytes or svc.renders
        ):
            raise ArithmeticError("changed on cold restart")
    note=dict(
        result=result,run=run,initial=before,reused=reused,rendered=svc.renders,
        reads=port.attempts,provider_bytes=port.bytes,reference_cpu=svc.reference_cpu,
        cpu=time.process_time()-cpu,wall=time.perf_counter()-t0,
    )
    print(h.save(dest,note),name,task,run,svc.calls,round(note["wall"],2),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("ingest","fresh","resume","cold"))
    for field in ("home","old","out"):
        p.add_argument(field,type=Path)
    p.add_argument("token")
    p.add_argument("left",type=Path)
    p.add_argument("right",type=Path)
    p.add_argument("name",nargs="?")
    p.add_argument("task",nargs="?")
    args=p.parse_args()
    os.umask(0o077)
    if args.op=="ingest":
        ingest(args.home,args.old,args.out,args.left,args.right,args.token)
    else:
        serve(args.home,args.old,args.out,args.left,args.right,args.token,args.name,args.task,args.op)
