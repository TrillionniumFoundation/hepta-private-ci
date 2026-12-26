"""Pair all paid decisions with provider records, and distinguish provider crashes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from struct import iter_unpack
import sys
from tempfile import TemporaryDirectory

from cache_tasks import HERE
from scale_audit import check
from settle_check import RUST,audit
from settle_payer import ask,initialise,supply
from settle_store import Store,prepare
from settle_test import rejects,state,stop


def entries(folder,pin):
    with closing(sqlite3.connect((folder/"debits").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
        check(db.execute("SELECT pin FROM origin").fetchall()==[(pin,)])
        return db.execute("SELECT * FROM response ORDER BY position").fetchall()


def reconcile(archive,root,*,expected_rust=RUST):
    original = json.loads((HERE/"settle_check.json").read_bytes())
    runs = audit(archive,root,separate=True,expected_rust=expected_rust)
    results = []
    for row,old in zip(runs,original,strict=True):
        check(dict(old,physical=old["charged"])==row)
        case = root/(row["mode"]+"-"+row["case"])
        pins = json.loads((case/"assignment").read_bytes())["pins"]
        repeated = []
        for j,name in enumerate("ABC"):
            folder = case/name
            log = list(iter_unpack(">II",(folder/"physical").read_bytes()))
            records = entries(folder,pins[name])
            with closing(sqlite3.connect((folder/"ledger").resolve().as_uri()+"?mode=ro",uri=True)) as db:
                paid = db.execute("SELECT position,action,loss FROM settlement WHERE paid=1 ORDER BY position").fetchall()
            check(len(paid)==row["charged"][j])
            check([(r[0],r[2]) for r in records]==log and [(r[0],r[1],r[3]) for r in records]==paid)
            extra = 0
            for pos,action,y,fee,n in records:
                expected = int(name=="A" and row["case"]=="fault" and pos%6==0)
                check(n==1+expected and fee==20)
                extra += n-1
            repeated.append(extra)
        results.append(dict(mode=row["mode"],case=row["case"],receipt=row["receipt"],
                            provider_retries=repeated,physical=row["physical"],billing=row["charged"]))
    check(sum(sum(r["physical"]) for r in results)==202 and
          sum(sum(r["provider_retries"]) for r in results)==16)
    return results


def trial(archive,native,root,failure):
    prepare(archive,native,"clock",root)
    phase = root/"A"
    a = json.loads((root/"assignment").read_bytes())
    pin = a["pins"]["A"]
    line = f'S 0 0 {a["ids"][0][0]} train read'
    initialise(phase,pin)
    rejects("no read intent",supply,phase,pin,0,line,"")
    rejects("non-read",supply,phase,pin,0,line[:-4]+"abstain","")
    rejects("pin",supply,phase,a["pins"]["C"],0,line,"")
    stop(phase,pin,0,line,"intent",71)
    check(not entries(phase,pin) and not (phase/"physical").read_bytes())
    ask(phase,pin,0,line,failure)
    durable = int(failure=="reply")
    check(len(entries(phase,pin))==durable and state(phase)==[(0,line,None,None,None)])
    check(len((phase/"physical").read_bytes())==8)
    def perform(_):
        return ask(phase,pin,0,line)
    with ThreadPoolExecutor(max_workers=8) as pool:
        attempts = list(pool.map(perform,range(8)))
    check(len({y for y,c in attempts})==1 and sum(c for y,c in attempts)==7+durable)
    with closing(Store(phase,pin,lambda i,s:ask(phase,pin,i,s)[0])) as scorer:
        hit,status = scorer.score(0,line)
        check(status=="new" and scorer.score(0,line)==[hit,"cached"])
    raw = list(iter_unpack(">II",(phase/"physical").read_bytes()))
    check(raw==[(0,attempts[0][0])]*(2-durable))
    check(state(phase)==[(0,line,hit,1,20)] and
          entries(phase,pin)==[(0,line,attempts[0][0],20,9+durable)])
    return dict(physical=len(raw),scorer_charge=1,provider_charge=1,
                recovered_before_retry=durable,parallel=8,reused=sum(c for y,c in attempts))


if __name__=="__main__":
    os.umask(0o077)
    archive,native,root = map(Path,sys.argv[1:])
    result = reconcile(archive,root)
    with TemporaryDirectory(prefix="owner-") as temp:
        failures = {key:trial(archive,native,Path(temp)/key,key) for key in ("read","reply")}
    print(json.dumps(dict(scores=result,provider_crashes=failures),sort_keys=True,indent=2))
