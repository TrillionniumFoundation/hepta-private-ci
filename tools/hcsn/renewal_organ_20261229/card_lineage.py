"""Version nodes have one parent, equal numerical arrays share a content object.

Only simulated offline demonstration records. No network, UI, real accounts or credentials.
"""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import json
import argparse
import card_field as f
import card_registry as reg
check=f.check


def init(db):
    with closing(sqlite3.connect(db)) as c,c:
        c.executescript("""
CREATE TABLE images(k TEXT PRIMARY KEY, raw TEXT NOT NULL);
CREATE TABLE nodes(id INTEGER PRIMARY KEY, parent INTEGER REFERENCES nodes(id), image TEXT REFERENCES images(k));
CREATE TABLE active(id INTEGER PRIMARY KEY CHECK(id=1), rev INTEGER NOT NULL, node INTEGER REFERENCES nodes(id));
CREATE TABLE observations(n INTEGER PRIMARY KEY, phrase TEXT NOT NULL, label INTEGER NOT NULL);
CREATE TABLE evidence(node INTEGER REFERENCES nodes(id), n INTEGER REFERENCES observations(n), PRIMARY KEY(node,n));
CREATE TABLE journal(rev INTEGER PRIMARY KEY, src INTEGER REFERENCES nodes(id), dst INTEGER REFERENCES nodes(id), mode TEXT NOT NULL);
""")
        w=f.parent()
        c.execute("INSERT INTO images VALUES(?,?)",(f.digest(w),reg.canonical(w)))
        c.execute("INSERT INTO nodes VALUES(0,NULL,?)",(f.digest(w),))
        c.execute("INSERT INTO active VALUES(1,0,0)")


def image(c,node):
    row=c.execute("""SELECT k,raw FROM images JOIN nodes ON k=image WHERE id=?""",(node,)).fetchone()
    check(row is not None,"image")
    return reg.from_disk(row[1],row[0])


def cursor(c):
    rev,node=c.execute("SELECT rev,node FROM active WHERE id=1").fetchone()
    return rev,node,image(c,node)


def read(db):
    with closing(sqlite3.connect(db)) as c:
        c.execute("BEGIN")
        return cursor(c)


def normalize(records):
    check(type(records) in (list,tuple) and 0<len(records)<=100,"observation count")
    unique={}
    for alias,number,outcome in records:
        check(type(number)==int and 0<=number<2**63 and type(outcome)==int and 1<=outcome<=7 and
              alias in f.EXTRA,"observation")
        item=(alias,number,outcome)
        check(unique.setdefault(number,item)==item,"conflicting observation ID")
    return tuple(unique[n] for n in sorted(unique))


def advance(db,engine,expected,records=None,interrupt=False):
    with closing(sqlite3.connect(db)) as c,c:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("BEGIN IMMEDIATE")
        token,origin,old=cursor(c)
        if type(expected)!=int or token!=expected:
            return "stale"
        if records is None:
            if not origin:
                return "root"
            dst=c.execute("SELECT parent FROM nodes WHERE id=?",(origin,)).fetchone()[0]
            image(c,dst)
            mode="revert"
        else:
            clean=normalize(records)
            for key,n,k in clean:
                obj=c.execute("SELECT phrase,label FROM observations WHERE n=?",(n,)).fetchone()
                if obj is not None and obj!=(key,k):
                    return "conflicting_evidence"
            child=f.propose(engine,old,clean)
            # No externally submitted tensor. The transaction constructs and then checks its own image.
            verdict=reg.verify(engine,old,child)
            if verdict!="accepted":
                return verdict
            sha=f.digest(child)
            c.execute("INSERT OR IGNORE INTO images VALUES(?,?)",(sha,reg.canonical(child)))
            dst=c.execute("INSERT INTO nodes(parent,image) VALUES(?,?)",(origin,sha)).lastrowid
            check(image(c,dst)==child,"content")
            for key,n,k in clean:
                c.execute("INSERT OR IGNORE INTO observations VALUES(?,?,?)",(n,key,k))
                c.execute("INSERT INTO evidence VALUES(?,?)",(dst,n))
            mode="advance"
        rev=token+1
        c.execute("INSERT INTO journal VALUES(?,?,?,?)",(rev,origin,dst,mode))
        c.execute("UPDATE active SET rev=?,node=? WHERE id=1",(rev,dst))
        if interrupt:
            raise InterruptedError("just before commit")
        return mode


