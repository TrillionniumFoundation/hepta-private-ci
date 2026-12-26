"""Independently erase only forced scores in the original transcripts, then check paired costs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from meter_source import HERE,check,packed

ARMS = "GHQJFL"


def read(path):
    return json.loads(path.read_bytes())


def recover(root):
    result = {}
    for i in range(3):
        for s in ARMS:
            key = str(i)+s
            dense = root/(key+".serve")
            original = read(root/(key+".serve.json"))
            full = (dense/"actions").read_bytes()
            sparse = bytearray()
            seen = set()
            counts = Counter()
            for j,line in enumerate(full.splitlines()):
                packet = json.loads(line)
                check(packet["sequence"]==j and len(packet["bits"])==37,"sequence")
                for n,row in enumerate(packet["bits"]):
                    k = n*10+j%10
                    q = sum(row)
                    counts["reads"] += q
                    if q==0 or q==28:
                        check(len(row)==28 and len(set(row))==1,"deterministic")
                        packet["rank"][n] = None
                        counts["empty" if q==0 else "full"] += 1
                        counts["unique"] += 1
                        seen.add(k)
                    else:
                        counts["active"] += 1
                        counts["after_unique"] += int(k in seen)
                sparse.extend(packed(packet))
            check(counts["reads"]==original["reads"] and
                  counts["active"]+counts["unique"]==1850,"rows")
            result[key] = dict(original=sha256(full).hexdigest(),erased=sha256(sparse).hexdigest(),counts=counts)
    return result


def audit():
    raw = read(HERE/"hh_skip_hashes.json")
    dense = read(HERE/"hh_transfer_check.json")
    training = read(HERE/"hh_transfer_fits.json")
    counts = Counter()
    hosts = {}
    checks = {}
    for host in ("rog","pocket"):
        data = read(HERE/f"hh_skip_{host}.json")
        check(data["host"]==host and len(data["rows"])==18,"run size")
        timing = {k:{s:Counter() for s in "AB"} for k in ARMS}
        for i,row in enumerate(data["rows"]):
            w,idx = divmod(i,6)
            s = ARMS[idx]
            key = str(w)+s
            check(row["key"]==key and row["host"]==host,"order")
            pattern = "BAAB" if (idx+w+(host=="pocket"))%2 else "ABBA"
            check("".join(t["mode"] for t in row["results"])==pattern,"reversal")
            orig = raw[key]
            trace = dense["waves"][w]["bills"][s]
            check(trace["actions"]==orig["original"],"reference")
            if host=="rog" and idx==0:
                counts.update(orig["counts"])
            check(orig["counts"]==raw[str(w)+"G"]["counts"],"same eligibility")
            for k in "AB":
                value = row["records"][k]
                actions = orig["original" if k=="A" else "erased"]
                check(value["actions"]==actions and value["charged"]==trace["paid"] and
                      value["inputs"]==trace["inputs"],"independent transcript")
                n = orig["counts"]["reads"]
                expected = dict(orig["counts"],scored=51800 if k=="A" else 28*orig["counts"]["active"])
                check(value["counts"]==expected,"evaluation budget")
                summary = dict(training=training[str(w)]["reports"][s],wave=w,arm=s,
                               digests=dict(trace,actions=actions),reads=n,requests=51800,bytes=8*n)
                check(value["report"]==sha256(packed(summary)).hexdigest(),"bill")
            for t in row["results"]:
                check(all(type(t[f])==int and t[f]>0 for f in ("cpu_us","wall_ns")),"meter")
                timing[s][t["mode"]].update(cpu_us=t["cpu_us"],wall_ns=t["wall_ns"])
        checks[host] = {s:all(by["B"][k]<by["A"][k] for k in ("wall_ns","cpu_us"))
                        for s,by in timing.items()}
        hosts[host] = timing
    check(counts["reads"]==150423 and counts["active"]+counts["unique"]==5550,"total")
    return dict(per_arm_once=counts,original_scores=5550*28,remaining_scores=counts["active"]*28,
                two_runs=hosts,checks=checks,passed=all(all(row.values()) for row in checks.values()))


if __name__=="__main__":
    data = recover(Path(sys.argv[1])) if len(sys.argv)>1 else audit()
    print(json.dumps(data,sort_keys=True,indent=2))
