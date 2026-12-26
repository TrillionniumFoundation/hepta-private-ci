"""Single-path runtime for the two-bit HIA selector on a private SQLite ledger."""

import argparse
import os
from pathlib import Path
import sqlite3
import time

import numpy as np

import decision
import delivery_log
import fit_policy as fp
import gauge
import grade_joint
import holdout as h
import live_io
import native_joint as native
import panel
import render_selected
import serve_credit as live
import stage
import study as s


OUT=fp.OUT
TRIALS=tuple(seed+"_"+m for seed in fp.PARENTS for m in grade_joint.MODES)
FAIL=814727
TOSS=814729
SCHEMA=delivery_log.SCHEMA.replace(
    "value BETWEEN 1 AND 3","(seq=0 AND value BETWEEN 1 AND 5) OR (seq=1 AND value BETWEEN 1 AND 2)"
)


def prepare(root,raw,version,admission):
    a=raw["audio"][:,:7]
    v=raw["video"][:,:7]
    allowed=np.random.default_rng(FAIL).integers(8,size=(2*len(a),2))!=0
    note=dict(policy=version,admission=admission,
              audio=[h.digest(x[4:].tobytes()) for x in a],video=[h.digest(x[4:].tobytes()) for x in v],
              outcomes=allowed.astype(int).tolist())
    tag=s.digest(note)
    live_io.store(root,a,v,allowed,tag)
    if h.save(root/"reference.json",note)!=tag:
        raise ValueError("media pin")
    return dict(source=tag,policy=version,admission=admission,requests=2*len(a),
                prefix=s.sha(root/"prefix.npz"),program=s.sha(native.LOCK),runtime=s.sha(__file__),
                draw=TOSS,failure=FAIL)


class Generator(live.Generator):
    def receipt(self,i,seq,order,payload):
        if not payload or seq:
            return live_io.Generator.receipt(self,i,seq,order,payload)
        key=(i,order,payload)
        if self.last is None or self.last[0]!=key:
            view=self.view(i,{order:payload})
            g,norm,cut=self.reference
            hidden=render_selected.trunk(view,g,"H",norm)[0,-1]
            changed=int(self.reference_head.choose(hidden,i%2)!=self.draft[i])
            energy=int(gauge.paid(cut,order,view.observe(order))[0])
            self.calls+=1
            self.last=(key,2+energy+2*changed)
        return self.last[1]


class Schedule:
    family="heads"

    def __init__(self,generator,policy,thresholds):
        self.gate=native.Dispatch(OUT/"native1")
        obs=fp.prefix(generator.audio,generator.video)
        if any(not np.array_equal(obs[k],getattr(generator,k)) for k in ("draft",)):
            raise ArithmeticError("reference words")
        if not np.array_equal(obs["root"],generator.roots):
            raise ArithmeticError("partition")
        tags=fp.bands(obs,thresholds)
        draws=np.random.default_rng(TOSS).integers(1<<48,size=len(tags),dtype=np.int64)
        assignments=[]
        self.trees=[]
        for b,t,j in zip(obs["root"],tags,draws,strict=True):
            vector=policy[b]["support"]
            if min(v["tickets"] for v in vector)<0 or sum(v["tickets"] for v in vector)!=1<<48:
                raise ValueError("probabilities")
            for v in vector:
                if j<v["tickets"]:
                    tree=v["actions"][t]
                    self.trees.append(tree)
                    assignments.append(native.encode(tree))
                    break
                j-=v["tickets"]
        self.assign=tuple(assignments)
        self.held=sum(a[1] for a in assignments)
        self.plan=dict(budget=2*len(tags))
        if len(assignments)!=len(tags) or self.held>self.plan["budget"]:
            raise ArithmeticError("reservation")
        self.signature=s.digest(dict(schema=h.digest(SCHEMA.encode()),policy=policy,draw=TOSS,
                                     thresholds=thresholds,assignment=assignments,build=s.sha(native.LOCK)))

    def step(self,request,first,second):
        if (type(request) is not int or request not in range(len(self.assign))
            or type(first) is not int or type(second) is not int
            or first not in range(6) or second not in range(3)):
            raise ValueError("request")
        code,held=self.assign[request]
        result=int(self.gate.step(code,held,first,second))
        debit,bits=divmod(result,256)
        heads,flags=divmod(bits,16)
        owned,buy=divmod(flags,4)
        if (
            result==65535 or debit>held or buy>2 or owned&buy or buy and heads
            or debit!=int(first!=0)+int(second!=0)+int(buy!=0)+heads.bit_count()
        ):
            raise ArithmeticError("native transition")
        return decision.Action(debit,owned,buy,heads)


def create(path,schedule,release):
    if SCHEMA==delivery_log.SCHEMA:
        raise ValueError("state schema")
    with path.open("xb"):
        pass
    path.chmod(0o600)
    db=sqlite3.connect(path)
    try:
        with db:
            db.executescript("PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL; BEGIN IMMEDIATE;"+SCHEMA)
            db.execute("INSERT INTO run VALUES(1,?)",(decision.digest(schedule.signature.encode(),release.encode()),))
            db.executemany("INSERT INTO account VALUES(?,?,?)",[(i,*a) for i,a in enumerate(schedule.assign)])
    finally:
        db.close()


