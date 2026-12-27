"""Verify the interrupted attempt separately and replay all checks on the fresh run."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

from deferred_check import wire
from meter_report import payments
from meter_suite import check,sha
from panel_compare import HERE,MAX,YEARS,load,records


def prefix(second,root):
    relay = load("routed_first_relay")
    check([r["year"] for r in relay]==list(YEARS)[:10])
    check(all(r["arm"]=="default" for r in relay))
    check([r["complete"] for r in relay]==[True]*9+[False])
    final = relay[-1]
    check(final["channel"] is None and final["failure"]=="ValueError" and not final["wait_ns"])
    first = {}
    for role in ("ac","b"):
        data = load("routed_first_"+role)
        snap = data["snapshot"]
        check(snap["role"]==role.upper())
        status = snap["status"]
        expected = ["started","observed","meter"]+(["payment_ipc"] if role=="b" else [])
        check(set(status)==set(map(str,YEARS)) and all(status[str(y)]==expected for y in range(2013,2022)))
        check(status["2022"]==(["started","meter"] if role=="ac" else []))
        check(status["2023"]==status["2024"]==[])
        fields = {"physical","response","settlement"}|({"permission"} if role=="b" else set())
        check(set(snap["evidence"])==set(role.upper()))
        check(all(v==dict.fromkeys(fields,0) for v in snap["evidence"].values()))
        if role=="ac":
            check(snap["meter"]["year"]==2022 and snap["meter"]["success"] is False)
        check(len(data["completed"])==9)
        first[role] = data["completed"]
        for y,old,retry,before in zip(range(2013,2022),data["completed"],
                                     records("routed2_default",role)[:9],records("meter",role)[:9],strict=True):
            check(old["meter"]["year"]==y and old["meter"]["success"])
            for key in ("cases","counts","role","mode"):
                check(wire(old["result"][key])==wire(retry["result"][key])==wire(before["result"][key]))
            if role=="ac":
                for key in ("binary","protocol"):
                    check(old["result"][key]==retry["result"][key])
            check(old["result"]["channel"]==relay[y-2013]["channel"])
    check(len({r["channel"] for r in relay[:-1]+second})==21)
    late = []
    reads = 0
    for r,a,b in zip(relay[:-1],first["ac"],first["b"],strict=True):
        check(len(r["wait_ns"])==16 and len(a["result"]["elapsed_ns"])==8)
        reads += 5*len(payments(b,root))
        for i,v in enumerate(a["result"]["elapsed_ns"]):
            if v>MAX:
                late.append([r["year"],i,v])
    return dict(completed=9,slots=72,late=late,paid_reads=reads,interrupted=2022,
                unstarted=[2023,2024],empty_interrupted_stores=True,channels_disjoint=True,
                relay_digest=sha(wire(relay)))


def run():
    relay = load("routed_relay")
    check(len(relay)==12 and all(r["complete"] is True and r["phase"]=="complete" for r in relay))
    with TemporaryDirectory() as folder:
        root = Path(folder)
        old = prefix(relay,root)
        src = root/"second"
        src.mkdir()
        for p in HERE.iterdir():
            if p.is_file() and not p.is_symlink() and p.suffix in (".py",".json",".hepta"):
                if p.name.startswith("routed_default_"):
                    continue
                file = src/p.name.replace("routed2_default_","routed_default_")
                with file.open("xb") as fp:
                    fp.write(p.read_bytes())
        new = json.loads(subprocess.check_output([sys.executable,"-B","-S","panel_compare.py","routed"],cwd=src))
    check(new["controller_digest"]==sha(wire(relay)))
    return dict(first=old,second=new)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
