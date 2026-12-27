"""Registered B replay comparisons. The duration split by payment is exploratory."""
from collections import Counter
from pathlib import Path
import json
import re
import sys

from atomic_trace import ARMS,COLUMNS,YEARS,reference,verify
from cache_tasks import require
from deferred_check import HERE,wire


def validate(data):
    require(data["columns"]==list(COLUMNS) and data["arms"]==list(ARMS),"schema")
    require(data["clock"]==["open","loop","close","cold"],"time fields")
    rows = data["rows"]
    stats = verify(rows)
    require(wire(stats)==wire(data["stats"]),"summary parity")
    for item in rows:
        require(re.fullmatch("[0-9a-f]{64}",item["digest"]),"content digest")
        for p in item["panels"]:
            require(p[0] in (0,1) and (p[0] or not any(p[5:9])),"no worker when abstaining")
    for i in range(4):
        require(Counter(row["arm"] for row in rows[i::4])==dict.fromkeys(ARMS,3),"order balance")
    ref = reference()
    for k,t in stats.items():
        a,b = t["by_payment"]
        require(a[0]==0 and b[0]==39 and b[3]==78,"paid panels")
        require(a[3] in (57,114),"unpaid")
        require(5*b[0]==sum(ref[y]["counts"]["B"][2] for y in YEARS)==195,"reference reads")
    return stats


def comparison(data,stats,left,right):
    def panel(arm,paid):
        return [sum(p[1] for p in row["panels"] if p[0]==paid)
                for row in data["rows"] if row["arm"]==arm]
    def diff(x,y):
        return [a-b for a,b in zip(x,y,strict=True)]
    old,new = stats[left],stats[right]
    score = diff(old["year_score"],new["year_score"])
    full = diff(old["phases"],new["phases"])
    free,paid = [diff(panel(left,i),panel(right,i)) for i in (0,1)]
    require(all(a+b==c for a,b,c in zip(free,paid,score,strict=True)),"year sums")
    wins = sum(v>0 for v in score)
    return dict(score_ns=sum(score),score_wins=wins,all_ns=sum(full),clock_ns=full,
                consistent=sum(score)>0 and wins>=10 and sum(full)>=0,
                unpaid_wins=sum(v>0 for v in free),unpaid_ns=sum(free),paid_ns=sum(paid),
                paired_ns=list(zip(YEARS,score,free,paid,strict=True)))


def audit(a,b):
    outcomes = []
    for data in (a,b):
        stats = validate(data)
        per_arm = {}
        for k,t in stats.items():
            free,paid = t["by_payment"]
            per_arm[k] = dict(score_ns=t["score"],all_ns=sum(t["phases"]),
                              store_commits=free[3]+paid[3],store_ns=free[4]+paid[4],
                              payment_ipc_ns=paid[5],other_ns=free[9]+paid[9])
        contrasts = {key:comparison(data,stats,x,y) for key,x,y in
                     (("delete","base","atomic"),("wal","wal","both"))}
        outcomes.append(dict(arms=per_arm,registered=contrasts))
    require(all(x["digest"]==y["digest"] for x,y in zip(a["rows"],b["rows"],strict=True)),"cross host")
    return dict(hosts=outcomes,across_hosts=all(r["consistent"] for h in outcomes
                for r in h["registered"].values()),cases_per_arm=96,unpaid=57,paid=39,
                pairs=["year","score_saved_ns","unpaid_saved_ns","paid_saved_ns"],
                reads_per_arm=195,implied_payment_commits_per_arm=234,identical_digests=True)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(audit(*(json.loads((HERE/f"atomic_score_{i}.json").read_bytes()) for i in (1,2)))))
