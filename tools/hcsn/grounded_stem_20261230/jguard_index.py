"""Single row per enrolled synthetic operation. No business records or network listener."""
from contextlib import closing
from pathlib import Path
import os
import re
import sqlite3
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import jhandoff_owner as owner

need=owner.need
PAIR=((0,0),(1,0),(2,0),(3,0),(2,1),(2,2),(2,3))
NEXT={(0,"A","put"):1,(0,"A","stop"):2,(1,"A","stop"):3,
      (2,"B","put"):4,(2,"B","stop"):5,(4,"B","stop"):6}


def enroll(folder,sid):
    need(folder.name=="W" and not folder.exists())
    folder.mkdir(mode=0o700)
    with closing(sqlite3.connect(folder/"index.db")) as db:
        db.execute("CREATE TABLE witness(sid TEXT PRIMARY KEY, g INTEGER NOT NULL CHECK(g BETWEEN 0 AND 6))")
        db.execute("INSERT INTO witness VALUES(?,0)",(sid,))
        db.commit()


def query():
    raw=sys.stdin.buffer.readline(1025)
    need(len(raw)<=1024 and raw.endswith(b"\n") and not sys.stdin.buffer.read(1))
    text=raw[:-1].decode("ascii")
    cols=text.split(" ")
    need(len(cols)==10)
    _,sid,site,epoch,source,plan,tag,cmd,f,s=cols
    need(text.startswith("J2 "+owner.base(sid,site)[3:]))
    need(re.fullmatch("[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}",tag))
    need(cmd in ("put","stop","read","sync") and f in ("0","1","2","3") and s in ("0","1","2","3"))
    return text,sid,site,cmd,int(f),int(s)


def answer(fail):
    q,sid,site,cmd,f,s=query()
    root=Path.cwd()
    need(root.name=="W" and root.parent.name.startswith("jguard-"))
    path=root/"index.db"
    need(path.is_file() and not path.is_symlink())
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,isolation_level=None)) as db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        values=db.execute("SELECT g FROM witness WHERE sid=?",(sid,)).fetchall()
        need(len(values)==1)
        g=values[0][0]
        need(type(g) is int and 0<=g<=6)
        v=PAIR[g][site=="B"]
        h=g
        status=cmd
        if cmd=="sync":
            ancestors=((0,),(0,1),(0,2),(0,1,3))[v]
            need(f in ancestors and s in ancestors)
        else:
            need(f==s==v)
            if cmd!="read":
                need(site=="A" or PAIR[g][0]==2)
                h=NEXT.get((g,site,cmd),g)
                if h==g:
                    need((cmd=="put" and v==1) or (cmd=="stop" and v in (2,3)))
                    status="repeat"
                else:
                    need(db.execute("UPDATE witness SET g=? WHERE sid=? AND g=?",(h,sid,g)).rowcount==1)
                    status="changed"
        if fail=="pre":
            os._exit(74)
        db.commit()
        if fail=="post":
            os._exit(75)
        return f"{q} {g} {h} {status}"


if __name__=="__main__":
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ("pre","post","ok"))
        print(answer(sys.argv[1]))
    except owner.Hold:
        print("hold")
