"""Compare independently recorded replay receipts. No claims about terminal execution here."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from deferred_check import HERE,wire
from scale_audit import check


def review():
    rows = json.loads((HERE/"settle_check.json").read_bytes())
    check(len(rows)==4)
    counts = {"crashes":0,"extra_reads":0,"cached":0,"cached_read":0,"actions":0,"physical":0,"charges":0}
    for name in ("settle_replay_rog","settle_fixture"):
        runs = json.loads((HERE/f"{name}.json").read_bytes())
        check(runs["binary"] is None and runs["source"]=="fixture")
        for log,row in zip(runs["runs"],rows,strict=True):
            check(all(log[k]==row[k] for k in ("receipt","case","mode")))
            check(len(log["times_ns"])==8 and all(type(t)==int and t>0 for t in log["times_ns"]))
            raw = (HERE/f'deferred_{row["mode"]}.json').read_bytes()
            check(sha256(raw).hexdigest()==log["target"])
            original = json.loads(raw)
            check(all(row[k]==original[k] for k in ("calls","transcript","hits","loss")))
            check(row["charged"]==original["reads"])
            check(row["receipts"]==[r["receipts"] for r in original["slots"]])
            # Rebuild the entire public ledger of scoring events from the reference transcript.
            fault = row["case"]=="fault"
            script = dict(zip((0,1,6,7,8,16),("written","intent","committed","written","intent","committed")))
            records = []
            for entry in original["slots"]:
                steps = []
                for j,(read,hit) in enumerate(entry["events"]):
                    why = script.get(j,"") if fault else ""
                    steps.append([["abstain","read"][read],hit,why,"cached" if why=="committed" else "new"])
                records.append(dict(steps=steps,receipts=entry["receipts"]))
            report = dict(mode=row["mode"],case=row["case"],assignment=original["assignment"],
                          transcript=row["transcript"],logs=records,
                          launches={"A":17,"B":25,"C":9} if fault else dict.fromkeys("ABC",1))
            check(sha256(wire(report)).hexdigest()==row["receipt"] and row["launches"]==report["launches"])
    for j,row in enumerate(rows):
        check(row["mode"]==("clock" if j<2 else "value") and row["case"]==("fault" if j%2 else "control"))
        counts["actions"] += sum(row["calls"])
        counts["charges"] += sum(row["charged"])
        counts["physical"] += sum(row["physical"])
        counts["crashes"] += row["crashes"]
        counts["cached"] += row["cached"]
        counts["cached_read"] += row["committed_reads_replied_from_cache"]
        extra = [a-b for a,b in zip(row["physical"],row["charged"],strict=True)]
        check(extra==[8*(j%2),0,0])
        counts["extra_reads"] += sum(extra)
    check(counts==dict(crashes=96,extra_reads=16,cached=32,cached_read=17,actions=544,physical=218,charges=202))
    return dict(per_machine=counts,hosts=2,source="fixture",terminal=False)


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
