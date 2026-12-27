"""Process interruption, lookup, visibility and concurrency checks on constructed B panels."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from struct import iter_unpack
import subprocess
import sys
from tempfile import TemporaryDirectory

from cache_tasks import HERE,Task,encoded,require
from settle_group import EXIT,Group
from settle_payer import ask,initialise
from settle_payer_check import entries
from settle_store import install


def fixture(root):
    rows = [[None]*3+[Task(f"test-{slot}-{j}",0,10*j+slot) for j in range(5)]+[None]
            for slot in range(8)]
    install(root,"test",rows,"B")
    pin = json.loads((root/"assignment").read_bytes())["pins"]["B"]
    folder = root/"B"
    initialise(folder,pin)
    return folder,pin


def commands(folder,slot,flag=1):
    rows = json.loads((folder/"questions").read_bytes())[2]
    return [rows[i][0]+("read" if flag and i%2==0 else "abstain") for i in range(10*slot,10*slot+10)]


def invoke(folder,pin,slot=0,stop="",actions=None):
    if actions is None:
        actions = commands(folder,slot)
    with closing(Group(folder,pin,lambda i,a:ask(folder,pin,i,a)[0])) as g:
        return g.settle(slot,actions,stop)


def state(folder,pin):
    with closing(sqlite3.connect(folder/"ledger")) as db:
        require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"database")
        rows = db.execute("SELECT position,action,hit,paid,loss FROM settlement ORDER BY position").fetchall()
    paid = entries(folder,pin)
    log = list(iter_unpack(">II",(folder/"physical").read_bytes()))
    require(log==[(i,y) for i,_,y,_,_ in paid] and all(fee==20 for _,_,_,fee,_ in paid),"charges")
    return rows,paid,log


def audit(folder,pin,n,h,r):
    rows,paid,log = state(folder,pin)
    require(len(rows)==n and len(paid)==r and log==[(2*i,10*i) for i in range(r)],"prefix")
    for i,action in enumerate(commands(folder,0)[:n]):
        part = rows[i]
        require((i,action)==part[:2],"action order")
        f,d = 1-i%2,10*(i//2)
        wanted = (int(f==(d>20)),f,20 if f else d) if i<h else (None,None,None)
        require(part[2:]==wanted,"visible scores")
    require(all(rows[i][1]==a for i,a,*_ in paid),"ownership")
    return [n,h,r,[v[-1] for v in paid]]


def rejects(fn):
    try:
        fn()
    except ValueError:
        return 1
    raise ValueError("unexpected success")


def test():
    expected = {"reserved":(0,0,0),"intent":(10,0,0),"first":(10,0,1),
                "paid":(10,0,5),"half":(10,0,5),"committed":(10,10,5)}
    result = {}
    with TemporaryDirectory(prefix="group-test-") as d:
        for step,code in EXIT.items():
            f,pin = fixture(Path(d)/step)
            done = subprocess.run([sys.executable,"-B","-S",HERE/"settle_group_test.py",f,pin,step],
                                  timeout=75,capture_output=True)
            require(done.returncode==code and not done.stdout and not done.stderr,"exit point")
            before = audit(f,pin,*expected[step])
            if step!="reserved":
                rejects(lambda:invoke(f,pin,actions=commands(f,0,0)))
            bits,reply = invoke(f,pin)
            require(reply==("cached" if step=="committed" else "new"),"retry state")
            require(bits==[0,1]*3+[1,0]*2 and invoke(f,pin)==(bits,"cached"),"retry scores")
            after = audit(f,pin,10,10,5)
            n = expected[step][-1] if step!="committed" else 0
            require(after[-1]==[2]*n+[1]*(5-n),"lookup count")
            result[step] = dict(before=before,after=after)
        f,pin = fixture(Path(d)/"parallel")
        data = commands(f,0)
        variants = [data[:9],data[::-1],data+data[:1],data[:-1]+[data[0]],
                    data[:2]+[commands(f,0,0)[2]]+data[3:],data[:-1]+[None]]
        checks = sum(rejects(lambda:invoke(f,pin,actions=a)) for a in variants)
        checks += rejects(lambda:invoke(f,pin,1))
        audit(f,pin,0,0,0)
        with ThreadPoolExecutor(8) as pool:
            runs = list(pool.map(lambda _:invoke(f,pin),range(8)))
        require(len({tuple(v) for v,_ in runs})==1 and sum(tag=="new" for _,tag in runs)==1,"race")
        checks += rejects(lambda:invoke(f,pin,actions=commands(f,0,0)))
        require(audit(f,pin,10,10,5)[-1]==[1]*5,"single billing")
        keep = commands(f,1,0)
        require(invoke(f,pin,1,actions=keep)==([1,1]*2+[0,0]*3,"new"),"keep")
        require(invoke(f,pin)[1]=="cached" and len(state(f,pin)[1])==5,"previous group")
        result["race"] = dict(new=1,cached=7,rejected=checks)
    return result


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)>1:
        folder,pin,step = sys.argv[1:]
        invoke(Path(folder),pin,stop=step)
        raise ValueError("no stop")
    print(json.dumps(test(),sort_keys=True,indent=2))
