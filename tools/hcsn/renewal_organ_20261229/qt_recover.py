"""Local Qt/SQLite process-death trial. No external interaction or live device.

The coordinator builds four model decisions and separately acts as a simulated
local test issuer and read-only verifier. Sender and Qt consumer have different
PIDs and durable databases. The protocol has only apply-digit and undo.
"""
import argparse
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import tempfile
import time

import numpy as np
from sklearn.datasets import load_digits
import forge
import hia_q38
import organ
import perception
import signals
from qt_recover_worker import canonical, check, db, digest


WORKER = Path(__file__).with_name("qt_recover_worker.py").resolve()
BASE = Path(organ.__file__).parent.resolve()
SYS = "/usr/bin/python3"


def initialize(folder, fixtures):
    folder.mkdir(mode=0o700)
    (folder/"fixtures.json").write_text(canonical(fixtures))
    scripts = {
        "panel":"""CREATE TABLE panel(version INTEGER,value TEXT,active TEXT);
            INSERT INTO panel VALUES(0,'','');
            CREATE TABLE grants(k TEXT PRIMARY KEY,identity TEXT NOT NULL,opens INTEGER,
                                expires INTEGER,revoked INTEGER CHECK(revoked IN (0,1)));
            CREATE TABLE history(k TEXT PRIMARY KEY,identity TEXT,version INTEGER UNIQUE,receipt TEXT);
            CREATE TABLE uncertain(k TEXT PRIMARY KEY,identity TEXT);""",
        "outbox":"""CREATE TABLE outbox(k TEXT PRIMARY KEY,packet TEXT NOT NULL,state TEXT NOT NULL,
                                        receipt TEXT);""",
        "opaque":"CREATE TABLE delivered(value TEXT NOT NULL);",
    }
    for name, script in scripts.items():
        with closing(sqlite3.connect(folder/(name+".sqlite"))) as c:
            c.executescript("PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL;"+script)
            c.commit()


