"""Test the full B participant with controlled public requests and separate fresh ledgers."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from deferred_check import wire
from fremont_evidence import WORDS,evaluator,frames,prefix
from fremont_reference import YEARS,source
from meter_peer import fresh,payment
from meter_reader import validate
from scale_audit import check
from settle_split_check import digest,phase_audit


def test(root,folder,y):
    mode = f"fremont{y}"
    who = root/"B"/mode
    ids,table,_ = source(folder,y,"B")
    cmd = [sys.executable,"-B","-S",Path(__file__).resolve(),"pay",who]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        def read():
            raw = p.stdout.readline(512)
            check(0<len(raw)<512 and raw==wire(json.loads(raw)))
            return json.loads(raw)
        def write(row):
            blob = wire(row)
            check(p.stdin.write(blob)==len(blob))
            p.stdin.flush()
        try:
            check(read()==["ready","B",mode])
            marks = []
            for i in range(8):
                flags = str((i+y)%2)+"0"
                flags *= 5
                act = [prefix(ids,i,6+j)+WORDS[int(v)] for j,v in enumerate(flags)]
                stamp = digest(wire(["meter-reader-check",mode,i,act]))
                marks.append(stamp)
                key = digest(wire([mode,i,act,stamp]))
                write(["outputs",mode,i,flags,stamp,key])
                score = read()
                token = [mode,i,digest(wire([mode,i,act,score[-1]])),stamp]
                check(score[:-1]==["scored",*token])
                write(["replayed",*token])
                check(read()==["verified",*token])
            write(["close",mode])
            done = read()
            check(p.wait(timeout=30)==0 and not p.stdout.read(1))
        finally:
            if p.poll() is None:
                p.terminate()
    data = json.loads((who/"observed").read_bytes())
    steps,rows = evaluator(who,ids,table)
    channel,cases = frames(mode,ids,steps,marks)
    check(done==["done","B",mode,channel] and data["channel"]==channel and data["stamps"]==marks)
    delay = json.loads((who/"payment_ipc").read_bytes())
    actual = validate(who/"B",delay,data["service_ns"])
    check([v["panel"] for v in actual]==[i for i,c in enumerate(cases) if c[0]])
    pin = json.loads((who/"assignment").read_bytes())["pins"]["B"]
    tally = phase_audit(who/"B",mode,pin,rows["B"])
    check(tally[0]==80 and tally[2]==20==json.loads((who/"B"/"invocations").read_bytes()))
    with closing(sqlite3.connect((who/"B"/"debits").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        check(db.execute("SELECT * FROM permission").fetchall()==[])
    return dict(year=y,channel=channel,counts=tally,panels=len(actual),commits=6*len(actual))


if __name__=="__main__":
    os.umask(0o077)
    mode,*paths = sys.argv[1:]
    if mode=="pay":
        payment(Path(paths[0]))
    else:
        check(mode=="test")
        folder,lib = map(Path,paths)
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)/"trial"
            fresh(tmp,"B",folder,lib)
            rows = [test(tmp,folder,y) for y in YEARS]
            print(json.dumps(rows,sort_keys=True,indent=2))