def service(root,manifest,trial,version,support,dbpath,new):
    if trial not in TRIALS:
        raise ValueError("trial")
    config=grade_joint.confirm(version,support)
    seed,mode=trial.split("_")
    if (
        manifest["policy"]!=version or manifest["program"]!=s.sha(native.LOCK)
        or manifest["runtime"]!=s.sha(__file__) or manifest["prefix"]!=s.sha(root/"prefix.npz")
    ):
        raise ValueError("ingress binding")
    target=s.model_path(fp.MODEL[seed],True)
    model=config["pins"]["models"][seed]
    anchor=s.digest(dict(source=manifest,code=s.sha(native.__file__),support=support,trial=trial))
    g=Generator(root,s.ASSETS,target,model,"H","heads",mode,anchor,s.NATIVE,seed)
    if g.n!=manifest["requests"] or g.tag!=manifest["source"]:
        raise ValueError("prefix")
    book=Schedule(g,config["rows"][seed]["policies"][mode],config["dev"]["thresholds"])
    port=stage.Provider(root,g.tag,version)
    if new:
        create(dbpath,book,g.release)
    log=delivery_log.Log(dbpath,book,g.release)
    return g,book,port,log


def serve(trial,version,support,source,run):
    started=time.perf_counter()
    cpu=time.process_time()
    path=OUT/"intake.json"
    if s.sha(path)!=source:
        raise ValueError("intake")
    note=h.read(path)
    where=OUT/"delivery"/trial
    where.mkdir(mode=0o700,parents=True,exist_ok=True)
    first=run=="fresh"
    g,book,port,log=service(OUT/"segments",note,trial,version,support,where/"requests.db",first)
    before=log.audit()
    n=g.n
    if run=="cold" and (before["outputs"]!=n or not (where/"commit.json").is_file()):
        raise ValueError("uncommitted")
    packets=[None]*n
    lengths=np.zeros(4,dtype=np.int64)
    reused=0
    for i in (reversed(range(n)) if run=="cold" else range(n)):
        item,files=log.final(i,g,port)
        packets[i]=decision.digest(*files).encode()
        lengths+=list(map(len,files))
        reused+=int(item=="reused")
    after=log.audit()
    failed,ingress=log.db.execute("SELECT SUM(value=1),SUM(length(data)) FROM readings").fetchone()
    failed,ingress=int(failed or 0),int(ingress or 0)
    terminal=log.db.execute("SELECT code FROM orders WHERE (code&3)=0").fetchall()
    edits=sum(((code>>4)&15).bit_count() for code, in terminal)
    ref=log.db.execute("SELECT COUNT(*) FROM readings WHERE seq=0 AND value>1").fetchone()[0]
    log.close()
    port.close()
    if (
        n!=after["outputs"] or after["readings"]+n!=after["orders"] or n!=len(terminal)
        or edits+after["readings"]!=after["paid"] or reused!=before["outputs"]
        or reused+g.renders!=n or port.attempts+before["readings"]!=after["readings"]
        or sum(g.reference_head.counts().values())!=g.calls or g.calls!=ref
        or sum(g.output_head.counts().values())!=g.output_calls
        or first and (g.output_calls!=sum(bool(code&16) for code, in terminal) or ingress!=port.bytes)
    ):
        raise ArithmeticError("accounting")
    result=dict(trial=trial,source=source,account=after,failed=failed,ingress=ingress,edits=edits,
                digest=decision.digest(*packets),files=4*n,bytes=lengths.tolist(),binding=log.binding,
                assignment=book.signature,reference=g.reference_head.counts())
    if run=="cold" and (
        result!=h.read(where/"commit.json") or before!=after or port.attempts or port.bytes or g.renders
    ):
        raise ArithmeticError("cold replay changed")
    main=h.save(where/"commit.json",result)
    receipt=dict(commit=main,run=run,reused=reused,reads=port.attempts,bytes=port.bytes,
                 rendered=g.renders,chosen=g.output_head.counts(),wall=time.perf_counter()-started,
                 cpu=time.process_time()-cpu)
    print(h.save(where/(run+".json"),receipt),trial,main,after["outputs"],g.renders,reused,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run",choices=("intake","fresh","cold","resume"))
    p.add_argument("version")
    p.add_argument("support")
    p.add_argument("pin")
    p.add_argument("trial",nargs="?",choices=TRIALS)
    x=p.parse_args()
    os.umask(0o077)
    if x.run=="intake":
        grade_joint.confirm(x.version,x.support)
        note=prepare(OUT/"segments",panel.verified(x.pin),x.version,x.pin)
        print(h.save(OUT/"intake.json",note),note["requests"],flush=True)
    else:
        serve(x.trial,x.version,x.support,x.pin,x.run)
