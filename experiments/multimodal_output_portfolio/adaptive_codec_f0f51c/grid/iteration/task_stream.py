"""Ordinary two-prompt transactions in the isolated research owner."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import cohorts
import decision
import delivery_log
import development
import holdout as h
import live_io
import serve_credit as live
import stage as provider
import study as s


def intake(phase,token,admission):
    s.approved(token)
    raw=cohorts.open_bank(s.DATA,s.OUT,phase,admission)
    a=raw["audio"][:,:7]
    v=raw["video"][:,:7]
    success=np.random.default_rng(s.FAIL[phase]).integers(8,size=(2*len(a),2))!=0
    note=dict(
        policy=token,admission=admission,phase=phase,
        audio=[h.digest(x[4:].tobytes()) for x in a],video=[h.digest(x[4:].tobytes()) for x in v],
        outcomes=success.astype(int).tolist(),
    )
    tag=s.digest(note)
    base=s.OUT/("intake"+phase)
    live_io.store(base,a,v,success,tag)
    if h.save(base/"reference.json",note)!=tag:
        raise ArithmeticError("input manifest")
    report=dict(
        admission=admission,profile=token,phase=phase,source=tag,prefix=s.sha(base/"prefix.npz"),
        offer=len(a)*2,raw=h.stamp(dict(audio=a[:,:4],video=v[:,:4])),failure=s.FAIL[phase],
    )
    print(h.save(s.OUT/("intake"+phase+".json"),report),phase,report["offer"],flush=True)


def contract(phase,token,admission):
    root=s.OUT/("intake"+phase)
    note=h.read(root.with_suffix(".json"))
    if (
        note["phase"]!=phase or note["profile"]!=token or note["admission"]!=admission
        or s.sha(s.ADMISSION)!=admission or note["source"]!=s.sha(root/"reference.json")
        or s.sha(root/"prefix.npz")!=note["prefix"] or note["failure"]!=s.FAIL[phase]
    ):
        raise ValueError("task source")
    return root,note


def zero(slot,model,token,admission):
    _,meta=contract("C",token,admission)
    return dict(
        version=1,phase="C",run="task-C",slot=slot,model=model,profile=token,
        source=meta["source"],article=meta["prefix"],requests=meta["offer"],
        processed=0,observations=0,orders=0,debits=0,provider_reads=0,
    )


def authorize(phase,name,run,token,admission,binding):
    if phase=="A":
        if name not in s.PARENTS:
            raise ValueError("parent")
        return s.parent_path(name),binding["parents"][name],s.OUT/"origin"/name,None
    if phase!="C":
        raise ValueError("phase")
    f=s.folder(name)
    step="next" if run=="replay" else "selection"
    current=s.confirm(name,step,token,binding,audit=True)
    consent=h.read(f/"selection.json")
    chosen=s.model_path(name,consent["adopt"])
    target=consent["model"]
    if (
        current["chosen"]!=consent["bundle"] or (current["plan"] is not None)!=consent["adopt"]
        or consent["checkpoint"]!=s.digest(zero(name,target,token,admission))
        or s.sha(chosen)!=target
    ):
        raise ValueError("selected model")
    prepared=dict(
        selection=s.sha(f/"selection.json"),bundle=current["chosen"],model=target,
        plan=current["plan"],checkpoint=consent["checkpoint"],partition=current["partition"],
        generation=2 if consent["adopt"] else 1,
    )
    if run=="fresh":
        h.save(f/"active.json",prepared)
    if h.read(f/"active.json")!=prepared:
        raise ValueError("different active pointer")
    return chosen,target,f/"next_task",prepared


def serve(phase,name,run,token,admission):
    start=time.perf_counter()
    cpu=time.process_time()
    binding=s.approved(token)
    root,note=contract(phase,token,admission)
    weights,model,folder,active=authorize(phase,name,run,token,admission,binding)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    anchor=s.digest(dict(profile=token,admission=admission,phase=phase,identity=name,active=active))
    g=live.Generator(root,s.ASSETS,weights,model,"H","market","fixed",anchor,s.NATIVE,name)
    if (
        g.n!=note["offer"] or g.tag!=note["source"]
        or h.stamp(dict(audio=g.audio,video=g.video))!=note["raw"]
    ):
        raise ValueError("input agreement")
    counts=np.bincount(g.roots,minlength=4).tolist()
    plan=development.fixed(counts)["allocation"]
    schedule=decision.Schedule("market",s.NATIVE/"native1",plan,g.roots,s.DRAW)
    port=provider.Provider(root,g.tag,token)
    fresh=run=="fresh"
    cold=run in ("cold","replay")
    db=delivery_log.Log(folder/"task.db",schedule,g.release,new=fresh)
    before=db.audit()
    if fresh or phase=="C":
        marker=folder/"checkpoint.json"
        if phase=="C":
            initial=zero(name,model,token,admission)
            if fresh:
                if any(before[k] for k in ("orders","readings","outputs","paid")) or port.attempts:
                    raise ValueError("nonempty next-task state")
                h.save(marker,initial)
            if s.sha(marker)!=active["checkpoint"] or h.read(marker)!=initial:
                raise ValueError("checkpoint readback")
    if cold and (before["outputs"]!=g.n or not (folder/"commit.json").exists()):
        raise ValueError("incomplete replay")
    items=[None]*g.n
    lengths=np.zeros(4,dtype=np.int64)
    reused=0
    for i in reversed(range(g.n)) if cold else range(g.n):
        status,files=db.final(i,g,port)
        reused+=int(status=="reused")
        lengths+=list(map(len,files))
        items[i]=decision.digest(*files).encode()
    after=db.audit()
    failed,ingress=db.db.execute("SELECT SUM(value=1),SUM(length(data)) FROM readings").fetchone()
    db.close()
    port.close()
    if (
        after["outputs"]!=g.n or after["orders"]!=g.n+g.n//2 or after["readings"]!=g.n//2
        or after["paid"]!=after["held"] or after["paid"]!=g.n//2 or g.calls
        or reused!=before["outputs"] or reused+g.renders!=g.n or g.renders!=g.output_calls
        or sum(g.output_head.counts().values())!=g.renders
        or port.attempts+before["readings"]!=after["readings"]
        or (fresh and ingress!=port.bytes) or s.sha(weights)!=model
    ):
        raise ArithmeticError("service accounting")
    order=dict(
        phase=phase,slot=name,model=model,active=active,profile=token,admission=admission,
        input=note["source"],schedule=schedule.signature,binding=db.binding,account=after,
        files=4*g.n,bytes=lengths.tolist(),failed=failed,ingress=ingress,
        digest=decision.digest(*items),
    )
    if cold:
        if order!=h.read(folder/"commit.json") or port.attempts or port.bytes or g.renders or before!=after:
            raise ValueError("changed on restart")
    receipt=h.save(folder/"commit.json",order)
    extra=dict(
        receipt=receipt,run=run,prior=before,reused=reused,rendered=g.renders,
        output=g.output_head.counts(),reads=port.attempts,bytes=port.bytes,
        cpu=time.process_time()-cpu,wall=time.perf_counter()-start,
    )
    h.save(folder/(run+".json"),extra)
    print(receipt,name,phase,run,after["outputs"],failed,g.renders,reused,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=("A","C"))
    p.add_argument("token")
    p.add_argument("admission")
    p.add_argument("run",choices=("intake","fresh","resume","cold","replay"))
    p.add_argument("name",nargs="?")
    x=p.parse_args()
    os.umask(0o077)
    if x.run=="intake":
        intake(x.phase,x.token,x.admission)
    else:
        serve(x.phase,x.name,x.run,x.token,x.admission)
