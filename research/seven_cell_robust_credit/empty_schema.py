"""Compare construction of nine disposable blank schemas. No owner database is an input."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns

PINS={"memory":"f877e87ffb68df35ecf5071b2a89a7db2bc96219",
      "evidence":"4c6c36b80568ff5058cebf292eeceab3a898371b"}
ORDER=("ABC","BCA","CAB","CBA","ACB","BAC")
FAMILIES=("evidence","memory","memory")*3


def check(ok):
    if not ok:
        raise ValueError("schema experiment")


def snapshot(data):
    return sha256(repr(data).encode()).hexdigest()


def read(repo):
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=repo,
            env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0"))
    sources={}
    for name,tree in PINS.items():
        check(git("rev-parse","HEAD:codex-rs/hepta-"+name+"/migrations").decode().strip()==tree)
        texts=[]
        for row in git("ls-tree","--full-tree",tree).decode().splitlines():
            mode,kind,oid,file=row.split()
            check(mode=="100644" and kind=="blob" and re.fullmatch(r"[0-9]{4}_[a-z0-9_]+[.]sql",file))
            texts.append(git("cat-file","blob",oid).decode())
        check(len(texts)=={"evidence":14,"memory":16}[name])
        sources[name]=texts
    return sources


def clock():
    return process_time_ns(),perf_counter_ns()


def delta(stamp):
    return [x-y for x,y in zip(clock(),stamp,strict=True)]


def build(path,source,mode,image):
    begin=clock()
    with path.open("xb") as f:
        if image is not None:
            check(mode=="C")
            check(f.write(image)==len(image))
            f.flush()
            os.fsync(f.fileno())
    check(path.stat().st_mode&0o777==0o600)
    with closing(sqlite3.connect(path,isolation_level=None)) as db:
        check(db.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",))
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA recursive_triggers=ON")
        db.execute("PRAGMA foreign_keys=ON")
        if image is None:
            scripts=["\n".join(source)] if mode=="B" else source
            for text in scripts:
                db.executescript("BEGIN IMMEDIATE;\n"+text+"\nCOMMIT;")
        for key,v in (("journal_mode","wal"),("synchronous",2),("foreign_keys",1),("recursive_triggers",1)):
            check(db.execute("PRAGMA "+key).fetchone()==(v,))
        check(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()==(0,0,0))
    parent=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    check(not Path(str(path)+"-wal").exists())
    future=path.read_bytes() if mode=="C" and image is None else image
    return delta(begin),future


def verify(path):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        check(db.execute("PRAGMA quick_check").fetchall()==[("ok",)])
        check(db.execute("PRAGMA foreign_key_check").fetchall()==[])
        catalog=db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name,tbl_name").fetchall()
        contents={}
        for kind,name,owner,sql in catalog:
            if kind!="table":
                continue
            check(re.fullmatch("[a-zA-Z0-9_]+",name))
            rows=db.execute('SELECT * FROM "'+name+'"').fetchall()
            contents[name]=sorted(rows,key=repr)
        return dict(schema=snapshot(catalog),objects=len(catalog),contents=snapshot(contents),
                    tables=len(contents),rows=sum(map(len,contents.values())),bytes=path.stat().st_size)


def trial(directory,sources,mode,seen):
    phase=[]
    cache={}
    start=clock()
    for i,key in enumerate(FAMILIES):
        path=directory/f"{i}.db"
        timing,cache[key]=build(path,sources[key],mode,cache.get(key))
        phase.append(timing)
    initial=delta(start)
    for i,key in enumerate(FAMILIES):
        proof=verify(directory/f"{i}.db")
        check(seen.setdefault(key,proof)==proof)
    return dict(build=initial,full=delta(start),phase=phase)


def main(repo):
    os.umask(0o077)
    cpu=sorted(os.sched_getaffinity(0))[0]
    os.sched_setaffinity(0,{cpu})
    source=read(repo)
    seen={}
    results=[]
    for order in ORDER:
        row={}
        for v in order:
            with TemporaryDirectory(dir=Path.cwd()) as folder:
                row[v]=trial(Path(folder),source,v,seen)
        results.append(row)
    return dict(cpu=cpu,version=sqlite3.sqlite_version,order=ORDER,runs=results,catalog=seen,
                sources={k:snapshot(v) for k,v in source.items()})


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
