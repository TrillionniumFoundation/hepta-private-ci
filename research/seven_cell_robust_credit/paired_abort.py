"""Forensics for the interrupted live pairing. Replay B only against a separate copy."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory

from atomic_abstain import AtomicAbstain
from deferred_check import wire
from paired_setup import ARMS, check
from settle_group import Group


def open_db(f):
    return closing(sqlite3.connect(f.resolve().as_uri()+"?mode=ro",uri=True))


def snapshot(base,role):
    check(role in ("AC","B"))
    work = base/"pairedSplitA"
    finished = []
    for arm in ARMS:
        for y in range(2013,2025):
            p = work/arm/role/f"fremont{y}"
            if (arm,y)==("single",2015):
                continue
            if y<=2015:
                check((p/"observed").is_file() and json.loads((p/"meter").read_bytes())["success"])
                finished.append([arm,y,json.loads((p/"observed").read_bytes())["channel"]])
            else:
                check(not any((p/k).exists() for k in ("started","meter","observed","failure")))
    root = work/"single"/role/"fremont2015"
    meter = json.loads((root/"meter").read_bytes())
    check(not meter["success"] and not (root/"observed").exists())
    out = dict(meter=meter,finished=finished)
    for name in role:
        parent = root/name
        with open_db(parent/"ledger") as db:
            n,m,r,cost = db.execute("SELECT count(*),count(hit),sum(paid),sum(loss) FROM settlement").fetchone()
        with open_db(parent/"debits") as db:
            pay = db.execute("SELECT count(*),sum(replies) FROM response").fetchone()
        out[name] = dict(rows=n,visible=m,charged=r,loss=cost,paid_records=pay,
                         physical_bytes=(parent/"physical").stat().st_size)
    if role=="AC":
        out["failure"] = json.loads((root/"failure").read_bytes())
        return out
    folder = root/"B"
    with open_db(folder/"ledger") as db:
        rows = db.execute("SELECT position,action,hit,paid FROM settlement ORDER BY position").fetchall()
    with open_db(folder/"debits") as db:
        check(not db.execute("SELECT * FROM permission").fetchall())
        debit = db.execute("SELECT position,action,replies FROM response ORDER BY position").fetchall()
        check(debit==[(i,line,1) for i,line,hit,paid in rows if paid])
    check(len(rows)==70 and len(debit)==20 and out["B"]["physical_bytes"]==160)
    out["commits"] = json.loads((root/"service_commits").read_bytes())
    out["copied_replays"] = {}
    check(len(out["commits"]["rows"])==7)
    pin = json.loads((root/"assignment").read_bytes())["pins"]["B"]
    def forbid(*args):
        raise ValueError("cached retry requested a second payment")
    for policy in (Group,AtomicAbstain):
        with TemporaryDirectory() as tmp:
            copy = Path(tmp)/"B"
            copy.mkdir()
            for file in ("ledger","questions"):
                shutil.copyfile(folder/file,copy/file)
            before = sha256((copy/"ledger").read_bytes()).digest()
            with closing(policy(copy,pin,forbid)) as g:
                for slot in range(7):
                    part = rows[10*slot:10*slot+10]
                    bits,status = g.settle(slot,[p[1] for p in part])
                    check(status=="cached" and bits==[p[2] for p in part])
            check(sha256((copy/"ledger").read_bytes()).digest()==before)
            out["copied_replays"][policy.__name__] = 7
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(snapshot(Path(sys.argv[1]),sys.argv[2])))