def audit(db,engine):
    with closing(sqlite3.connect(db)) as c:
        c.execute("BEGIN")
        check(c.execute("PRAGMA integrity_check").fetchall()==[("ok",)] and
              c.execute("PRAGMA foreign_key_check").fetchall()==[],"sqlite")
        rows=c.execute("SELECT id,parent,image FROM nodes ORDER BY id").fetchall()
        states={}
        parents={}
        evidence_count=0
        for i,(node,src,key) in enumerate(rows):
            check(node==i,"node order")
            field=image(c,node)
            values=c.execute("""SELECT phrase,n,label FROM evidence JOIN observations USING(n)
                                 WHERE node=? ORDER BY n""",(node,)).fetchall()
            if not node:
                check(src is None and not values and field==f.parent(),"root")
            else:
                check(src in states and normalize(values)==tuple(values),"observations")
                old=states[src]
                check(f.propose(engine,old,values)==field and reg.verify(engine,old,field)=="accepted",
                      "recomputed update")
            parents[node]=src
            states[node]=field
            evidence_count+=len(values)
        current=0
        create={0}
        log=c.execute("SELECT rev,src,dst,mode FROM journal ORDER BY rev").fetchall()
        for i,(rev,old,new,mode) in enumerate(log,1):
            check(rev==i and old==current,"transition")
            if mode=="advance":
                check(new not in create and parents[new]==old,"parent")
                create.add(new)
            else:
                check(mode=="revert" and parents[old]==new,"reversion")
            current=new
        check(create==set(states) and cursor(c)==(len(log),current,states[current]),"active")
        linked={p for (p,) in c.execute("SELECT DISTINCT n FROM evidence")}
        check(linked=={p for (p,) in c.execute("SELECT n FROM observations")},"orphan record")
        images=c.execute("SELECT k,raw FROM images ORDER BY k").fetchall()
        check({k for k,_ in images}=={k for _,_,k in rows},"orphan weights")
        return dict(nodes=rows,journal=log,distinct_images=len(images),receipt_links=evidence_count,
                    unique_receipts=len(linked),active_node=current,active_digest=f.digest(states[current]))


def run():
    e=f.h.CarryAssembly()
    labels=(7,4,5,1,3,6,2,3,5,6,1,7,4,2)
    items=[(s,2*i+j,k) for i,(s,k) in enumerate(zip(f.EXTRA,labels)) for j in (0,1)]
    a,b=items[:14],items[14:]
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/"cards.db"
        init(db)
        starting=read(db)
        check(advance(db,e,0,[a[0],a[0]])=="no_gain","one receipt twice")
        bad=[(s,n,(k%7)+1) for s,n,k in a]
        check(advance(db,e,0,bad)=="incorrect_rule" and read(db)==starting,"wrong specification")
        try:
            advance(db,e,0,a,interrupt=True)
        except InterruptedError:
            check(read(db)==starting,"rollback")
        else:
            raise RuntimeError("no exception")
        check(advance(db,e,0,a)=="advance","A")
        check(advance(db,e,1,bad)=="conflicting_evidence","reused ID")
        check(advance(db,e,1,b)=="advance","AB")
        ab=read(db)
        check(advance(db,e,2)==advance(db,e,3)=="revert","return to root")
        check(read(db)[2]==starting[2] and advance(db,e,0,b)=="stale","ABA")
        check(advance(db,e,4,b)==advance(db,e,5,a)=="advance","BA")
        ba=read(db)
        check(ab[1]!=ba[1] and ab[2]==ba[2],"shared image")
        check(advance(db,e,6)=="revert","BA to B")
        check(read(db)[2]==f.propose(e,f.parent(),b),"wrong previous generation")
        check(advance(db,e,7,a)=="advance","BA second node")
        log=audit(db,e)
        check(log["distinct_images"]==4 and len(log["nodes"])==6,"content count")
        # Corrupt only this private test ledger after saving the clean summary.
        with closing(sqlite3.connect(db)) as c,c:
            c.execute("DELETE FROM evidence WHERE node=1 AND n=0")
        try:
            audit(db,e)
        except ValueError as err:
            check(str(err)=="recomputed update","dropped observation")
        else:
            raise ValueError("missing evidence accepted")
    log.update(calls=e.calls,synthetic=True,production_admission=False,service_actions=0,
               content_equal=True,two_paths=True,missing_receipt_detected=True,stale_rejected=True)
    return log


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
