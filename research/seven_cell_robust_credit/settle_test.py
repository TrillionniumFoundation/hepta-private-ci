"""Recovery contract tests. No changes to the terminal runs or their ledgers."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

from cache_tasks import HERE,encoded,require
from settle_store import Store,prepare


def rejects(why,fn,*args):
    try:
        fn(*args)
    except ValueError as e:
        require(str(e)==why,"unrelated rejection")
        return
    raise AssertionError("accepted invalid record")


def state(folder):
    with closing(sqlite3.connect(folder/"ledger")) as db:
        return db.execute("SELECT * FROM settlement ORDER BY position").fetchall()


def stop(folder,pin,idx,line,kind,code):
    p = subprocess.run([sys.executable,"-B","-S",HERE/"settle_store.py","serve",folder,pin],
                       input=encoded([idx,line,kind]),capture_output=True,timeout=10)
    require((p.returncode,p.stdout,p.stderr)==(code,b"",b""),"stop")


def test(archive,native,root):
    prepare(archive,native,"clock",root)
    public = json.loads((root/"assignment").read_bytes())
    pin = public["pins"]["A"]
    folder = root/"A"
    ids = public["ids"][0]
    private = folder/"physical"
    a = f"S 0 0 {ids[0]} train read"
    wrong = f"S 0 0 {ids[0]} train abstain"
    b = f"S 0 1 {ids[1]} train read"
    other = f"S 0 3 {ids[3]} candidate read"
    rejects("wrong assignment",Store,folder,public["pins"]["B"])
    with closing(Store(folder,pin)) as actor:
        rejects("non-contiguous decision",actor.score,2,b)
        rejects("action identity",actor.score,0,b)
        rejects("action identity",actor.score,0,other)
        rejects("action identity",actor.score,0,a+" ")
        rejects("scope",actor.score,False,a)
        rejects("scope",actor.score,48,a)
    require(state(folder)==[] and not private.read_bytes(),"empty")
    stop(folder,pin,0,a,"intent",71)
    pending = [(0,a,None,None,None)]
    require(state(folder)==pending and not private.read_bytes(),"intent")
    with closing(Store(folder,pin)) as actor:
        rejects("different retry",actor.score,0,wrong)
        rejects("non-contiguous decision",actor.score,1,wrong)
    stop(folder,pin,0,a,"written",72)
    first = private.read_bytes()
    require(state(folder)==pending and len(first)==8,"uncommitted")
    stop(folder,pin,0,a,"committed",73)
    booked = state(folder)
    require(len(booked)==1 and booked[0][3:]==(1,20) and private.read_bytes()==first*2,"recover")
    with closing(Store(folder,pin)) as actor:
        rejects("different retry",actor.score,0,wrong)
        require(actor.score(0,a)==[booked[0][2],"cached"] and private.read_bytes()==first*2,"lost reply")
        require(actor.score(1,wrong)[1]=="new","other position")
    n = 8
    gate = Barrier(n,timeout=15)
    def worker(_):
        with closing(Store(folder,pin)) as actor:
            gate.wait()
            return actor.score(2,b)
    with ThreadPoolExecutor(max_workers=n) as pool:
        replies = list(pool.map(worker,range(n)))
    require(len({v[0] for v in replies})==1 and sum(v[1]=="new" for v in replies)==1,"concurrent")
    final = state(folder)
    require(len(final)==3 and sum(v[3] for v in final)==2 and len(private.read_bytes())==24,"single commit")
    with closing(Store(folder,pin)) as actor:
        require(actor.score(0,a)[1]=="cached","late retry")
        rejects("different retry",actor.score,0,wrong)
    # A distinct integer with the same absolute error must still fail the response commitment.
    data = folder/"current"
    _,_,rows = json.loads((folder/"questions").read_bytes())
    idx = next(i for i,(_,d,x,_) in enumerate(rows) if d and d<=x)
    prefix,d,x,digest = rows[idx]
    y = struct.unpack_from(">I",data.read_bytes(),idx*4)[0]
    alt = 2*x-y
    require(abs(x-alt)==d and alt!=y and sha256(struct.pack(">I",y)).hexdigest()==digest,"fixture")
    bad = root.parent/"other"
    prepare(archive,native,"clock",bad)
    with (bad/"A"/"current").open("r+b") as out:
        out.seek(4*idx)
        out.write(struct.pack(">I",alt))
    with closing(Store(bad/"A",pin)) as actor:
        for i in range(idx):
            actor.score(i,rows[i][0]+"abstain")
        rejects("response",actor.score,idx,prefix+"read")
    require(state(bad/"A")[-1][2:]==(None,None,None) and not (bad/"A"/"physical").read_bytes(),"bad response")
    require(state(folder)==final and len(private.read_bytes())==24,"unchanged")
    return dict(concurrent=n,committed=1,cached=n-1,crash_codes=[71,72,73],paid=2,completed_reads=3,
                refused=["phase pin","skip","question","role","whitespace","bool","scope","pending action",
                         "pending predecessor","completed action","stale change","reflected answer"])


if __name__=="__main__":
    os.umask(0o077)
    with TemporaryDirectory(prefix="settle-") as temp:
        print(json.dumps(test(*map(Path,sys.argv[1:]),Path(temp)/"sample"),sort_keys=True,indent=2))
