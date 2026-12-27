"""After all releases, reconstruct paid actions and compare actual and whole-period decisions."""
from collections import Counter
from pathlib import Path
import sys

from deferred_check import wire
from fremont_rank_stage import BLOCKS,results
from fremont_reference import ARMS,aggregate,assess,recorded
from fremont_series import report
from scale_audit import check


def summary(cases):
    kinds = Counter(x["kind"] for x in cases)
    rejected = [(x["year"],x["slot"],x["margin"]) for x in cases if x["kind"]=="hold_good_good"]
    adopted = [(x["year"],x["slot"],x["margin"]) for x in cases if x["kind"]=="adopt_good_good"]
    def status(name):
        relevant = [v for v in cases if v["kind"].startswith(name+"_")]
        alt = "keep" if name=="adopt" else "read"
        outcome = Counter()
        for r in relevant:
            d = r["probe"][alt][1]-r["probe"]["selected"][1]
            h = r["whole"]["selected"][0]-r["whole"][alt][0]
            outcome["probe_strict"] += int(d>0)
            outcome["probe_wrong"] += int(d<0)
            outcome["probe_equal_loss"] += int(d==0)
            outcome["whole_advantage"] += int(h>0)
            outcome["whole_reverse"] += int(d*h<0)
            outcome["whole_gain_loss_units"] += r["whole"][alt][1]-r["whole"]["selected"][1]
        return dict(n=len(relevant),**outcome)
    whole = aggregate([r["whole"] for r in cases])
    probe = aggregate([r["probe"] for r in cases])
    return dict(slots=len(cases),questions=sum(r["length"] for r in cases),kinds=kinds,
                adopted=adopted,rejected=rejected,b_defeat=[t for t in rejected if t[-1]<0],
                uses=status("adopt"),refusals=status("hold"),probe=probe,whole=whole)


def audit(root):
    rows = recorded("fremont_relay.json")
    ledger = report(rows,root)
    check(wire(ledger)==wire(recorded("fremont_series.json")))
    cases = []
    for n,years in enumerate(BLOCKS):
        scored = recorded(results(n))
        for y in years:
            data = assess(root,y)
            check(sum(v["length"] for v in data["cases"])==scored["years"][str(y)]["count"])
            attempt = ledger["finished"][y]
            key = f"{y}.{attempt}"
            actual = ledger["attempts"][key]["counts"]["C"]
            h,c,r = aggregate([v["probe"] for v in data["cases"]])["selected"]
            check(actual==[8,h,r,c])
            for v in data["cases"]:
                v.update(year=y,attempt=attempt)
                check(v["probe"]["selected"]==v["probe"]["read" if v["adopted"] else "keep"])
                check(v["whole"]["selected"]==v["whole"]["read" if v["adopted"] else "keep"])
                check(int(v["margin"]>2)==v["adopted"])
                cases.append(v)
    first = summary([v for v in cases if v["attempt"]==1])
    complete = summary(cases)
    early = summary([v for v in cases if v["year"]<2020])
    late = summary([v for v in cases if v["year"]>=2020])
    benefits = {}
    for alt in ARMS[1:]:
        pairs = []
        for part in (early,late):
            a = part["whole"]["selected"]
            b = part["whole"][alt]
            pairs.append([v-u for v,u in zip(a,b,strict=True)])
        benefits[alt] = dict(change=pairs,met=all(h>=0 and loss<0 for h,loss,_ in pairs))
    operational = first["slots"]==96 and bool(first["adopted"] and first["rejected"])
    return dict(first=first,complete=complete,early=early,late=late,operational=operational,
                benefits=benefits,across=all(v["met"] for v in benefits.values()),cases=cases)


if __name__=="__main__":
    root = Path(sys.argv[1])
    sys.stdout.buffer.write(wire(audit(root)))
