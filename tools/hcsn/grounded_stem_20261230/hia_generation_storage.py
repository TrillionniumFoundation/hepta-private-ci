"""Single-writer local experiment. Each accepted edit or compensating restore appends one row."""
import json
import os
import sqlite3
from contextlib import closing
if __package__:
    from . import hia_generation_logic as l, hia_generation_schedule as scenarios
else:
    import hia_generation_logic as l, hia_generation_schedule as scenarios


def connect(path,fresh=False):
    if fresh:
        with path.open("xb"):
            pass
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=rw",uri=True,isolation_level=None,timeout=5)
    try:
        l.need(db.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",),"journal")
        db.execute("PRAGMA synchronous=FULL")
        l.need(db.execute("PRAGMA synchronous").fetchone()==(2,),"synchronous")
        db.execute("PRAGMA temp_store=MEMORY")
        return db
    except BaseException:
        db.close()
        raise


def init(path,core,plan):
    with closing(connect(path,True)) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE meta (origin TEXT NOT NULL)")
        db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY,body TEXT NOT NULL)")
        db.execute("INSERT INTO meta VALUES (?)",(l.origin(core,plan),))
        db.execute("COMMIT")


def recover(db,core,plan,anchor,pending):
    l.need(db.in_transaction,"transaction required")
    l.need(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"sqlite")
    root=l.origin(core,plan)
    l.need(db.execute("SELECT * FROM meta").fetchall()==[(root,)],"identity")
    rows=[]
    for i,(seq,body) in enumerate(db.execute("SELECT seq,body FROM events ORDER BY seq"),1):
        item=json.loads(body)
        l.need(i==seq and l.canon(item)==body,"canonical chain")
        rows.append(item)
    head,history,seen=l.validate(core,plan,rows)
    mode="at_anchor"
    if head!=anchor:
        l.need(pending is not None and rows and (rows[-2][3] if len(rows)>1 else root)==anchor,
               "anchor")
        kind,data=scenarios.proposal(plan,history[:-1],pending)
        l.need([kind,data]==rows[-1][:2],"unacknowledged request")
        mode="exact_pending"
    return head,history,seen,mode


def announce(obj):
    print(l.canon(obj),flush=True)


def session(path,core,plan,anchor,pending,stage,run,read):
    phase,commands=scenarios.STAGES[stage]
    if stage==0:
        init(path,core,plan)
    with closing(connect(path)) as db:
        db.execute("BEGIN IMMEDIATE")
        head,history,seen,mode=recover(db,core,plan,anchor,pending)
        opened=history[-1]
        outputs=read(opened)
        before=head
        notes=[]
        for spec in commands:
            live=history[-1]
            method,data=scenarios.proposal(plan,history,spec)
            key=l.fp([method,data])
            duplicate=key in seen
            answer=run(method,live,data)
            ticks=answer.pop("ticks")
            l.need(answer==l.judge(plan,live,method,data),"host verification")
            l.need(not duplicate or (live==answer["state"] and answer["status"]=="stale"),"duplicate")
            notes.append(dict(spec=spec,kind=method,request=l.fp(data),answer=answer,
                              duplicate=duplicate,ticks=ticks))
            if answer["status"]!="apply":
                l.need(live==answer["state"],"rejection mutated state")
                continue
            head=l.receipt(l.origin(core,plan),head,method,data,answer)
            row=[method,data,answer,head]
            db.execute("INSERT INTO events(seq,body) VALUES (?,?)",(len(history),l.canon(row)))
            history.append(answer["state"])
            seen.add(key)
        info=dict(stage=stage,phase=phase,core=core,opened=opened,recovery=mode,before=before,
                  rows=notes,proposed=history[-1],candidate_head=head,sweep=outputs)
        if phase in ("before","after"):
            # Diagnostic written before COMMIT. Its contents are never used as an acknowledgement.
            announce(info)
        if phase=="before":
            os._exit(73)
        db.execute("COMMIT")
        if phase=="after":
            os._exit(74)
    announce(info)


def bad_databases(path,core,plan,anchor):
    faults=[]
    def test(which,sql,expected):
        copy=path.with_name(which+".db")
        with closing(connect(path)) as source, closing(connect(copy,True)) as db:
            source.backup(db)
            db.execute(sql)
            db.execute("BEGIN IMMEDIATE")
            try:
                recover(db,core,plan,anchor,None)
            except ValueError as exc:
                l.need(str(exc)==expected,"wrong failure")
                faults.append([which,str(exc)])
            else:
                raise ValueError("invalid recovery")
    test("suffix","DELETE FROM events WHERE seq=11","anchor")
    test("gap","DELETE FROM events WHERE seq=4","canonical chain")
    test("root","UPDATE meta SET origin='0'","identity")
    test("body","UPDATE events SET body=body||' ' WHERE seq=1","canonical chain")
    test("repeat","UPDATE events SET body=(SELECT body FROM events WHERE seq=1) WHERE seq=2","journal vote")
    return faults