def start(folder, role, args):
    env = dict(os.environ,QT_QPA_PLATFORM="offscreen",XDG_RUNTIME_DIR=str(folder),PYTHONPATH=str(BASE))
    proc = subprocess.Popen([SYS,"-B",str(WORKER),role,str(folder)],env=env,
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    proc.stdin.write(canonical(args))
    proc.stdin.close()
    proc.stdin = None
    return proc


def finish(proc, exit_code=0):
    try:
        stdout,stderr = proc.communicate(timeout=35)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise
    check(proc.returncode==exit_code,"worker exit "+str(proc.returncode)+": "+stderr[-1200:])
    if exit_code:
        check(not stdout,"unexpected acknowledgement")
        return dict(status="sender_exit",sender_exit=exit_code)
    return json.loads(stdout)


def invoke(folder,role,request,exit_code=0):
    return finish(start(folder,role,request),exit_code)


def issue(folder,packet,opens=0,expires=1<<62):
    # Test authority only. These rows are not supplied by the model.
    with closing(db(folder,"panel")) as c:
        c.execute("INSERT INTO grants VALUES (?,?,?,?,0)",(packet["key"],digest(packet),opens,expires))


def revoke(folder,key):
    with closing(db(folder,"panel")) as c:
        check(c.execute("UPDATE grants SET revoked=1 WHERE k=?",(key,)).rowcount==1,"unknown grant")


def read(folder, name, sql):
    with closing(db(folder,name,True)) as c:
        check(c.execute("PRAGMA query_only").fetchone()==(1,),"read-only required")
        return c.execute(sql).fetchall()


def snapshot(folder):
    hist = read(folder,"panel","SELECT k,identity,version,receipt FROM history ORDER BY version")
    version,value,active = read(folder,"panel","SELECT version,value,active FROM panel")[0]
    box = read(folder,"outbox","SELECT k,packet,state,receipt FROM outbox ORDER BY k")
    out = {k:(json.loads(packet),state,json.loads(ack) if ack else None) for k,packet,state,ack in box}
    v,screen,last = 0,"",""
    ledger = {}
    for key,identity,seq,raw in hist:
        packet,status,ack = out[key]
        r = json.loads(raw)
        check(key==packet["key"]==r["key"] and digest(packet)==identity==r["request"],"journal identity")
        check(seq==v+1==r["version"] and packet["version"]==v,"journal ordering")
        check((screen,last)==(r["before"],r["before_active"]),"state discontinuity")
        if r["op"]=="apply":
            check(r["value"]==packet["digit"] and r["clicks"]==2 and r["active"]==key,"apply record")
        else:
            check(last==r["target"]==packet["target"] and r["clicks"]==1,"undo target")
            check((r["value"],r["active"])==(ledger[last]["before"],ledger[last]["before_active"]),
                  "undo value")
        if status=="done":
            check(ack==r,"conflicting outbox receipt")
        else:
            check(status=="pending","lost acknowledgement must still be pending")
        v,screen,last = seq,r["value"],r["active"]
        ledger[key] = r
    check((version,value,active)==(v,screen,last),"ledger does not replay to current state")
    check(all(state!="done" or k in ledger for k,(_,state,_) in out.items()),"orphan acknowledgement")
    return dict(version=v,display=screen,active=last,ledger=ledger,
                outbox={k:state for k,(_,state,_) in out.items()},
                uncertain=read(folder,"panel","SELECT k,identity FROM uncertain ORDER BY k"))


def readonly_reopen(folder, expected=None):
    before = [forge.sha(folder/(name+".sqlite")) for name in ("panel","outbox","opaque")]
    snap = snapshot(folder)
    obs = invoke(folder,"observe",dict(row=0,touch=False))
    check(obs["platform"]=="offscreen" and obs["clicks"]==0,"mutating observer")
    check(all(obs[k]==snap[k] for k in ("version","display","active")),"fresh Qt view mismatch")
    if expected is not None:
        check(snap["version"]==expected,"unexpected panel revision")
    with closing(db(folder,"panel",True)) as c:
        try:
            c.execute("UPDATE panel SET version=version WHERE 0")
        except sqlite3.OperationalError as exc:
            check("readonly" in str(exc).lower(),"wrong read-only error")
        else:
            raise RuntimeError("read-only failure")
    after = [forge.sha(folder/(name+".sqlite")) for name in ("panel","outbox","opaque")]
    check(before==after,"read-only verifier changed files")
    return snap


def wait_gate(folder, tag):
    end=time.monotonic()+15
    while not (folder/(tag+".ready")).exists():
        check(time.monotonic()<end,"waiting for consumer")
        time.sleep(.01)


def release(folder,tag):
    (folder/(tag+".go")).touch(exist_ok=False)


def model_rows():
    data = load_digits()
    ids = np.random.default_rng(12741).choice(len(data.images),60,replace=False)[:4]
    rng = random.Random(571229)
    rows = [dict(image=(data.images[idx].ravel()*15).astype(int).tolist(),
                sound=signals.fixture_audio((j*7+3)%10,j),word=["sum","difference","加","减"][j],
                order=rng.sample(range(10),10)) for j,idx in enumerate(ids)]
    return data,ids,rows


def decisions(folder,root,child,elf,data,ids):
    observations=[]
    for j in range(4):
        result=invoke(folder,"observe",dict(row=j,touch=bool(j%2)))
        check(result["version"]==0 and result["platform"]=="offscreen","not fresh Qt state")
        observations.append(result["observation"])
    images=np.array([o["image"] for o in observations]).reshape(-1,8,8)
    scores,_=perception.predict(root,"0.1B",images/240.,child)
    engine=hia_q38.CarryNative(elf_path=elf)
    rows=[]
    for j,o in enumerate(observations):
        signal=signals.samples(o["sound"])
        y=organ.decide(engine,scores[j],signal,o["word"],reverse=bool(j%2))
        emitted=organ.emit(y)
        digit=emitted["text"]
        check(organ.acoustic(emitted["pcm"]/32768).argmax()==int(digit),"sound mismatch")
        expected=(int(data.target[ids[j]])+(1 if j%2==0 else -1)*((j*7+3)%10))%10
        rows.append(dict(row=j,index=int(ids[j]),digit=digit,expected=str(expected),
                         obs=digest(o),correct=digit==str(expected)))
    return rows,dict(qt=result["qt"],platform=result["platform"],backend=engine.backend,
                     hia_calls=engine.calls,organ_sha256=organ.signature(),elf_sha256=hia_q38.ELF,
                     parent_sha256=forge.sha(root/"0.1B"/"manifest.json"),
                     field_archive_sha256=forge.sha(child),rows=rows)


def trial(root, child, elf, state):
    data,ids,fixtures = model_rows()
    folder=state/"main"
    initialize(folder,fixtures)
    rows,model = decisions(folder,root,child,elf,data,ids)
    log=[]
    def action(key,j,version,target=""):
        a = rows[j]
        return dict(key=key,op="undo" if target else "apply",digit="" if target else a["digit"],
                    row=j,obs=a["obs"],touch=bool(j%2),version=version,target=target)
    def step(name,p,status,version,*,fault="",exit_code=0,again=False,repeat=False,resp=None):
        req=dict(key=p["key"],fault=fault,repeat=repeat)
        if not again:
            req["packet"]=p
        ans=resp if resp is not None else invoke(folder,"sender",req,exit_code)
        check(ans["status"]==status,name+" unexpected response "+str(ans))
        snap=readonly_reopen(folder,version)
        row=dict(case=name,key=p["key"],status=status,version=version,display=snap["display"],
                 outbox=snap["outbox"].get(p["key"],"absent"))
        for k in ("qt_clicks","sender_exit","consumer_exit"):
            if k in ans:
                row[k]=ans[k]
        if "consumer_exit" in ans:
            check(ans["consumer_exit"]=={"consumer_before_commit":71,"consumer_after_commit":72}[fault],
                  "wrong crash checkpoint")
        if status in ("replayed","committed","cached_done"):
            check(ans["receipt"]==snap["ledger"][p["key"]],"replayed receipt changed")
        if status in ("replayed","revoked","expired","unauthorized","not_current",
                      "stale_version","stale_observation","deferred","invalid"):
            check(ans["qt_clicks"]==0,"unexpected UI interaction")
        log.append(row)
        return snap

    a=action("a",2,0)
    issue(folder,a)
    check(not step("sender crash before prepare",a,"sender_exit",0,fault="sender_before_prepare_commit",
                   exit_code=61)["outbox"],"uncommitted packet persisted")
    check(step("sender crash after prepare",a,"sender_exit",0,fault="sender_after_prepare_commit",
               exit_code=62)["outbox"]["a"]=="pending","intent disappeared")
    step("Qt crash after click before commit",a,"lost_ack",0,fault="consumer_before_commit",again=True)
    step("restart from durable outbox only",a,"committed",1,again=True)
    step("identical redelivery",a,"replayed",1,again=True,repeat=True)
    altered=dict(a,digit=str((int(a["digit"])+1)%10))
    step("outbox refuses changed payload",altered,"outbox_conflict",1)
    conflict = invoke(folder,"consume",dict(packet=altered))
    check(conflict["status"]=="key_conflict" and conflict["clicks"]==0,"consumer deduplication failure")
    step("consumer refuses changed payload",altered,"key_conflict",1,resp=conflict)

    b=action("b",1,1)
    issue(folder,b)
    step("Qt crash after commit",b,"lost_ack",2,fault="consumer_after_commit")
    revoke(folder,"b")
    step("reconcile committed before revocation",b,"replayed",2,again=True)
    c=action("c",0,2)
    issue(folder,c)
    step("sender crash before ack commit",c,"sender_exit",3,fault="sender_before_ack_commit",exit_code=63)
    step("sender retry after lost ack",c,"replayed",3,again=True)
    d=action("d",3,3)
    issue(folder,d)
    step("sender crash after ack commit",d,"sender_exit",4,fault="sender_after_ack_commit",exit_code=64)
    step("cached completion on restart",d,"cached_done",4,again=True)
    undo=action("undo-d",3,4,"d")
    issue(folder,undo)
    step("compensation lost acknowledgement",undo,"lost_ack",5,fault="consumer_after_commit")
    snap=step("compensation retry",undo,"replayed",5,again=True)
    check(snap["active"]=="c" and snap["display"]==rows[0]["digit"]!=rows[3]["digit"],"undo failed")
    step("late original after undo",d,"replayed",5,again=True,repeat=True)
    step("no grant",action("absent",0,5),"unauthorized",5)
    rebound=action("rebound",0,5)
    issue(folder,rebound)
    step("grant not valid for another digit",dict(rebound,digit=str((int(rebound["digit"])+1)%10)),
         "unauthorized",5)
    for case,p,status in (
        ("old version",action("stale",1,3),"stale_version"),
        ("wrong undo target",action("undo-old",1,5,"b"),"not_current"),
        ("observation changed",dict(action("view",0,5),obs="0"*64),"stale_observation"),
        ("unsupported operation",dict(action("other",1,5),op="other"),"invalid")):
        issue(folder,p)
        step(case,p,status,5)
    for tag,status in (("revoke","revoked"),("expire","expired")):
        p=action(tag,0,5)
        expiry=time.monotonic_ns()+1_200_000_000 if tag=="expire" else 1<<62
        issue(folder,p,expires=expiry)
        proc=start(folder,"sender",dict(key=tag,packet=p,barrier=tag))
        wait_gate(folder,tag)
        if tag=="revoke":
            revoke(folder,tag)
        else:
            check(time.monotonic_ns()<expiry,"expiry test did not start in time")
            time.sleep(max(0,(expiry-time.monotonic_ns())/1e9)+.03)
        release(folder,tag)
        step("in-flight "+tag,p,status,5,resp=finish(proc))

    race=action("race",2,5)
    issue(folder,race)
    tags=("race_a","race_b")
    jobs=[start(folder,"sender",dict(key="race",packet=race,barrier=t)) for t in tags]
    for t in tags:
        wait_gate(folder,t)
    for t in tags:
        release(folder,t)
    replies=sorted([finish(j) for j in jobs],key=lambda a:a["status"])
    for ans,status in zip(replies,("committed","replayed")):
        step("two concurrent deliveries",race,status,6,resp=ans)
    check(replies[0]["receipt"]==replies[1]["receipt"],"race diverged")

    delayed=action("delayed",1,6)
    opens=time.monotonic_ns()+1_200_000_000
    issue(folder,delayed,opens=opens)
    step("too early",delayed,"deferred",6)
    time.sleep(max(0,(opens-time.monotonic_ns())/1e9)+.02)
    final=step("retry in valid window",delayed,"committed",7,again=True)
    check(len(final["ledger"])==7 and not final["uncertain"],"incorrect final journal")

    # No opaque write can be queried via sender or receiver recovery. The
    # verifier alone reads the counter, after each process has terminated.
    worlds=[]
    for fault,code,count in (("blind_before",80,0),("blind_after",80,1)):
        blind=state/fault
        initialize(blind,fixtures)
        p=action("opaque",1,0)
        issue(blind,p)
        lost=invoke(blind,"sender",dict(key="opaque",packet=p,fault=fault))
        check(lost==dict(status="lost_ack",consumer_exit=code),"counterexample crash location")
        before=readonly_reopen(blind,0)
        first_files = [forge.sha(blind/(k+".sqlite")) for k in ("outbox","panel")]
        reply=invoke(blind,"sender",dict(key="opaque"))
        check(reply["status"]=="uncertain" and reply["qt_clicks"]==0,"blind replay must stop")
        check(invoke(blind,"sender",dict(key="opaque"))["status"]=="cached_uncertain","lost uncertainty")
        after=readonly_reopen(blind,0)
        count_seen=read(blind,"opaque","SELECT count(*) FROM delivered")[0][0]
        check(count_seen==count,"wrong independent sink count")
        worlds.append(dict(fault=fault,observer_only_count=count_seen,before_recovery=digest(before),
                           after_recovery=digest(after),recovery_status=reply["status"],
                           consumer_exit=code,before_files=first_files,local_files=[forge.sha(blind/(db_name+".sqlite"))
                           for db_name in ("outbox","panel")]))
    check(all(worlds[0][f]==worlds[1][f] for f in ("before_recovery","after_recovery","before_files","local_files")),
          "counterexample local worlds distinguishable")
    return dict(schema="hepta.qt.offscreen-recovery.v1",model=model,physical_devices=0,
        authorization="host-simulated SQLite grants, same boot monotonic time, no real accounts",
        processes="fresh sender and independent Qt consumer via local pipe, separate read-only verification",
        sources={f.name:forge.sha(f) for f in (Path(__file__),WORKER,BASE/"qt_panel.py",BASE/"organ.py",
                  BASE/"signals.py",BASE/"perception.py",BASE/"hia_q38.py")},
        fixture_sha256=forge.sha(folder/"fixtures.json"),test_steps=len(log),steps=log,
        verified_panel_version=final["version"],ledger=list(final["ledger"].values()),
        outbox=final["outbox"],counterexample=worlds,
        counts=dict(applied=sum(v["op"]=="apply" for v in final["ledger"].values()),
                    compensated=sum(v["op"]=="undo" for v in final["ledger"].values()),
                    committed_clicks=sum(v["clicks"] for v in final["ledger"].values()),
                    sender_crashes=sum("sender_exit" in row for row in log),
                    consumer_crashes=sum("consumer_exit" in row for row in log),
                    counterexample_crashes=2,readonly_reopens=len(log)+4))


@contextmanager
def state_dir(path):
    if path is not None:
        path.mkdir(mode=0o700)
        yield path.resolve()
    else:
        with tempfile.TemporaryDirectory(prefix="qt_recover_trial_") as d:
            yield Path(d)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",type=Path,help="read-only inspection of a saved state directory")
    parser.add_argument("--root",type=Path)
    parser.add_argument("--field",type=Path)
    parser.add_argument("--elf",type=Path)
    parser.add_argument("--state",type=Path)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    if args.verify:
        result={}
        for case in ("main","blind_before","blind_after"):
            folder=args.verify/case
            snap=readonly_reopen(folder,7 if case=="main" else 0)
            for store in ("panel","outbox","opaque"):
                check(read(folder,store,"PRAGMA quick_check")==[("ok",)],"SQLite integrity")
            delivered=read(folder,"opaque","SELECT count(*) FROM delivered")[0][0]
            check(delivered==int(case=="blind_after"),"opaque counter")
            result[case]=dict(version=snap["version"],display=snap["display"],
                              local_digest=digest(snap),external_oracle_count=delivered)
        check(result["blind_before"]["local_digest"]==result["blind_after"]["local_digest"],"blind worlds")
        print(json.dumps(result,indent=2))
        raise SystemExit(0)
    check(all((args.root,args.field,args.elf,args.out)),"root, field, elf and out are required")
    check(not args.out.exists(),"new output required")
    with state_dir(args.state) as state:
        report=trial(args.root,args.field,args.elf,state)
    with args.out.open("x") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")
    print(report["counts"],flush=True)
