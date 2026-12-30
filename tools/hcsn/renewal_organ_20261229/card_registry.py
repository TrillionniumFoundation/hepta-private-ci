"""Offline lineage under an independent acceptance table for a closed prefix grammar.

Run 'python card_registry.py' from the card package. No system app is opened.
"""
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
from tempfile import TemporaryDirectory
import argparse
import card_field as f

check=f.check
# The acceptance table is local specification, never a proposal source.
SPEC=(("add song","添加歌曲","include track","加进歌单"),
      ("book restaurant","预订餐厅","reserve table","预定餐位"),
      ("get weather","查询天气","look up weather","查当地天气"),
      ("play music","播放音乐","listen to","听歌"),
      ("rate book","图书评分","score this book","给书打分"),
      ("find artwork","查找作品","look for art","搜索画作"),
      ("movie times","电影场次","screening schedule","找电影排期"))
EXPECTED={k:i+1 for i,row in enumerate(SPEC) for k in row}


def canonical(field):
    return json.dumps(field,separators=(',',':'))


def from_disk(v,expected):
    field=tuple(tuple(tuple(r) for r in layer) for layer in json.loads(v))
    check(len(field)==5 and all(len(layer)==20 for layer in field)
          and all(len(r)==5 and all(type(z)==int for z in r) for layer in field for r in layer)
          and canonical(field)==v and f.digest(field)==expected,"field image")
    return field


def active(conn):
    generation,key,data=conn.execute("""SELECT token,version,image FROM current
                              JOIN versions ON current.version=versions.key WHERE id=1""").fetchone()
    return generation,from_disk(data,key)


def initial(path):
    parent=f.parent()
    with closing(sqlite3.connect(path)) as conn,conn:
        conn.executescript("""
            CREATE TABLE versions(key TEXT PRIMARY KEY,base TEXT,image TEXT NOT NULL);
            CREATE TABLE current(id INTEGER PRIMARY KEY CHECK(id=1),token INTEGER,version TEXT);
            CREATE TABLE journal(t INTEGER PRIMARY KEY,source TEXT,target TEXT,reason TEXT);""")
        conn.execute("INSERT INTO versions VALUES(?,NULL,?)",(f.digest(parent),canonical(parent)))
        conn.execute("INSERT INTO current VALUES(1,0,?)",(f.digest(parent),))


def read(path):
    with closing(sqlite3.connect(path)) as c:
        check(c.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"file")
        return active(c)


def verify(engine,old,new):
    check(set(EXPECTED)==set(f.KEYS),"coverage")
    votes={k:f.classify(engine,new,k) for k in f.KEYS}
    oldvotes={k:f.classify(engine,old,k) for k in f.KEYS}
    if any(v and votes[k]!=v for k,v in oldvotes.items()):
        return "changed_existing_rule"
    if any(v not in (0,EXPECTED[k]) for k,v in votes.items()):
        return "incorrect_rule"
    if not any(v and not oldvotes[k] for k,v in votes.items()):
        return "no_gain"
    if f.compile_field({k:v for k,v in votes.items() if v})!=new:
        return "noncanonical"
    return "accepted"


def transaction(path,engine,token,candidate=None,interrupt=False):
    with closing(sqlite3.connect(path)) as c,c:
        c.execute("BEGIN IMMEDIATE")
        t,old=active(c)
        if t!=token:
            return 'stale'
        src=f.digest(old)
        if candidate is None:
            row=c.execute("SELECT base FROM versions WHERE key=?",(src,)).fetchone()
            if row[0] is None:
                return 'root'
            dst=row[0]
            from_disk(c.execute("SELECT image FROM versions WHERE key=?",(dst,)).fetchone()[0],dst)
            reason='reverted'
        else:
            reason=verify(engine,old,candidate)
            if reason!='accepted':
                return reason
            dst=f.digest(candidate)
            c.execute("INSERT OR IGNORE INTO versions VALUES(?,?,?)",(dst,src,canonical(candidate)))
            # A known version can only re-enter this lineage from its recorded parent.
            row=c.execute("SELECT base,image FROM versions WHERE key=?",(dst,)).fetchone()
            check(row==(src,canonical(candidate)),"lineage collision")
        c.execute("UPDATE current SET token=?,version=? WHERE id=1",(t+1,dst))
        c.execute("INSERT INTO journal VALUES(?,?,?,?)",(t+1,src,dst,reason))
        if interrupt:
            raise InterruptedError("before commit")
        return reason


def research(output=None):
    eng=f.h.CarryAssembly()
    old=f.parent()
    labels=(7,4,5,1,3,6,2,3,5,6,1,7,4,2)
    records=[(k,2*i+j,v) for i,(k,v) in enumerate(zip(f.EXTRA,labels)) for j in (0,1)]
    # First two consistent observations on the same unseen alias are wrong.
    poison=[(key,i,(v%7)+1 if i<2 else v) for key,i,v in records]
    wrong=f.propose(eng,old,poison)
    check(f.classify(eng,wrong,f.EXTRA[0])!=EXPECTED[f.EXTRA[0]],"negative fixture")
    first=f.propose(eng,old,records[:14])
    second=f.propose(eng,first,records[14:])
    check(second==f.propose(eng,old,records),"disjoint commutation")
    with TemporaryDirectory() as folder:
        path=Path(folder)/"active.sqlite"
        initial(path)
        check(transaction(path,eng,0,wrong)=="incorrect_rule" and read(path)==(0,old),"wrong admitted")
        check(transaction(path,eng,0,old)=="no_gain","no change")
        for i,field in enumerate((first,second)):
            before=read(path)
            try:
                transaction(path,eng,i,field,interrupt=True)
            except InterruptedError:
                check(read(path)==before,"partial transition")
            else:
                raise ValueError("fault not injected")
            check(transaction(path,eng,i,field)=="accepted" and read(path)==(i+1,field),"promotion")
        check(transaction(path,eng,2,old)=="changed_existing_rule","regression")
        check(transaction(path,eng,2)=="reverted" and read(path)==(3,first),"rollback one")
        check(transaction(path,eng,1,second)=="stale","stale lineage")
        check(transaction(path,eng,3)=="reverted" and read(path)==(4,old),"rollback two")
        check(transaction(path,eng,4)=="root","root")
        check(transaction(path,eng,4,first)=="accepted" and read(path)==(5,first),"reinstall one")
        check(transaction(path,eng,5,second)=="accepted" and read(path)==(6,second),"reinstall two")
        with closing(sqlite3.connect(path)) as cx:
            log=cx.execute("SELECT t,source,target,reason FROM journal ORDER BY t").fetchall()
            check(len(log)==6 and all(log[i][1]==log[i-1][2] for i in range(1,len(log))),"history")
    receipt=dict(calls=eng.calls,approved_by_spec=28,versions=[f.digest(u) for u in (old,first,second)],
                 poison_rejected=True,stale_rejected=True,no_gain_rejected=True,
                 regressions_rejected=True,reverted=2,precommit_exceptions=2,history=log,
                 artificial_feedback=True,all_at_once_equal=True,production_admission=False)
    if output is not None:
        with output.open("x") as stream:
            json.dump(dict(lexicon=f.KEYS,field_images=[old,first,second],receipt=receipt),stream,
                      separators=(",",":"),sort_keys=True)
            stream.write("\n")
    return receipt


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--export",type=Path)
    print(json.dumps(research(ap.parse_args().export),indent=2,sort_keys=True))
