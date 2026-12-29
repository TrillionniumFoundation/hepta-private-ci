"""Fresh HIA projections, transactional replay, process death and writer conflicts."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
from store import (Control, Store, OBSERVER, PIN, EXPECTED, HERE, bootstrap,
                   command, canonical, require, sha)
from run import BASE, DATA, RELEASE, SIZES, TAG, encoded, inputs


def frames(size,tmp,x,labels):
    sys.path.insert(0,str(BASE))
    from infer import verified_model
    from native import Native
    from shadow import Readout
    from stem import digest
    table=json.loads((BASE/"RELEASE.json").read_bytes())["files"]
    for leaf in ("ci_prior.npz","transfer.json"):
        file=f"results/{size}/{leaf}"
        raw=(BASE/file).read_bytes()
        require(table[file]==[len(raw),sha(raw)],"generation pin")
    model=verified_model(size)
    edited=verified_model(size,"ci")
    op=Native(tmp)
    head=Readout(tmp)
    data=json.loads((BASE/DATA).read_bytes())
    index=[r["repo"]+"@"+r["sha"] for r in data]
    items={s:dict(label=l,events={}) for s,l in zip(index,labels,strict=True)}
    require(len(items)==len(data)==130,"source identity")
    state=None
    for tick in (1,2):
        keys,state=model.run(x[:,tick-1:tick],state=state,native=op)
        for gen,m in enumerate((model,edited) if tick==2 else (model,),1):
            scores=head(keys[:,0],m.head)
            for i,row in enumerate(scores):
                scope=(i+1,gen,tick)
                value=(bytes.fromhex(RELEASE)+size.encode()+bytes.fromhex(digest(m.head))+
                       encoded([*scope,TAG])+x[i,:tick].tobytes()+state[:,:,i].tobytes()+
                       row.astype("<i8").tobytes())
                h=struct.unpack("<4Q",sha256(value).digest())
                frame=[*scope,*h,TAG,*row.reshape(-1).tolist()]
                mask=sum(1<<j for j,b in enumerate(x[i,tick-1,16:20]) if b)
                items[index[i]]["events"][f"{gen}.{tick}"]=dict(frame=frame,mask=mask)
    require(digest(state)==EXPECTED["results"][size]["terminal_sha256"],"changed body")
    return items,dict(recurrence=op.report,readout=head.report,terminal=digest(state))


def feedback(owner,src,op_id):
    ticket,candidate,g,t=owner.pending(src)
    return command(op_id,"feedback",src,g,t,observer=OBSERVER,ticket=ticket,
                   candidate=candidate,outcome=int(owner.items[src]["label"]==candidate))


def deny(owner,q,why):
    before=owner.db.total_changes,owner.hia.routes,owner.hia.feedback
    try:
        owner.submit(q)
    except ValueError as e:
        require(str(e)==why,f"unexpected rejection {e}")
    else:
        raise AssertionError("invalid request accepted")
    require(before==(owner.db.total_changes,owner.hia.routes,owner.hia.feedback),"rejection effect")


def counts(db):
    return dict(db.execute("SELECT status,count(*) FROM tickets GROUP BY status"))


def replay(size,folder,k,items,root):
    path=folder/"normal.sqlite"
    bootstrap(path,items,root)
    original=EXPECTED["results"][size]
    begin=k.routes,k.feedback
    retries=alternate=0
    outputs=[]
    for tick in (1,2):
        with Store(path,items,root,k) as owner:
            for i,src in enumerate(items):
                q=command(f"r{tick}-{i}","route",src,1,tick)
                first=owner.submit(q)
                require(owner.submit(q)==dict(first,duplicate=True),"route retry")
                retries+=1
                row=owner.pending(src)
                outputs.append(row[1] if row else 4)
                if row:
                    f=feedback(owner,src,f"o{tick}-{i}")
                    receipt=owner.submit(f)
                    require(owner.submit(f)==dict(receipt,duplicate=True),"feedback retry")
                    retries+=1
                    deny(owner,dict(f,op_id=f"extra-{tick}-{i}"),"not pending")
                    alternate+=1
    require(outputs==original["prefix_predictions"]+original["final_predictions"],"route drift")
    with Store(path,items,root,k) as cold:
        db=cold.db
        stats=counts(db)
        operations=db.execute("SELECT count(*) FROM operations").fetchone()[0]
        count,unique,positive=db.execute(
            "SELECT count(*),count(DISTINCT ticket),sum(outcome) FROM observations").fetchone()
        require(count==unique==alternate==stats["settled"]==k.feedback-begin[1],"exact observation")
        require(k.routes-begin[0]==260 and operations==260+count==retries,"retry count")
        require(not any(cold.pending(s) for s in items),"uncharged")
        return dict(frames=len(outputs),streams=len(items),operations=operations,
                    tickets=stats,matched_prefix=positive,hia_routes=k.routes-begin[0],
                    hia_settles=k.feedback-begin[1],
                    observations=count,exact_retries=retries,distinct_id_rejected=alternate,
                    host_effects=0,third_party_observations=0)


def die_or_wait(folder,mode,root):
    items=json.loads((folder/"catalog.json").read_bytes())
    q=json.loads((folder/"input.json").read_bytes())
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        with Store(folder/"faults.sqlite",items,root,Control(tmp)) as owner:
            def hook(where):
                if mode==where:
                    os._exit(71 if where=="before" else 72)
                if mode=="race" and where=="before":
                    print("writer ready",flush=True)
                    require(sys.stdin.readline()=="release\n","bad release")
            reply=owner.submit(q,test_hook=hook)
            print(json.dumps(reply),flush=True)


def launch(folder,root,q,mode):
    (folder/"input.json").write_bytes(canonical(q))
    args=[sys.executable,"-B",str(Path(__file__).resolve()),"--child",str(folder),mode,root]
    if mode=="race":
        return subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    p=subprocess.run(args,timeout=40)
    require(p.returncode=={"before":71,"after":72}[mode],"crash point")


def recovery(folder,items,root,k,preset):
    (folder/"catalog.json").write_bytes(canonical(items))
    path=folder/"faults.sqlite"
    bootstrap(path,items,root)
    # Exercise invalidation with a real alternative proposal at the following tick.
    expected=EXPECTED["results"][preset]
    first=[s for s,p,f in zip(items,expected["prefix_predictions"],
                              expected["final_predictions"],strict=True) if p<4 and f<4]
    require(len(first)>=5,"lifecycle fixtures")
    src,other,upgrade,revoke,advanced=first[:5]
    with Store(path,items,root,k) as owner:
        for j,s in enumerate(first[:5]):
            owner.submit(command(f"r{j}","route",s,1,1))
        f=feedback(owner,src,"observation")
        deny(owner,dict(f,source="unknown"),"unknown source")
        deny(owner,dict(f,observer="other"),"unknown observer")
        deny(owner,dict(f,outcome=1-f["outcome"]),"outcome mismatch")
        deny(owner,dict(f,outcome=True),"feedback schema")
        deny(owner,dict(f,source=other),"not pending")
        deny(owner,dict(f,candidate=(f["candidate"]+1)%4),"not pending")
        deny(owner,dict(f,op_id="r0"),"conflicting retry")
    launch(folder,root,f,"before")
    with Store(path,items,root,k) as owner:
        require(owner.pending(src)[0]==f["ticket"] and counts(owner.db)=={"pending":5},"rollback")
        require(owner.db.execute("SELECT count(*) FROM observations").fetchone()==(0,),"phantom")
    launch(folder,root,f,"after")
    with Store(path,items,root,k) as owner:
        prior_count=k.feedback
        result=owner.submit(f)
        require(result["duplicate"] and k.feedback==prior_count and owner.pending(src) is None,
                "lost ACK")
        deny(owner,dict(f,op_id="late"),"not pending")
        deny(owner,dict(f,outcome=1-f["outcome"]),"conflicting retry")
        race=feedback(owner,other,"race")
    # The child holds a real SQLite write transaction after HIA and before COMMIT.
    with Store(path,items,root,k,timeout=0) as owner:
        with launch(folder,root,race,"race") as child:
            try:
                require(child.stdout.readline()=="writer ready\n","writer barrier")
                require(owner.pending(other) is not None,"dirty read")
                before=k.feedback
                try:
                    owner.submit(dict(race,op_id="contender"))
                except sqlite3.OperationalError as e:
                    require(e.sqlite_errorcode==sqlite3.SQLITE_BUSY,"writer failure")
                else:
                    raise AssertionError("concurrent write")
                require(k.feedback==before,"busy dispatch")
                child.stdin.write("release\n")
                child.stdin.flush()
                receipt=json.loads(child.stdout.readline())
                require(child.wait(timeout=15)==0,"race child")
            finally:
                if child.poll() is None:
                    child.kill()
        deny(owner,dict(race,op_id="contender"),"not pending")
        require(owner.submit(race)==dict(receipt,duplicate=True),"race retry")
        old=feedback(owner,upgrade,"old-gen")
        owner.submit(command("upgrade","upgrade",upgrade,1,1))
        require(owner.pending(upgrade) is None,"old generation survived")
        deny(owner,old,"stale generation")
        deny(owner,dict(old,generation=2),"not pending")
        owner.submit(command("next","route",upgrade,2,2))
        require(owner.pending(upgrade) is not None,"missing new generation")
        deny(owner,dict(old,generation=2,tick=2),"not pending")
        owner.submit(feedback(owner,upgrade,"new-gen"))
        prior=feedback(owner,revoke,"prior")
        owner.submit(command("withdraw","revoke",revoke,1,1))
        deny(owner,prior,"revoked")
        deny(owner,command("withdrawn","route",revoke,1,2),"revoked")
        historical=owner.submit(command("r3","route",revoke,1,1))
        require(historical["duplicate"] and set(historical)=={"duplicate","receipt"} and
                owner.pending(revoke) is None,"re-exposed ticket")
        late=feedback(owner,advanced,"late-step")
        owner.submit(command("advance","route",advanced,1,2))
        deny(owner,late,"stale tick")
        deny(owner,dict(late,tick=2),"not pending")
        owner.submit(command("end","revoke",advanced,1,2))
    with Store(path,items,root,k) as cold:
        status=counts(cold.db)
        require(status.get("pending",0)==0 and all(status.get(n,0)>=1 for n in
                ("upgraded","advanced","revoked")),"final lifecycle")
        require(status==dict(settled=3,upgraded=1,advanced=1,revoked=2),"lifecycle counts")
        # Mutate a disposable backup only. SQLite quick_check alone cannot detect the change.
        backup=folder/"tamper.sqlite"
        replica=sqlite3.connect(backup)
        try:
            cold.db.backup(replica)
            blob=replica.execute("SELECT payload FROM tickets WHERE id=?",(f["ticket"],)).fetchone()[0]
            altered=blob[:24]+bytes([blob[24]^1])+blob[25:]
            replica.execute("UPDATE tickets SET payload=? WHERE id=?",(altered,f["ticket"]))
            replica.commit()
        finally:
            replica.close()
        for target,catalog,why in ((backup,items,"ticket identity"),(path,{},"catalog pin")):
            try:
                with Store(target,catalog,root,k):
                    raise AssertionError("corrupt input admitted")
            except ValueError as e:
                require(str(e)==why,"wrong recovery rejection")
        return dict(rejected_corrupt_ticket=True,rejected_wrong_catalog=True,
                    new_generation_consumed=True,
                    exit_before_commit=71,exit_after_commit=72,writer_conflict="SQLITE_BUSY",
                    dirty_read=False,lost_ack_receipt=result["receipt"],statuses=status,
                    stale_generation_rejected=True,revoked_source_rejected=True,
                    stale_step_rejected=True,unknown_source_and_observer_rejected=True,
                    distinct_id_retry_rejected=True,exact_retry_digest_only=True)


def main():
    x,labels,fixture=inputs(SIZES)
    reports={}
    with tempfile.TemporaryDirectory() as d:
        k=Control(d)
        for preset in SIZES:
            folder=Path(d)/preset
            folder.mkdir()
            items,info=frames(preset,folder,x,labels)
            root=sha(canonical(items))
            info.update(catalog_sha256=root,replay=replay(preset,folder,k,items,root))
            if preset=="0.1B":
                info["adversarial"]=recovery(folder,items,root,k,preset)
            reports[preset]=info
        print(json.dumps(dict(authority="DENY_ALL",external_actions=0,third_party_observations=0,
              sqlite=sqlite3.sqlite_version,observer=OBSERVER,control_source=PIN,fixture=fixture,
              files={n:sha((HERE/n).read_bytes()) for n in ("store.py","test_store.py")},
              kernel=k.info,runs=reports),sort_keys=True,indent=2))


if __name__=="__main__":
    if sys.argv[1:2]==["--child"]:
        die_or_wait(Path(sys.argv[2]),sys.argv[3],sys.argv[4])
    else:
        main()
