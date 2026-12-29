"""Single Python worker. Check kernel clock interfaces only, no Agentd execution."""
import json
from pathlib import Path
import os
import subprocess
import sys
import time

from analyze import BARRIERS, CATEGORIES, MARKS, phase_envelope, TICK
from capture import check, wire, sha


def child():
    for j in range(len(MARKS)):
        # Exercise both monotone counters without reusing any repository inputs.
        for k in range(4):
            sum(i*i for i in range(16000))
            Path("/proc/self/stat").read_bytes()
        begin = time.process_time_ns()
        raw = Path("/proc/self/stat").read_bytes()
        end = time.process_time_ns()
        counts = list(map(int,raw.rsplit(b") ",1)[1].split()[11:15]))
        print(json.dumps([begin,end,*counts]),flush=True)
        if j in BARRIERS:
            check(sys.stdin.readline()=="continue\n","control")


def trial(lib):
    check(os.sysconf("SC_CLK_TCK")==100,"tick rate")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    sys.path.insert(0,str(lib))
    import meter
    live, calls = [],[]
    with subprocess.Popen([sys.executable,"-BS",str(Path(__file__).resolve()),"child"],
                          text=True,stdout=subprocess.PIPE,stdin=subprocess.PIPE) as p:
        for j in range(len(MARKS)):
            calls.append(json.loads(p.stdout.readline()))
            if j in BARRIERS:
                live.append(meter.cpu_ns(p.pid))
                p.stdin.write("continue\n")
                p.stdin.flush()
        check(not p.stdout.readline() and p.wait(timeout=25)==0,"worker")
    return dict(agentd=False, qualification=False, worker="Python", calls=calls, live_ns=live)


def compare(report):
    check(report["agentd"] is False and report["qualification"] is False,"scope")
    calls,live = report["calls"],report["live_ns"]
    check(len(calls)==39 and len(live)==3,"shape")
    check(all(x[0]<=x[1] and len(x)==6 and x[-2:]==[0,0] for x in calls),"shape")
    check(all(0<=a[0]<=a[1]<=b[0] for a,b in zip(calls[:-1],calls[1:],strict=True)), "order")
    check(all(calls[j][1]<=x<=calls[j+1][0] for x,j in zip(live,BARRIERS,strict=True)), "barrier")
    ticks = [x[2:] for x in calls]
    count = sum(not ((x[2]+x[3])*TICK <= x[1] and x[0] <= (x[2]+x[3]+2)*TICK-2)
                for x in calls)
    out = {}
    for key,names in CATEGORIES.items():
        flags = [x in names for x in MARKS]
        previous = [[0,0]] + calls[:-1]
        lo = sum(calls[j][0]-previous[j][1] for j,k in enumerate(flags) if k)
        hi = sum(calls[j][1]-previous[j][0] for j,k in enumerate(flags) if k)
        e = phase_envelope([ticks],[[v] for v in live],flags)
        feasible = "parent_selected_min_ns" in e
        overlaps = feasible and e["parent_selected_min_ns"]<=hi and lo<=e["parent_selected_max_ns"]
        out[key] = dict(**e, measured_bracket_ns=[lo,hi],overlap=overlaps)
    return dict(input_digest=sha(wire(report)), measured_batches=0, single_worker=True,
                incompatible_raw_points=count, overlaps=sum(r["overlap"] for r in out.values()),rows=out)


if __name__=="__main__":
    if sys.argv[1]=="child":
        child()
    else:
        if sys.argv[1]=="trial":
            obj = trial(Path(sys.argv[2]) if len(sys.argv)>2 else
                        Path(__file__).resolve().parent.parent/"perfnext_20261229")
        elif sys.argv[1]=="review":
            obj = compare(json.loads(Path(sys.argv[2]).read_bytes()))
        else:
            raise SystemExit("trial or review")
        print(json.dumps(obj,sort_keys=True,indent=2))
