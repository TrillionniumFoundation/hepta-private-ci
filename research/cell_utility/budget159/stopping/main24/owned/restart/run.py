"""Stop at durable boundaries and at both sides of a private dispatch."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic_ns
from types import SimpleNamespace

from ..run import (main as fixture, INSTALL, SLOT, WRITER, read, pin, prepare, encode, audit,
                   inputs, require, save, expected, recover)

HERE = Path(__file__).resolve().parent
OWNER = "m24-restart"
DIRECTIONS = ("forward","inverse")
EDGE = tuple(f"{k}-{point}" for k in DIRECTIONS for point in ("call","return"))
SUCCESS = ("clean","acquired",*DIRECTIONS,"closed")
EXIT = 73


def stop():
    os._exit(EXIT)


def witness(service,side,path,point):
    method = service._invoke_lease_body.__func__.__code__
    def observe(frame,event,arg):
        if frame.f_code is not method or event not in ("call","return"):
            return
        if event=="return":
            require(arg["termination_confirmed"] is True and arg["status"]=="returned" and
                    arg["values"]==[0],"service response")
        key = side+"-"+event
        with path.open("a") as log:
            print(key,file=log,flush=True)
            os.fsync(log.fileno())
        if point==key:
            stop()
    return observe


def binding(x,y,ref):
    return dict(parent=pin(x),target=pin(y),kernel=ref,plan=pin((HERE/"PLAN.md").read_bytes()),
                driver=pin((HERE/"run.py").read_bytes()),client=pin((HERE.parent/"run.py").read_bytes()))


def pending(svc,key,intent,lease,args,index):
    with svc.store.lock:
        record, = svc.store.db.execute(
            "SELECT state,request,result,completed_ns FROM hia_owned_lease_calls_v1 "
            "WHERE owner=? AND request_id=?",(OWNER,key)).fetchall()
        status,body,result,done = record
        n = svc.store.db.execute("SELECT count(*) FROM hia_owned_lease_calls_v1").fetchone()[0]
        active = svc.store.db.execute("SELECT count(*) FROM leases WHERE active=1").fetchone()[0]
    require(status=="pending" and result is None and done is None and active==1 and n==index+1
            and json.loads(body)==dict(acquire_request_id="lease",lease=lease,function=WRITER,
            arguments=args) and intent["expected_artifact"]==lease["artifact"],"pending request")
    return dict(state="fenced",active=active,completed=index,pending=key,restored=None)


def step(base,point,phase,checkpoint):
    from hepta.hia_agent_service import HIAAgentService
    from hepta.hia_owned_leases import OwnedSlotLeases
    svc = HIAAgentService(base/"service")
    require(svc.identities==INSTALL,"service")
    x,y = inputs(SimpleNamespace(checkpoint=checkpoint))
    ref = read(base,"ref.json")
    q = read(HERE.parent,"results.json")["qualification"]
    require(ref["sha256"]==q["elf"]["sha256"],"kernel")
    intent = dict(target_slot=SLOT,expected_generation="1",expected_artifact=ref)
    identity = binding(x,y,ref)
    view = OwnedSlotLeases.observe(svc,OWNER,identity)
    if phase=="begin":
        require(not view["exists"],"fresh service")
        owner = svc.owned_slot_leases(OWNER,identity)
        lease = owner.acquire("lease",**intent)
        if point=="acquired":
            stop()
    else:
        require(view["exists"] and len(view["leases"])==1,"existing owner")
        entry, = view["leases"]
        require(entry["request_id"]=="lease" and entry["request"]==intent,"bound request")
        lease = entry["lease"]
        owner = svc.owned_slot_leases(OWNER,identity)
        require(owner.lookup("lease")["lease"]==lease,"same lease")
    require(lease["artifact"]==ref and lease["generation"]=="1" and lease["slot"]==SLOT,"lease")
    calls,kept = {},[]
    actual = x
    for i,key in enumerate(DIRECTIONS):
        target = (y,x)[i]
        parts = prepare(actual,target)
        args = encode(parts)
        view = OwnedSlotLeases.observe(svc,OWNER,identity)
        n = view["completed_invocations"]
        if view["pending_invocations"] and n==i:
            require(view["pending_invocations"]==[dict(request_id=key,acquire_request_id="lease")]
                    and phase!="begin","pending identity")
            if calls:
                with svc.store.lock:
                    saved, = svc.store.db.execute("SELECT result FROM hia_owned_lease_calls_v1 "
                        "WHERE request_id='forward' AND state='complete'").fetchall()
                require(json.loads(saved[0])==calls["forward"][1],"previous complete")
            return pending(svc,key,intent,lease,args,i)
        require(n>=i and (n>i or (phase!="inspect" and not view["closed"] and
                not view["pending_invocations"])),"dispatch eligibility")
        sys.setprofile(witness(svc,key,base/"dispatch.txt",point if phase=="begin" else ""))
        try:
            result = owner.invoke("lease",key,WRITER,args)
        finally:
            sys.setprofile(None)
        if phase=="begin" and point==key:
            stop()
        calls[key] = args,result
        actual,_ = recover(svc,lease,result,expected(parts),kept)
        require(actual==target,"actual bytes")
    audit(svc,lease,calls)
    if not view["closed"]:
        require(phase!="inspect","terminal check only")
        require(owner.close(expected_acquisitions={"lease":intent})["closed"] is True,"close")
    if phase=="begin" and point=="closed":
        stop()
    view = OwnedSlotLeases.observe(svc,OWNER,identity)
    with svc.store.lock:
        active = svc.store.db.execute("SELECT count(*) FROM leases WHERE active=1").fetchone()[0]
    require(active==0 and view["closed"] is True and view["completed_invocations"]==2 and
            not view["pending_invocations"] and actual==x,"terminal")
    return dict(state="closed",active=active,completed=2,pending=None,restored=pin(actual))


def verify(point,report,events):
    if point in SUCCESS:
        require(report["state"]=="closed" and events==list(EDGE),"one call each")
    else:
        require(report["state"]=="fenced" and events==list(EDGE[:EDGE.index(point)+1]) and
                report["pending"]==point.split("-")[0],"ambiguous dispatch")


def run():
    out = Path(sys.argv[-1])
    args = sys.argv[1:-1]
    cmd = [sys.executable,"-B","-m",__spec__.name]
    start = monotonic_ns()
    subprocess.run(cmd+["fixture",*args,str(out)],check=True)
    ready = monotonic_ns()
    results,cost = {},{}
    for point in (*SUCCESS,*EDGE):
        path = out/point
        path.mkdir()
        shutil.copytree(out/"service",path/"service")
        shutil.copyfile(out/"ref.json",path/"ref.json")
        t = monotonic_ns()
        for phase in ("begin","resume","inspect"):
            rc = subprocess.run(cmd+["child",str(path),point,phase,args[-1]]).returncode
            require(rc==(EXIT if phase=="begin" and point!="clean" else 0),"exit "+point+"/"+phase)
        report = read(path,"resume.json")
        require(report==read(path,"inspect.json"),"stable view")
        if point=="clean":
            require(report==read(path,"begin.json"),"control")
        events = (path/"dispatch.txt").read_text().splitlines()
        verify(point,report,events)
        results[point] = dict(events=events,terminal=report)
        cost[point] = monotonic_ns()-t
        print(point,report["state"],events,flush=True)
    for k in DIRECTIONS:
        require(results[k+"-call"]["terminal"]==results[k+"-return"]["terminal"],"same projection")
    save(out,"results.json",results)
    save(out,"time.json",dict(setup_ns=ready-start,case_ns=cost))


if __name__=="__main__":
    if sys.argv[1]=="fixture":
        sys.argv.pop(1)
        a,svc,ref,qualification,*_ = fixture()
        require(qualification==read(HERE.parent,"results.json")["qualification"],"fixture")
        save(a.out,"ref.json",ref)
    elif sys.argv[1]=="child":
        base,point,phase,source = sys.argv[2:]
        report = step(Path(base),point,phase,Path(source))
        save(Path(base),phase+".json",report)
    else:
        run()
