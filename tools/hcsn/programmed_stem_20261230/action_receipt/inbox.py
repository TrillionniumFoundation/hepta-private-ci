"""A private SQLite inbox. Drafts are not released records. Never accepts SQL from the task."""
from contextlib import closing
from pathlib import Path
from source import VERSION,db
from hashlib import sha256
import json

SCHEMA="""
CREATE TABLE archive(id INTEGER PRIMARY KEY, verdict TEXT, seconds INTEGER);
INSERT INTO archive VALUES(1,'prior_good',71),(2,'prior_error',74);
CREATE TRIGGER archive_update BEFORE UPDATE ON archive BEGIN SELECT RAISE(ABORT,'historical'); END;
CREATE TRIGGER archive_delete BEFORE DELETE ON archive BEGIN SELECT RAISE(ABORT,'historical'); END;
CREATE TABLE rules(slot INTEGER PRIMARY KEY,version INTEGER,allowed INTEGER);
CREATE TABLE draft(slot INTEGER PRIMARY KEY,q INTEGER,pid INTEGER,record INTEGER,v INTEGER,
                   start INTEGER,stop INTEGER,seconds INTEGER);
CREATE TABLE inbox(slot INTEGER PRIMARY KEY,q INTEGER,pid INTEGER,record INTEGER,v INTEGER,
                   start INTEGER,stop INTEGER,seconds INTEGER);
CREATE TABLE seen(slot INTEGER PRIMARY KEY);
CREATE TABLE journal(i INTEGER PRIMARY KEY,slot INTEGER,phase TEXT);
"""


def require(ok):
    if not ok:raise AssertionError("storage invariant")


def init(file,cases):
    with closing(db(file)) as con, con:
        con.executescript(SCHEMA)
        con.executemany("INSERT INTO rules VALUES(?,?,?)",((t,VERSION,int(k!="forbidden")) for t,k,*_ in cases))


def note(c,t,phase):
    c.execute("INSERT INTO journal(slot,phase) VALUES(?,?)",(t,phase))


def read(con,slot):
    return con.execute("SELECT * FROM inbox WHERE slot=?",(slot,)).fetchone()


def authorized(con,t):
    return con.execute("SELECT version,allowed FROM rules WHERE slot=?",(t,)).fetchone()==(VERSION,1)


def draft(c,row):
    with c:
        c.execute("BEGIN IMMEDIATE")
        require(authorized(c,row[0]) and row[4]==VERSION)
        c.execute("INSERT INTO draft VALUES(?,?,?,?,?,?,?,?)",row)
        note(c,row[0],"draft")


def intervene(c,t,k):
    with c:
        if k=="revoke":c.execute("UPDATE rules SET allowed=0 WHERE slot=?",(t,))
        if k=="rotate":c.execute("UPDATE rules SET version=version+1 WHERE slot=?",(t,))
        if k=="stage_damage":c.execute("UPDATE draft SET seconds=seconds+1 WHERE slot=?",(t,))
        if k=="stage_loss":c.execute("DELETE FROM draft WHERE slot=?",(t,))


def release(c,row,reply):
    t=row[0]
    with c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT slot FROM seen WHERE slot=?",(t,)).fetchone():
            note(c,t,"replay")
            return "replay"
        present=c.execute("SELECT * FROM draft WHERE slot=?",(t,)).fetchone()
        if not authorized(c,t):why="authorization_changed"
        elif present!=row:why="missing_or_changed_draft"
        elif len(reply)!=1 or reply[0]!=(*row,row[7],0):why="bad_return"
        else:
            c.execute("INSERT INTO inbox SELECT * FROM draft WHERE slot=?",(t,))
            c.execute("INSERT INTO seen VALUES(?)",(t,))
            why="released"
        c.execute("DELETE FROM draft WHERE slot=?",(t,))
        note(c,t,why)
        return why


def withdraw(c,row):
    with c:
        c.execute("BEGIN IMMEDIATE")
        deleted=c.execute("""DELETE FROM inbox WHERE slot=? AND q=? AND pid=? AND record=?
                  AND v=? AND start=? AND stop=? AND seconds=?""",row).rowcount
        note(c,row[0],"retracted" if deleted else "newer_preserved")
        return bool(deleted)


def after(c,reader,k,row,reply):
    t=row[0]
    if k=="ack_lost":require(release(c,row,reply)=="replay")
    if k=="published_damage":
        with c:
            c.execute("UPDATE inbox SET seconds=seconds+1 WHERE slot=?",(t,))
            note(c,t,"fault_injected")
    actual=read(reader,t)
    if actual!=row:
        require(actual is not None and actual[:7]==row[:7] and withdraw(c,actual))
        require(read(reader,t) is None)
        return "visible_corruption_retracted"
    if k=="undo":
        require(withdraw(c,row) and read(reader,t) is None)
        require(release(c,row,reply)=="replay")
        return "undone"
    if k=="successor":
        with c:
            c.execute("UPDATE rules SET version=version+1 WHERE slot=?",(t,))
            c.execute("UPDATE inbox SET v=v+1 WHERE slot=?",(t,))
            note(c,t,"other_version")
        require(not withdraw(c,row))
        require(read(reader,t)==(*row[:4],VERSION+1,*row[5:]))
        return "newer_preserved"
    require(authorized(reader,t))
    return "received"


def audit(c):
    hist=c.execute("SELECT * FROM archive ORDER BY id").fetchall()
    require(hist==[(1,"prior_good",71),(2,"prior_error",74)])
    require(not c.execute("SELECT 1 FROM draft").fetchone())
    require(c.execute("PRAGMA integrity_check").fetchone()==('ok',))
    log=c.execute("SELECT * FROM journal ORDER BY i").fetchall()
    counts={}
    for _,_,phase in log:counts[phase]=counts.get(phase,0)+1
    return dict(history=hist,terminal_drafts=0,integrity=True,phases=counts,
                log=sha256(json.dumps(log,separators=(',',':')).encode()).hexdigest(),
                remaining=c.execute("SELECT count(*) FROM inbox").fetchone()[0])
