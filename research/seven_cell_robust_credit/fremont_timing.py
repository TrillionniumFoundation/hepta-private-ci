"""Single-host Fremont replay. Split inputs and invoke actual ordinary terminal learning."""
import json
import os
from pathlib import Path
import shutil
import sys
from time import monotonic_ns as now

from deferred_check import wire
from fremont_evidence import provenance,verify
from fremont_live import check as assigned,join
from fremont_reference import YEARS,recorded
from fremont_setup import index
from scale_audit import check
from settle_split_check import digest
from settle_timing import child,execute,limits,usage


def install(folder,image,dest):
    dest.mkdir(mode=0o700)
    for role in ("B","AC"):
        raw = dest/("src"+role)
        tasks = dest/role
        raw.mkdir()
        tasks.mkdir()
        for year in YEARS:
            for phase in role:
                name = f"{year}{phase}.csv"
                shutil.copyfile(folder/name,raw/name)
        check(index(raw,image,role,tasks)==recorded("fremont_"+role.lower()+".json"))
    for year in YEARS:
        name = f"fremont{year}"
        with (dest/"AC"/name/"public").open("xb") as fd:
            fd.write((dest/"B"/name/"public").read_bytes())
        assigned(dest/"B"/name,"B")
        join(dest/"AC"/name,(dest/"AC"/name/"public").read_bytes())


def play(root,role,variant,binary=None):
    limits()
    check(role in ("B","AC") and variant=="grouped")
    assigned(root,role)
    check(not any((root/file).exists() for file in ("started","observed","failure")))
    check(bool(binary)==(role=="AC"))
    if binary:
        check(digest(binary.read_bytes())==recorded("settle_observed_build.json")["sha"])
    with (root/"started").open("xb") as fd:
        fd.write(provenance(role,root.name,True))
    child(role,root,variant,binary,assemble=join)


def audit(dest,year):
    name = f"fremont{year}"
    ac,b = [verify(dest/("src"+k),year,dest/k/name,k,timed=True) for k in ("AC","B")]
    check(ac["channel"]==b["channel"] and ac["stamps"]==b["stamps"] and ac["cases"]==b["cases"])
    for item in (ac,b):
        for k,count in item["counts"].items():
            path = dest/item["role"]/name/k/"invocations"
            check(json.loads(path.read_bytes())==count[2])
    wire_ns = json.loads((dest/"AC"/name/"observed").read_bytes())["wire_ns"]
    return dict(actor=ac,judge=b,wire_ns=wire_ns)


def trial(dest,year,binary):
    check(year in YEARS)
    cap = limits()
    cpu = sorted(os.sched_getaffinity(0))
    check(len(cpu)==1)
    prior = usage()
    name = f"fremont{year}"
    start = now()
    channel = execute(Path(__file__).resolve(),name,"grouped",dest/"AC"/name,dest/"B"/name,binary)
    elapsed = now()-start
    after = usage()
    results = audit(dest,year)
    check(channel==results["actor"]["channel"])
    return dict(year=year,variant="grouped",limits=cap,cpu=cpu,prior=prior,after=after,
                wall_ns=elapsed,**results)


if __name__=="__main__":
    os.umask(0o077)
    command,*args = sys.argv[1:]
    if command=="install":
        install(*map(Path,args))
    elif command=="trial":
        dest,year,binary = args
        sys.stdout.buffer.write(wire(trial(Path(dest),int(year),Path(binary).resolve())))
    else:
        folder,variant,*argv = args
        check(len(argv)==int(command=="AC"))
        play(Path(folder),command,variant,Path(argv[0]) if argv else None)
