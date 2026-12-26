"""ABBA or BAAB. Compare all ledgers and replays outside the measurement interval."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import monotonic_ns

from cache_tasks import HERE,encoded,require
from settle_payer_check import reconcile


def schedule(host):
    require(host in ("rog","pocket"),"host")
    return "DRRD" if host=="rog" else "RDDR"


def usage():
    q = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(10**6*(q.ru_stime+q.ru_utime))


def measure(archive,native,root,host):
    require(len(os.sched_getaffinity(0))==1,"one CPU")
    root.mkdir()
    expected = json.loads((HERE/"settle_payer_check.json").read_bytes())["scores"]
    trials = []
    for j,mode in enumerate(schedule(host)):
        folder = root/str(j)
        tool = HERE/("settle_payer.py" if mode=="D" else "settle_resident.py")
        args = [sys.executable,"-B","-S",tool,"run","fixture",archive,native,folder]
        cpu = usage()
        start = monotonic_ns()
        p = subprocess.run(args,capture_output=True,timeout=200)
        elapsed = monotonic_ns()-start
        child = usage()-cpu
        if p.returncode:
            print(p.stderr[-420:],file=sys.stderr)
            raise ValueError("service failed")
        data = json.loads(p.stdout)
        require(data["source"]=="fixture" and not data["binary"] and
                encoded(data)==(folder/"runs").read_bytes(),"source")
        verified = reconcile(archive,folder)
        require(verified==expected,"paired payments")
        counts = []
        for v in verified:
            sub = folder/(v["mode"]+"-"+v["case"])
            calls = [a+b for a,b in zip(v["provider_retries"],v["billing"],strict=True)]
            if mode=="R":
                require(calls==[json.loads((sub/k/"invocations").read_bytes()) for k in "ABC"],"calls")
            counts.append(calls)
        trials.append(dict(mode=mode,runs=data["runs"],elapsed_ns=elapsed,child_us=child,counts=counts,
                           checked=sha256(encoded(verified)).hexdigest()))
    return dict(host=host,trials=trials)


def audit():
    files = json.loads((HERE/"settle_payer_check.json").read_bytes())["scores"]
    result = {}
    for host in ("rog","pocket"):
        record = json.loads((HERE/f"settle_resident_{host}.json").read_bytes())
        require(record["host"]==host,"identity")
        bins = {k:dict(slots_ns=0,elapsed_ns=0,child_us=0,processes=0) for k in "DR"}
        for mode,item in zip(schedule(host),record["trials"],strict=True):
            require(item["mode"]==mode and item["checked"]==sha256(encoded(files)).hexdigest(),"run")
            counted = 0
            elapsed = 0
            for obs,n,ref in zip(item["runs"],item["counts"],files,strict=True):
                require(all(obs[k]==ref[k] for k in ("mode","case","receipt")),"trace")
                require(n==[a+b for a,b in zip(ref["billing"],ref["provider_retries"],strict=True)],"debits")
                raw = (HERE/f'deferred_{ref["mode"]}.json').read_bytes()
                require(obs["target"]==sha256(raw).hexdigest(),"input")
                require(len(obs["times_ns"])==8 and all(type(t)==int and t>0 for t in obs["times_ns"]),"time")
                elapsed += sum(obs["times_ns"])
                counted += sum(n)
            require(counted==218 and item["elapsed_ns"]>elapsed and item["child_us"]>0,"cost")
            block = bins[mode]
            block["slots_ns"] += elapsed
            block["processes"] += counted if mode=="D" else 12
            for k in ("elapsed_ns","child_us"):
                block[k] += item[k]
        checks = {k:bins["R"][k]<bins["D"][k] for k in ("slots_ns","elapsed_ns")}
        result[host] = dict(sum=bins,checks=checks,passed=all(checks.values()))
    return dict(results=result,passed=all(v["passed"] for v in result.values()))


if __name__=="__main__":
    os.umask(0o077)
    stats = audit() if len(sys.argv)==1 else measure(*map(Path,sys.argv[1:4]),sys.argv[4])
    print(json.dumps(stats,indent=2,sort_keys=True))
