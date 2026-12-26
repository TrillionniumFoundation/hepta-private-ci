"""Independent caller and merchant processes, lost replies and durable replay."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

import decision
import holdout as h
import live_joint as live
import merchant
import packet
import study as s


TRIAL="17HS_J2"
OLD=live.OUT/"delivery"/TRIAL
MEDIA=live.OUT/"segments"
COMMIT="879f2065e63df149d9e01b98a48280de7e9f3c87cab1437d392d3fb995b1dd13"
INTAKE="a7b7e95162694d445ae100ffcc930634f79d620b3317cb608cef0477520fa9e0"
PROOF="20f3a0b0760e0a55bf43c30a1634e46a40a5dea71bcb18f206563b4a14a0854f"
PHASES=("intent","merchant_pre","merchant_post","caller_received","saved","terminal","output")


def client(root,new=False):
    if s.sha(live.OUT/"intake.json")!=INTAKE:
        raise ValueError("cohort")
    note=h.read(live.OUT/"intake.json")
    model,book,port,log=live.service(MEDIA,note,TRIAL,note["policy"],PROOF,root/"caller.db",new)
    port.close()
    if new:
        merchant.create(root,log.binding,model.tag,note["policy"])
    return model,log


def rpc(root,binding,i,seq,channel,cut=""):
    obj=dict(binding=binding,i=i,seq=seq,channel=channel,cut=cut)
    proc=subprocess.run([sys.executable,"-B",merchant.__file__,str(root),str(MEDIA)],
                        input=decision.canonical(obj),capture_output=True,timeout=90)
    if cut in ("merchant_pre","merchant_post"):
        if proc.returncode!=(74 if cut=="merchant_pre" else 75) or proc.stdout or proc.stderr:
            raise RuntimeError("merchant did not exit at requested boundary")
        # The caller also exits before saving a reply.
        os._exit(76)
    if proc.returncode or not proc.stdout or proc.stdout[0] not in (0,1):
        raise RuntimeError(proc.stderr.decode("utf-8",errors="replace")[-300:])
    return int(proc.stdout[0]),proc.stdout[1:]


class Remote:
    def __init__(self,root,log,g,cut=""):
        self.root=root
        self.binding=log.binding
        self.tag=g.tag
        self.cut=cut
        self.attempts=self.hits=0

    def read(self,i,seq,channel):
        self.attempts+=1
        hit,data=rpc(self.root,self.binding,i,seq,channel,self.cut)
        if self.cut=="caller_received":
            os._exit(77)
        self.hits+=hit
        return data


def cut_worker(root,i,phase):
    g,log=client(root)
    port=Remote(root,log,g,phase)
    for step in range(4):
        state,_=log.advance(i,g,port)
        if ((phase=="intent" and state=="buy_paid") or
            (phase=="saved" and state in ("failed","received")) or
            (phase=="terminal" and state=="terminal_paid") or
            (phase=="output" and state=="delivered")):
            os._exit(78)
    raise ArithmeticError("requested cut absent")


def database(path):
    return sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)


def read_state(root,i):
    # Open read/write first to perform ordinary SQLite crash recovery.
    counts=[]
    for name,tables in (("caller",("orders","readings","outputs")),("merchant",("sale",))):
        db=sqlite3.connect((root/(name+".db")).resolve().as_uri()+"?mode=rw",uri=True)
        try:
            if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
                raise ArithmeticError("database")
            for t in tables:
                counts.append(db.execute(f"SELECT count(*) FROM {t} WHERE request=?",(i,)).fetchone()[0])
        finally:
            db.close()
    return counts


def service_worker(root,ids):
    g,log=client(root)
    port=Remote(root,log,g)
    duplicate=0
    for i in ids:
        label,_=log.final(i,g,port)
        duplicate+=int(label=="reused")
    a=log.audit()
    log.close()
    result=dict(account=a,reused=duplicate,reads=port.attempts,hits=port.hits,renders=g.renders)
    print(json.dumps(result),flush=True)


def child(root,*args,expected=0):
    out=subprocess.run([sys.executable,"-B",__file__,str(root),*map(str,args)],
                       timeout=150,capture_output=True)
    if out.returncode!=expected or out.stderr:
        raise RuntimeError((args,out.returncode,out.stderr.decode(errors="replace")[-500:]))
    if expected==0:
        return json.loads(out.stdout)
    if out.stdout:
        raise ArithmeticError("unexpected reply")


def inspect(root,prior,ids):
    db=database(root/"caller.db")
    seller=database(root/"merchant.db")
    try:
        reference=[]
        delivered=0
        empty=0
        for i in ids:
            for table in ("orders","readings","outputs"):
                query=f"SELECT * FROM {table} WHERE request=? ORDER BY seq"
                if prior.execute(query,(i,)).fetchall()!=db.execute(query,(i,)).fetchall():
                    raise ArithmeticError(("different from prior",i,table))
            files=db.execute("SELECT answer,png,wave,avi FROM outputs WHERE request=?",(i,)).fetchone()
            packet.decode(i%2,files)
            delivered+=sum(map(len,files))
            reference.append(decision.digest(*files).encode())
            sold=seller.execute("SELECT seq,channel,units,body FROM sale WHERE request=?",(i,)).fetchall()
            seen=db.execute("SELECT seq,data FROM readings WHERE request=?",(i,)).fetchall()
            if len(seen)!=1 or sold!=[(0,1,1,seen[0][1])]:
                raise ValueError("merchant/caller mismatch")
            empty+=int(not bool(seen[0][1]))
        if seller.execute("SELECT count(*),sum(units) FROM sale").fetchone()!=(len(ids),len(ids)):
            raise ArithmeticError("debit total")
        return dict(digest=decision.digest(*reference),files=4*len(ids),bytes=delivered,
                    sales=len(ids),failed=empty)
    finally:
        db.close()
        seller.close()


def run(root,prior):
    if s.sha(OLD/"commit.json")!=COMMIT:
        raise ValueError("reference release")
    g,log=client(root,True)
    binding=log.binding
    log.close()
    # Take eight first purchases for each outcome to exercise both debit paths.
    queries=[]
    for ok in (0,1):
        ids=prior.execute("SELECT request FROM readings WHERE seq=0 AND (value>1)=? ORDER BY request LIMIT 8",
                          (ok,)).fetchall()
        if len(ids)!=8:
            raise ValueError("missing branches")
        queries.append([i for i, in ids])
    ids=sum(queries,[])
    if len(set(ids))!=16:
        raise ArithmeticError("requests")
    rejected=0
    def refuse(key,i,seq,channel):
        try:
            merchant.deliver(root,MEDIA,key,i,seq,channel)
        except ValueError:
            return 1
        raise ArithmeticError("uncommitted order accepted")
    rejected+=refuse(binding,ids[0],0,1)
    state={}
    for k,phase in enumerate(PHASES):
        code={"caller_received":77,"merchant_pre":76,"merchant_post":76}.get(phase,78)
        expected=[1+int(k>=5),int(k>=4),int(k==6),int(k>=2)]
        for row in queries:
            i=row[k]
            child(root,"cut",i,phase,expected=code)
            got=read_state(root,i)
            if got!=expected:
                raise ArithmeticError((phase,expected,got))
        state[phase]=expected
        print(phase,expected,flush=True)
    # Race equal retries against a new paid intent on each path.
    race=[]
    g,log=client(root)
    port=Remote(root,log,g)
    for row in queries:
        i=row[-1]
        if log.advance(i,g,port)!=("buy_paid",None):
            raise ValueError("missing intent")
        with ThreadPoolExecutor(max_workers=4) as pool:
            invocations=[pool.submit(rpc,root,binding,i,0,1) for _ in range(4)]
            batch=[f.result() for f in invocations]
        if len({body for hit,body in batch})!=1 or sum(hit for hit,_ in batch)!=3:
            raise ArithmeticError("duplicate sale")
        race.append([sum(x for x,_ in batch),len(batch[0][1])])
        rejected+=refuse(binding,i,0,2)+refuse(binding,i,1,2)+refuse("unknown",i,0,1)
    log.close()
    recovery=child(root,"finish",*ids)
    cold=child(root,"finish",*reversed(ids))
    actual=inspect(root,prior,ids)
    if (recovery["hits"]!=6 or recovery["reads"]!=10 or recovery["reused"]!=2
        or recovery["renders"]!=14 or recovery["account"]!=cold["account"]
        or cold["hits"] or cold["reads"] or cold["renders"] or cold["reused"]!=16
        or cold["account"]["readings"]!=16 or actual["failed"]!=8 or rejected!=7):
        raise ArithmeticError((recovery,cold,actual))
    return dict(stages=state,attempts_per_stage=2,race=race,declined=rejected,recovered=recovery,
                cold=cold,delivery=actual,binding=binding,prior=COMMIT,intake=INTAKE,
                supplier=s.sha(merchant.__file__),source=s.sha(__file__))


if __name__=="__main__":
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument("root",nargs="?",type=Path)
    parser.add_argument("run",nargs="?",choices=("cut","finish"))
    parser.add_argument("ids",nargs="*")
    p=parser.parse_args()
    if p.run=="cut":
        cut_worker(p.root,int(p.ids[0]),p.ids[1])
    elif p.run=="finish":
        service_worker(p.root,list(map(int,p.ids)))
    else:
        db=database(OLD/"requests.db")
        with tempfile.TemporaryDirectory(dir=live.OUT) as tmp:
            result=run(Path(tmp),db)
            print(h.save(live.OUT/"merchant.json",result),flush=True)
        db.close()
