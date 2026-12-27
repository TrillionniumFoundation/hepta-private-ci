"""Alternating, non-instrumented builds. Each year starts with two unused settlements."""
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns as now

from deferred_check import wire
from fremont_evidence import provenance,verify
from fremont_live import check as assigned,join
from fremont_reference import YEARS,recorded
from scale_audit import check
from settle_observed_check import build_pin
from settle_split_check import digest
from settle_timing import child,execute,limits,usage

BUILDS = ("reference","selector")


def order(year):
    check(year in YEARS)
    return BUILDS if (year-YEARS.start)%2==0 else BUILDS[::-1]


def play(root,role,build,binary=None):
    limits()
    check(role in ("B","AC") and build in BUILDS)
    assigned(root,role)
    check(not any((root/file).exists() for file in ("started","observed","failure")))
    check(bool(binary)==(role=="AC"))
    if binary:
        check(digest(binary.read_bytes())==build_pin(build))
    with (root/"started").open("xb") as fd:
        fd.write(provenance(role,root.name,True,build=build))
    child(role,root,"grouped",binary,assemble=join)


def audit(dest,year,build):
    check(year in YEARS and build in BUILDS)
    name = f"fremont{year}"
    ac,b = [verify(dest/("src"+k),year,dest/k/name,k,timed=True,build=build) for k in ("AC","B")]
    check(ac["channel"]==b["channel"] and ac["stamps"]==b["stamps"] and ac["cases"]==b["cases"])
    for item in (ac,b):
        for k,count in item["counts"].items():
            path = dest/item["role"]/name/k/"invocations"
            check(json.loads(path.read_bytes())==count[2])
    times = json.loads((dest/"AC"/name/"observed").read_bytes())["wire_ns"]
    return dict(actor=ac,judge=b,wire_ns=times,build=build)


def trial(dest,year,build,binary):
    check(year in YEARS and build in BUILDS and dest.name==build)
    cap = limits()
    cpu = sorted(os.sched_getaffinity(0))
    check(len(cpu)==1)
    cli = Path(os.environ["HEPTA_COGNITIVE_TEST_CODEX_EXE"])
    check(digest(cli.read_bytes())==recorded("selector_build.json")["reference"]["cli"])
    name = f"fremont{year}"
    prior = usage()
    start = now()
    channel = execute(Path(__file__).resolve(),name,build,dest/"AC"/name,dest/"B"/name,binary)
    elapsed = now()-start
    after = usage()
    results = audit(dest,year,build)
    check(channel==results["actor"]["channel"])
    return dict(year=year,variant="grouped",limits=cap,cpu=cpu,prior=prior,after=after,
                wall_ns=elapsed,**results)


if __name__=="__main__":
    os.umask(0o077)
    command,*args = sys.argv[1:]
    if command=="trial":
        dest,year,build,binary = args
        sys.stdout.buffer.write(wire(trial(Path(dest),int(year),build,Path(binary).resolve())))
    else:
        folder,build,*argv = args
        check(len(argv)==int(command=="AC"))
        play(Path(folder),command,build,Path(argv[0]) if argv else None)
