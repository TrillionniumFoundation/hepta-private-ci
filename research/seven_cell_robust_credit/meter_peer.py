"""Two hosts. Only B changes to a five-read provider. Keep the legacy request/replay order."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from deferred_check import HERE,wire
from fremont_evidence import provenance,verify
from fremont_live import check as assigned,join
from fremont_reference import YEARS,recorded
from meter_reader import active,client,validate
from peer_fremont import install,attach,publish
from scale_audit import check
from settle_journal import prepare
from settle_observed import settle
from settle_observed_check import build_pin
from settle_split_check import digest
from settle_timing import child,limits,usage


def fresh(dest,role,raw,image):
    reply = install(role,dest,raw,image)
    if role=="B":
        for year in YEARS:
            row = dest/role/f"fremont{year}"
            pin = json.loads((row/"assignment").read_bytes())["pins"]["B"]
            prepare(row/"B",pin)
    return reply


def payment(root):
    folder = root/"B"
    public = assigned(root,"B")
    pin = public["pins"]["B"]
    waits = []
    with TemporaryDirectory(dir="/tmp",prefix="meter-") as tmp:
        with active(folder,pin,str(Path(tmp)/"pay")) as address:
            reader = client(address,pin,waits)
            settle(root,reader=reader,panels=True)
            check(not reader.queue)
    publish(root/"payment_ipc",waits)


def trial(dest,role,year,binary):
    check(role in ("AC","B") and year in YEARS and bool(binary)==(role=="AC"))
    check(not (dest/("AC" if role=="B" else "B")).exists())
    root = dest/role/f"fremont{year}"
    assigned(root,role)
    check(not any((root/f).exists() for f in ("started","observed","failure","meter")))
    cpu = sorted(os.sched_getaffinity(0))
    check(cpu==[1])
    limit = limits()
    before = usage()
    start = now()
    if binary:
        check(digest(Path(os.environ["HEPTA_COGNITIVE_TEST_CODEX_EXE"]).read_bytes())==
              recorded("meter_build.json")["cli"])
        check(digest(binary.read_bytes())==build_pin("metered"))
    publish(root/"started",json.loads(provenance(role,root.name,True,build="metered")))
    ok = False
    try:
        if role=="B":
            payment(root)
        else:
            child(role,root,"grouped",binary,assemble=join)
        ok = True
    finally:
        elapsed = now()-start
        publish(root/"meter",dict(role=role,year=year,limits=limit,cpu=cpu,success=ok,
                                   prior=before,after=usage(),elapsed=elapsed,
                                   source=digest(Path(__file__).read_bytes())))


def extract(dest,role,y):
    root = dest/role/f"fremont{y}"
    assigned(root,role)
    data = verify(dest/"calendar",y,root,role,timed=True,build="metered")
    for p,stats in data["counts"].items():
        check(json.loads((root/p/"invocations").read_bytes())==stats[2])
    report = dict(result=data,meter=json.loads((root/"meter").read_bytes()))
    if role=="AC":
        report["wire_ns"] = json.loads((root/"observed").read_bytes())["wire_ns"]
    else:
        with closing(sqlite3.connect((root/"B"/"debits").resolve().as_uri()+"?mode=ro",uri=True)) as db:
            check(db.execute("SELECT * FROM permission").fetchall()==[])
        delays = json.loads((root/"payment_ipc").read_bytes())
        entries = validate(root/"B",delays,data["service_ns"])
        check([r["panel"] for r in entries]==[i for i,c in enumerate(data["cases"]) if c[0]])
        check(5*len(entries)==data["counts"]["B"][2])
        report.update(payments=entries,ipc=delays)
    return report


if __name__=="__main__":
    os.umask(0o077)
    op,folder,role,*args = sys.argv[1:]
    home = Path(folder)
    check(role in ("AC","B"))
    if op=="install":
        print(fresh(home,role,*map(Path,args)))
    elif op=="attach":
        check(role=="AC" and not args)
        print(attach(home,sys.stdin.buffer.read(65536)))
    elif op=="trial":
        check(len(args)==1+int(role=="AC"))
        trial(home,role,int(args[0]),Path(args[1]).resolve() if role=="AC" else None)
    elif op=="export":
        first,end = map(int,args)
        check(2013<=first<end<=2025)
        sys.stdout.buffer.write(wire([extract(home,role,y) for y in range(first,end)]))
    else:
        raise ValueError("mode")
