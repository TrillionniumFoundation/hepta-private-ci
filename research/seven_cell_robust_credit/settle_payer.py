"""A read owner with a separate durable response. Only this process opens the paid file."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from cache_tasks import HERE,PRICE,encoded,require
import settle_proxy
import settle_service
from settle_store import READ,WORD,connect,serve,token

THIS = HERE/"settle_payer.py"
STOPS = {"read":81,"reply":82}


def initialise(folder,pin):
    require(not (folder/"debits").exists() and pin==token((folder/"questions").read_bytes()),"setup")
    with closing(connect(folder/"debits")) as db:
        db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE origin (pin TEXT NOT NULL);
            CREATE TABLE response (
                position INTEGER PRIMARY KEY, action TEXT NOT NULL, value INTEGER NOT NULL,
                price INTEGER NOT NULL, replies INTEGER NOT NULL CHECK(replies>0)
            );
        """)
        db.execute("INSERT INTO origin VALUES (?)",(pin,))
        db.commit()


def supply(folder,pin,index,action,stop):
    require((folder/"debits").is_file() and stop in ("",*STOPS),"provider")
    info = (folder/"questions").read_bytes()
    require(token(info)==pin,"pin")
    _,phase,questions = json.loads(info)
    require(phase==folder.name and type(index)==int and 0<=index<len(questions),"position")
    prefix,err,x,commitment = questions[index]
    require(action==prefix+"read","non-read")
    with closing(sqlite3.connect((folder/"ledger").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        require(db.execute("SELECT pin FROM identity").fetchall()==[(pin,)],"ledger")
        line = db.execute("SELECT action,paid FROM settlement WHERE position=?",(index,)).fetchone()
        require(line is not None and line[0]==action and line[1] in (None,1),"no read intent")
    with closing(connect(folder/"debits")) as db:
        db.execute("BEGIN IMMEDIATE")
        require(db.execute("SELECT pin FROM origin").fetchall()==[(pin,)],"debit source")
        old = db.execute("SELECT action,value,price FROM response WHERE position=?",(index,)).fetchone()
        if old is None:
            require(line[1] is None,"missing paid record")
            with (folder/"current").open("rb") as data:
                y = WORD.unpack(os.pread(data.fileno(),WORD.size,WORD.size*index))[0]
            require(token(WORD.pack(y))==commitment and abs(x-y)==err,"provider response")
            with (folder/"physical").open("ab",buffering=0) as log:
                require(log.write(READ.pack(index,y))==READ.size,"physical log")
                os.fsync(log.fileno())
            db.execute("INSERT INTO response VALUES (?,?,?,?,1)",(index,action,y,PRICE))
            if stop=="read":
                os._exit(STOPS[stop])
        else:
            prior,y,fee = old
            require(prior==action and fee==PRICE and token(WORD.pack(y))==commitment,"stored response")
            db.execute("UPDATE response SET replies=replies+1 WHERE position=?",(index,))
        db.commit()
        if stop=="reply":
            os._exit(STOPS[stop])
        return [pin,index,action,y,old is not None]


def ask(folder,pin,index,action,stop=""):
    result = subprocess.run([sys.executable,"-B","-S",THIS,"supply",folder,pin],
                            input=encoded([index,action,stop]),capture_output=True,timeout=20)
    if stop:
        require(result.returncode==STOPS[stop] and not result.stderr and not result.stdout,"provider stop")
        return None
    require(result.returncode==0 and not result.stderr,"payment")
    p,i,word,value,cached = json.loads(result.stdout)
    require([p,i,word]==[pin,index,action] and type(value)==int and type(cached)==bool,"identity")
    return value,cached


class Scorer(settle_proxy.Scorer):
    def __init__(self,folder,pin):
        super().__init__(folder,pin)
        self.args = [sys.executable,"-B","-S",THIS,"score",folder,pin]


def broker(root,address,case):
    public = json.loads((root/"assignment").read_bytes())
    for phase,pin in public["pins"].items():
        initialise(root/phase,pin)
    settle_proxy.serve(root,address,case,Scorer)


if __name__=="__main__":
    os.umask(0o077)
    command,*args = sys.argv[1:]
    if command=="score":
        folder,pin = Path(args[0]),args[1]
        serve(folder,pin,lambda i,line:ask(folder,pin,i,line)[0])
    elif command=="supply":
        receipt = supply(Path(args[0]),args[1],*json.load(sys.stdin.buffer))
        sys.stdout.buffer.write(encoded(receipt))
    elif command=="run":
        target,source,native,out = args
        binary = None if target=="fixture" else Path(target).resolve()
        result = settle_service.run(binary,Path(source),Path(native),Path(out),THIS)
        print(json.dumps(result,sort_keys=True,indent=2))
    else:
        broker(Path(command),*args)
