"""Interrupt two-store settlement on a second medium, in both orders."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import decision
import delivery_log
import holdout as h
import live_joint as live
import merchant
import packet
import study as s
import test_merchant as first


def setup(root,f,new):
    note=h.read(live.OUT/"intake.json")
    if s.sha(live.OUT/"intake.json")!=first.INTAKE or f not in (1,2):
        raise ValueError("media release")
    policy=note["policy"]
    config=live.grade_joint.confirm(policy,first.PROOF)
    target=s.model_path(live.fp.MODEL["17HS"],True)
    fixed=[dict(support=[dict(tickets=1<<48,actions=[[f,16,16,16,16]]*4)]) for _ in range(4)]
    anchor=s.digest(dict(source=first.INTAKE,program=s.sha(__file__),rules=fixed))
    model=live.Generator(first.MEDIA,s.ASSETS,target,config["pins"]["models"]["17HS"],
                         "H","heads","J2",anchor,s.NATIVE,"17HS")
    assignment=live.Schedule(model,fixed,config["dev"]["thresholds"])
    path=root/"caller.db"
    if new:
        live.create(path,assignment,model.release)
    log=delivery_log.Log(path,assignment,model.release)
    if new:
        merchant.create(root,log.binding,model.tag,policy)
    return model,log


def samples(n):
    draws=np.random.default_rng(live.FAIL).integers(8,size=(n,2))
    ids=[]
    for good in (False,True):
        keep=np.flatnonzero((draws[:,0]!=0)&((draws[:,1]!=0)==good))[:3]
        if len(keep)!=3:
            raise ArithmeticError("missing path")
        ids.extend(keep.tolist())
    return ids


def worker(root,f,mode):
    start=mode=="prepare"
    g,log=setup(root,f,start)
    port=first.Remote(root,log,g)
    seq=samples(g.n)
    if start:
        for i in seq:
            for wanted in ("buy_paid","received","buy_paid"):
                if log.advance(i,g,port)!=(wanted,None):
                    raise ValueError("second order not reached")
        if port.attempts!=6 or port.hits:
            raise ArithmeticError("premature sale")
    elif mode in ("recover","cold"):
        for i in (seq if mode=="recover" else reversed(seq)):
            label,files=log.final(i,g,port)
            if label!=("delivered" if mode=="recover" else "reused"):
                raise ValueError("terminal")
            packet.decode(i%2,files)
    elif mode=="direct":
        # Uninterrupted control with the same private media and locked schedule.
        local=live.stage.Provider(first.MEDIA,g.tag,h.read(live.OUT/"intake.json")["policy"])
        for i in seq:
            log.final(i,g,local)
        local.close()
    else:
        raise ValueError("phase")
    audit=log.audit()
    log.close()
    print(json.dumps(dict(audit=audit,attempts=port.attempts,hits=port.hits,
                          renders=g.renders,binding=log.binding,actors=seq)))


def launch(root,f,mode):
    x=subprocess.run([sys.executable,"-B",__file__,str(root),str(f),mode],
                     capture_output=True,timeout=120)
    if x.returncode or x.stderr:
        raise RuntimeError(x.stderr.decode(errors="replace")[-640:])
    return json.loads(x.stdout)


def compare(root,control,f,ids):
    db=first.database(root/"caller.db")
    prior=first.database(control/"caller.db")
    sales=first.database(root/"merchant.db")
    try:
        for name in ("run","account","orders","readings","outputs"):
            left=db.execute("SELECT * FROM "+name+" ORDER BY 1,2").fetchall()
            right=prior.execute("SELECT * FROM "+name+" ORDER BY 1,2").fetchall()
            if left!=right:
                raise ArithmeticError("normal control differs")
        values=[]
        size=0
        for k,i in enumerate(ids):
            q="SELECT seq,channel,units,body FROM sale WHERE request=? ORDER BY seq"
            a=sales.execute(q,(i,)).fetchall()
            results=db.execute("SELECT seq,data FROM readings WHERE request=? ORDER BY seq",(i,)).fetchall()
            if (len(a)!=2 or a!=[(0,f,1,results[0][1]),(1,3-f,1,results[1][1])]
                or not a[0][-1] or bool(a[1][-1])!=(k>=3)):
                raise ArithmeticError("settlement")
            files=db.execute("SELECT answer,png,wave,avi FROM outputs WHERE request=?",(i,)).fetchone()
            size+=sum(map(len,files))
            values.append(decision.digest(*files).encode())
        if sales.execute("SELECT count(*),sum(units) FROM sale").fetchone()!=(12,12):
            raise ArithmeticError("charges")
        return dict(digest=decision.digest(*values),bytes=size,files=24)
    finally:
        sales.close()
        prior.close()
        db.close()


def run(root,f):
    control=root/"control"
    control.mkdir(mode=0o700)
    g,log=setup(control,f,True)
    log.close()
    del g
    ordinary=launch(control,f,"direct")
    begin=launch(root,f,"prepare")
    ids=begin["actors"]
    if begin["audit"]["paid"]!=12 or begin["audit"]["readings"]!=6:
        raise ArithmeticError("reservations")
    observed=[]
    for k,i in enumerate(ids):
        cuts=("merchant_pre","merchant_post","normal")
        step=cuts[k%3]
        if step=="normal":
            # Save the merchant transaction but intentionally discard its response.
            hit,_=first.rpc(root,begin["binding"],i,1,3-f)
            if hit:
                raise ArithmeticError("preexisting sale")
        else:
            q=dict(binding=begin["binding"],i=i,seq=1,channel=3-f,cut=step)
            result=subprocess.run([sys.executable,"-B",merchant.__file__,str(root),str(first.MEDIA)],
                                  input=decision.canonical(q),capture_output=True,timeout=90)
            if result.returncode!=(74 if step=="merchant_pre" else 75) or result.stderr or result.stdout:
                raise ArithmeticError("interruption")
        state=first.read_state(root,i)
        if state!=[2,1,0,1+int(step!="merchant_pre")]:
            raise ValueError("unexpected cut")
        observed.append(state)
    resumed=launch(root,f,"recover")
    final=launch(root,f,"cold")
    if (final["audit"]!=resumed["audit"] or final["audit"]!=ordinary["audit"]
        or final["audit"]["outputs"]!=6 or final["audit"]["paid"]!=12
        or final["hits"] or final["attempts"] or final["renders"] or resumed["hits"]!=4
        or resumed["attempts"]!=6 or resumed["renders"]!=6):
        raise ArithmeticError("restart")
    return dict(first=f,interrupted=observed,control=ordinary["audit"],
                recovered={k:v for k,v in resumed.items() if k!="actors"},
                cold={k:v for k,v in final.items() if k!="actors"},
                matched=compare(root,control,f,ids))


if __name__=="__main__":
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument("root",nargs="?",type=Path)
    parser.add_argument("channel",nargs="?",type=int)
    parser.add_argument("mode",nargs="?")
    p=parser.parse_args()
    if p.root is not None:
        worker(p.root,p.channel,p.mode)
    else:
        outcomes=[]
        for f in (1,2):
            with tempfile.TemporaryDirectory(dir=live.OUT) as folder:
                outcomes.append(run(Path(folder),f))
                print("checked",f,flush=True)
        doc=dict(rows=outcomes,source=s.sha(__file__),merchant=s.sha(merchant.__file__),
                 test=s.sha(first.__file__),ingress=first.INTAKE)
        print(h.save(live.OUT/"second.json",doc),flush=True)
