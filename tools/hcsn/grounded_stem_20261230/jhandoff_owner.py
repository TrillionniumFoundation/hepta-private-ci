"""Trusted fixture for a separate one-shot local replay. No user authority or transport."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import re
import sqlite3
import sys

HERE=Path(__file__).resolve().parent
SOURCE="e4bf8fac1ccdbc49cb689e34fe70fb0237a04d388adbb5c2ba3505b6a6b6b386"
PRIOR="a3735922ea848c571d03288cd015ae0376e355ade140b5d447c504e69e4ae5c1"
PLAN="e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c"


class Hold(Exception):
    pass


def need(condition):
    if not condition:
        raise Hold()


def digest(raw):
    return sha256(raw).hexdigest()


def compact(x):
    return json.dumps(x,separators=(",",":")).encode("ascii")


def source():
    raw=(HERE/"pcast_cpu.json").read_bytes()
    prior=(HERE/"regional_hosts.json").read_bytes()
    need(digest(raw)==SOURCE and digest(prior)==PRIOR)
    obj=json.loads(raw)
    archive=json.loads(prior)
    req=obj["clean"]["rows"]
    desk=archive["desktop"]["reply"]
    phone=archive["android"]["reply"]
    need(obj["mobile_request_only"] and obj["device_operations"]==0 and obj["removed"])
    need(obj["ledger"]["phase"]==[0,1,2] and obj["ledger"]["all_rows_restored"])
    need(obj["cases"]["original"]==obj["cases"]["gain"]=="pass")
    need(digest(compact(req))==obj["clean"]["plan"]==desk["plan"]==phone["plan"]==PLAN)
    need(req==desk["request"])
    states=[[[k,x,y if on else x,y-x if on else 0] for k,x,y in req] for on in (False,True,False)]
    need([digest(compact(x)) for x in states]==phone["digests"]==[desk[k] for k in ("before","saved","inverse")])
    return req


def base(sid,role):
    need(re.fullmatch("[0-9a-f]{32}",sid) and role in ("A","B"))
    return f"J1 {sid} {role} {1 if role=='A' else 2} {SOURCE} {PLAN} "


def image(sid,role,phase,rows):
    on=phase=="saved"
    body="".join(f"{k},{x},{y if on else x},{y-x if on else 0}\n" for k,x,y in rows)
    return (base(sid,role)+phase+"\n"+body).encode("ascii")


def proof(sid,role,phase,rows):
    return base(sid,role)+phase+" "+digest(image(sid,role,phase,rows))


def provision(folder,sid):
    # Only the test harness calls this, once in a newly created test directory.
    rows=source()
    for role in ("A","B","R"):
        path=folder/role
        path.mkdir(mode=0o700)
        if role!="R":
            (path/"identity").write_text(sid+" "+role,encoding="ascii")
            (path/"gate").touch(exist_ok=False)
            (path/"rows").write_bytes(compact(rows))
            (path/"clock").write_bytes(b"10")
            for name in ("stock","fence"):
                (path/name).write_bytes(image(sid,role,"fresh",rows))
        else:
            with closing(sqlite3.connect(path/"owner.db")) as con:
                con.execute("CREATE TABLE route(n INTEGER PRIMARY KEY,sid TEXT,destination TEXT,mode TEXT,evidence TEXT)")
                con.execute("INSERT INTO route VALUES(0,?,'A','open','test-only')",(sid,))
                con.commit()
    return rows


def advance(sid,rows,role,mode,command,ack):
    if command=="move":
        need(role=="A" and mode=="open")
        return role,"move"
    if command=="stop":
        need(mode in ("open","move"))
        return role,"stop"
    need(command=="take" and mode in ("move","stop"))
    for terminal in ("unused","restored"):
        if ack==proof(sid,role,terminal,rows):
            if terminal=="unused" and mode=="move" and role=="A":
                return "B","open"
            return role,terminal
    raise Hold()


def owner(cmd):
    folder=Path.cwd()
    need(folder.name=="R" and folder.parent.name.startswith("jhandoff-"))
    path=folder/"owner.db"
    need(path.is_file() and not path.is_symlink())
    rows=source()
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,isolation_level=None)) as con:
        con.execute("PRAGMA synchronous=FULL")
        con.execute("BEGIN IMMEDIATE")
        history=con.execute("SELECT * FROM route ORDER BY n").fetchall()
        need(1<=len(history)<=6)
        _,sid,role,mode,_=history[0]
        need(history[0]==(0,sid,"A","open","test-only"))
        for i,(seq,session,target,phase,item) in enumerate(history[1:],1):
            action,_,ack=item.partition(":")
            role,mode=advance(sid,rows,role,mode,action,ack)
            need((seq,session,target,phase)==(i,sid,role,mode))
        if cmd=="show":
            return role+" "+mode
        if cmd=="send":
            need(mode in ("open","move","stop"))
            return base(sid,role)+("apply 10 20" if mode=="open" else "retire")
        ack=""
        if cmd=="take":
            p=folder/"receipt"
            need(p.is_file() and not p.is_symlink() and p.stat().st_size<=512)
            ack=p.read_bytes().decode("ascii")
        role,mode=advance(sid,rows,role,mode,cmd,ack)
        con.execute("INSERT INTO route VALUES(?,?,?,?,?)",(len(history),sid,role,mode,cmd+":"+ack))
        con.commit()
        return role+" "+mode


if __name__=="__main__":
    try:
        need(len(sys.argv)==2)
        print(owner(sys.argv[1]))
    except Hold:
        print("hold")
