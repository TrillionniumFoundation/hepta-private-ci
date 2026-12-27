"""Native paired replay. Never include instrumented times in the deadline pass rate."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns as now

from deferred_check import wire
from fremont_reference import recorded
from intent_driver_marks import POINTS
from scale_audit import check
from settle_observed_check import build_pin,run
from settle_split_check import digest
from settle_split_setup import prepare
from settle_timing import SELF,execute,limits,usage


def markers(raw,samples):
    rows = [(tag,int(t),int(u)) for tag,t,u in (v.split() for v in raw.decode("ascii").splitlines())]
    sequence = [label for label,_ in POINTS]
    n = len(sequence)
    check(len(samples)==8 and [t for t,_,_ in rows]==sequence*(27*8))
    book = []
    for j,outer in enumerate(samples):
        slot = rows[27*n*j:27*n*(j+1)]
        check(0<=slot[0][1]<=slot[-1][1]<outer)
        check(all(a[1]<=b[1] and a[2]<=b[2] for a,b in zip(slot,slot[1:])))
        wall = Counter()
        cpu = Counter()
        groups = {}
        for i in range(27):
            marks = slot[i*n:i*n+n]
            phase = "train" if i<6 else "observe" if i<16 else "rescore" if i<26 else "use"
            pair = groups.setdefault(phase,[0,0])
            for a,b in zip(marks,marks[1:]):
                t,u = b[1]-a[1],b[2]-a[2]
                wall[b[0]] += t
                cpu[b[0]] += u
                pair[0] += t
                pair[1] += u
        check(sum(wall.values())<outer)
        book.append(dict(driver_ns=wall,cpu_us=cpu,groups=groups,outside_ns=outer-sum(wall.values())))
    return book


def audit(root,z,tag):
    left,right = (run(z,root/k,probe=tag) for k in ("actor","judge"))
    check(left["channel"]==right["channel"] and left["stamps"]==right["stamps"])
    check(left["manifest"]==right["manifest"] and left["mode"]==right["mode"])
    counts = {**left["counts"],**right["counts"]}
    history = next(r for r in recorded("settle_observed_local.json") if r["mode"]==left["mode"])
    check(wire(counts)==wire(history["counts"]) and left["transcript"]==history["transcript"])
    for k in "ABC":
        n = json.loads((root/("judge" if k=="B" else "actor")/k/"invocations").read_bytes())
        check(n==counts[k][2])
    raw = root/"driver-times"
    check(raw.is_file()==(tag=="probe"))
    check(left["receipts"]==recorded("settle_observed_ac_"+left["mode"]+".json")["receipts"])
    return dict(build=tag,binary=left["binary"],mode=left["mode"],transcript=left["transcript"],
                channel=left["channel"],stamps=left["stamps"],counts=counts,receipts=left["receipts"],
                elapsed_ns=left["elapsed_ns"],source=[left["source"],right["source"]],
                trace=digest(raw.read_bytes()) if raw.exists() else None,
                sections=markers(raw.read_bytes(),left["elapsed_ns"]) if raw.exists() else None)


def trial(binary,z,sensor,root,tag,mode):
    cap = limits()
    check(len(os.sched_getaffinity(0))==1 and mode in ("clock","value"))
    record = recorded("settle_driver_build.json")
    check(tag in ("reference","probe","selector") and digest(binary.read_bytes())==build_pin(tag))
    check(digest(Path(os.environ["HEPTA_COGNITIVE_TEST_CODEX_EXE"]).read_bytes())==record["reference"]["cli"])
    root.mkdir(mode=0o700)
    ac,b = root/"actor",root/"judge"
    prepare(z,sensor,b,mode,"B")
    prepare(z,sensor,ac,mode,"AC")
    with (ac/"public").open("xb") as fh:
        fh.write((b/"public").read_bytes())
    os.environ["HEPTA_TEST_INTENT_FOLDER"] = str(root)
    prior = usage()
    start = now()
    channel = execute(SELF,mode,"grouped",ac,b,binary)
    duration = now()-start
    after = usage()
    details = audit(root,z,tag)
    check(details["channel"]==channel and sum(details["elapsed_ns"])<duration)
    return dict(limits=cap,prior=prior,after=after,runtime_ns=duration,**details)


if __name__=="__main__":
    os.umask(0o077)
    binary,z,sensor,root,tag,mode = sys.argv[1:]
    sys.stdout.buffer.write(wire(trial(Path(binary).resolve(),Path(z),Path(sensor),Path(root),tag,mode)))
