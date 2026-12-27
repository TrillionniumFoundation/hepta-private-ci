"""Verify each frozen cross-host build, then pair by year and calendar slot."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import subprocess

from deferred_check import HERE,wire
from fremont_reference import YEARS,recorded
from indexed_suite import overlay,controller,sha,PINS
from scale_audit import check


BUILDS = ("selector","indexed")


def trial(suite,name,relay,raw):
    rows = [r for r in relay if r["build"]==name]
    check([r["year"] for r in rows]==list(YEARS))
    for side in ("ac","b"):
        for period in ("early","late"):
            member = f"{side}_{period}.json"
            source = (HERE/("pair_"+name+"_"+member)).read_bytes()
            (suite/("peer_"+member)).write_bytes(source)
    (suite/"peer_relay.json").write_bytes(wire(rows))
    args = [sys.executable,"-B","-S","peer_report.py"]
    if raw:
        args.append(str(raw.resolve()))
    run = subprocess.run(args,cwd=suite,check=True,stdout=subprocess.PIPE)
    result = json.loads(run.stdout)
    check(result["negative"]==12 and result["report"]["two_host_complete"])
    return result


def load(name):
    return [q for side in ("early","late") for q in recorded(f"pair_{name}_ac_{side}.json")]


def report(raw=None):
    relay = recorded("pair_relay.json")
    check([(v["year"],v["build"]) for v in relay]==[(y,b) for y in YEARS
          for b in (BUILDS if y%2 else BUILDS[::-1])])
    results = {}
    for build in BUILDS:
        with TemporaryDirectory() as d:
            suite = Path(d)/"suite"
            peer = overlay(HERE,suite)
            check(sha(controller(HERE,peer).encode())==
                  "0a83c3074c76155ecb3598aa8391c90b31fa328c7f727b2c2e8cee414e8d1695")
            if build=="selector":
                for entry,digest in PINS.items():
                    data = (HERE/entry).read_bytes()
                    check(sha(data)==digest)
                    (suite/entry).write_bytes(data)
            results[build] = trial(suite,build,relay,raw)
    a,b = map(load,BUILDS)
    by_year = []
    paired = Counter()
    seen = set()
    for y,old,new in zip(YEARS,a,b,strict=True):
        check(old["meter"]["year"]==new["meter"]["year"]==y)
        def use(row):
            return row["meter"]["after"]["usage_usec"]-row["meter"]["prior"]["usage_usec"]
        delta = Counter()
        for row in (old,new):
            check(seen.isdisjoint(row["result"]["stamps"]))
            seen.update(row["result"]["stamps"])
        check(old["result"]["cases"]==new["result"]["cases"])
        for j in range(8):
            op,np = old["result"],new["result"]
            r,s = op["elapsed_ns"][j],np["elapsed_ns"][j]
            x,z = sum(op["exchange_ns"][2*j:2*j+2]),sum(np["exchange_ns"][2*j:2*j+2])
            delta.update(dict(ns_saved=r-s,exchange_saved=x-z,ex_exchange_saved=r-s-x+z,
                              faster=int(s<r),slower=int(s>r),
                              newly_late=int(r<=4*10**9<s),newly_on_time=int(s<=4*10**9<r)))
        delta["ac_cpu_us_saved"] = use(old)-use(new)
        by_year.append(dict(year=y,first=BUILDS[1-y%2],**delta))
        paired.update(delta)
    check(len(seen)==192)
    for label in ("records","outputs","restores","receipts","categories","counts"):
        check(results["selector"]["report"][label]==results["indexed"]["report"][label])
    check(paired["ns_saved"]==results["selector"]["report"]["full_ns"]-results["indexed"]["report"]["full_ns"])
    return dict(relay=sha256(wire(relay)).hexdigest(),builds=results,
                years=by_year,paired=dict(paired),distinct_stamps=len(seen))


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1]) if sys.argv[1:] else None),sort_keys=True,indent=2))
