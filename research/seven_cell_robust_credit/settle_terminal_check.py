"""Join complete terminal trials to the original transcripts, including failed starts separately."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

from cache_tasks import HERE,require
from settle_check import RUST,audit
from settle_payer_check import reconcile
from settle_payer_review import compare,read


def trials(names,expected,build,roots=None):
    receipts = read("check")
    paid = read("payer_check")["scores"]
    billing = compare()
    results = {}
    require(len(receipts)==len(paid)==4,"panels")
    for index,name in enumerate(names):
        data = read(name)
        method = name.rsplit("_",1)[-1]
        require(method not in results and data["source"]=="rust" and data["binary"]==build["sha"]==expected,"image")
        billed = physical = 0
        durations = []
        for trial,ref,owner in zip(data["runs"],receipts,paid,strict=True):
            require(all(trial[k]==ref[k]==owner[k] for k in ("mode","case","receipt")),"receipt")
            target = HERE/f'deferred_{ref["mode"]}.json'
            require(trial["target"]==sha256(target.read_bytes()).hexdigest(),"target")
            times = trial["times_ns"]
            require(len(times)==8 and all(type(v)==int and v>0 for v in times),"times")
            durations.extend(times)
            billed += sum(ref["charged"])
            physical += sum((ref if method=="baseline" else owner)["physical"])
        require(billed==billing["billing"] and physical==billing[
            "direct_reads" if method=="baseline" else "separate_reads"],"settlement")
        if roots:
            archive,root = roots[0],roots[index+1]
            require(data==json.loads((root/"runs").read_bytes()),"raw run")
            if method=="baseline":
                require(audit(archive,root,expected_rust=expected)==receipts,"direct accounts")
            else:
                require(reconcile(archive,root,expected_rust=expected)==paid,"two accounts")
                if method=="resident":
                    for row in paid:
                        case = root/(row["mode"]+"-"+row["case"])
                        require([json.loads((case/p/"invocations").read_bytes()) for p in "ABC"]==
                                [a+b for a,b in zip(row["provider_retries"],row["billing"],strict=True)],"reader")
        results[method] = dict(slots=len(durations),actions=sum(sum(t["calls"]) for t in receipts),
                             crashes=sum(t["crashes"] for t in receipts),charges=billed,physical=physical,
                             elapsed_ns=sum(durations),slowest_ns=max(durations),
                             adopt=sum(r["receipts"].count(7) for r in receipts),
                             retain=sum(r["receipts"].count(6) for r in receipts))
    return results


def prefix(root,case):
    counts = []
    path = root/case
    require(not (root/"runs").exists() and not (path/"receipt").exists(),"interrupted")
    for phase in "ABC":
        with closing(sqlite3.connect((path/phase/"ledger").resolve().as_uri()+"?mode=ro",uri=True)) as db:
            m,n,last = db.execute("SELECT count(*),count(hit),max(position) FROM settlement").fetchone()
            require(m==n==last+1,"contiguous settlements")
            counts.append(n)
    return counts


def main(paths):
    require(len(paths) in (0,6),"archive baseline isolated resident failed-isolated failed-resident")
    build = read("build")
    prior = json.loads((HERE/"deferred_opt2_build.json").read_bytes())
    require(build["same_image"] is True and all(build[k]==prior[k] for k in
            ("binary","profile","bytes","sha","dependencies","build_count")),"rebuild")
    methods = trials(["terminal_baseline","terminal_isolated","terminal_resident"],RUST,build,paths)
    partial = {"isolated":{"case":"value-control","completed_cases":2,"settled":[18,30,3],"cause":"unresolved"},
               "resident":{"case":"clock-fault","completed_cases":1,"settled":[42,70,7],"cause":"cold_busy"}}
    if paths:
        for folder,report in zip(paths[-2:],partial.values(),strict=True):
            require(prefix(folder,report["case"])==report["settled"],"failed prefix")
            require(sum((d/"receipt").exists() for d in folder.iterdir() if d.is_dir())==
                    report["completed_cases"],"completed cases")
    return dict(complete=methods,aborted=partial,quota=False,host="rog",binary=RUST)


if __name__=="__main__":
    print(json.dumps(main(list(map(Path,sys.argv[1:]))),sort_keys=True,indent=2))
