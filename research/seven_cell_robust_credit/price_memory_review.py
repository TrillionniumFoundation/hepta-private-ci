"""Read only aggregate records and cross-check all stored comparisons without fitting models."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = tuple(v+str(k) for v in "FSTMW" for k in (0,1))
FIXED = ("old","flat","slow","median","mixed","wrong_day")
MAIN = "M1"


def pin(p):
    return sha256((HERE/p).read_bytes()).hexdigest()


def load(p):
    return json.loads((HERE/p).read_bytes())


def check(condition):
    if not condition:
        raise ValueError("mismatch")


def records(label):
    rows = []
    for w in range(3):
        report = load(f"price_memory_{label}{w}.json")
        historic = f"{label}_results{w}.json"
        check(report["label"]==label and report["wave"]==w and report["results"]==pin(historic))
        check(report["code"]==pin("price_memory.py") and report["kernel"]==pin("weekly_kernel.json"))
        check(set(report["trace"])==set(report["training"])==set(ARMS) and len(report["groups"])==10)
        for row,old in zip(report["groups"],load(historic)["groups"],strict=True):
            check(set(row)==set(ARMS))
            for key in (*FIXED,"G"):
                row[key] = [old[key][k] for k in ("loss","hits","reads")]+[0]
            check(row["F0"][:3]==row["flat"][:3] and row["S0"][:3]==row["slow"][:3])
            check(all(len(v)==4 and v[2]==old["G"]["reads"] and min(v)>=0 and
                      all(type(k)==int for k in v) for v in row.values()))
            rows.append(row)
    check(len(rows)==30)
    return rows


def total(rows,key,j):
    return sum(r[key][j] for r in rows)


def summary(rows,arm,base):
    delta = [(row[base][0]-row[arm][0],row[arm][1]-row[base][1]) for row in rows]
    sums = [sum(s) for s in zip(*delta,strict=True)]
    phase = [[sum(s) for s in zip(*delta[i:i+10],strict=True)] for i in (0,10,20)]
    drop = [[u-v for u,v in zip(sums,r,strict=True)] for r in phase]
    wins = sum(v[0]>0 for v in delta)
    return dict(gain=sums,groups=[wins,sum(v[0]==0 for v in delta),sum(v[0]<0 for v in delta)],
                periods=phase,worst_drop=[min(v) for v in zip(*drop,strict=True)],
                passed=wins>=24 and sums[1]>=0 and all(x[0]>0 for x in phase))


def report(label):
    rows = records(label)
    best = min(FIXED,key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    contests = {key:summary(rows,key,"G") for key in ARMS}
    totals = {key:[total(rows,key,j) for j in range(4)] for key in (*ARMS,"G",*FIXED)}
    strongest = summary(rows,MAIN,best)
    checks = {key:summary(rows,MAIN,key) for key in ("F1","T1","W1","M0")}
    interactions = {k:[totals[MAIN][j]-totals["M0"][j]-totals[k+"1"][j]+totals[k+"0"][j]
                       for j in (0,1)] for k in ("F","T","W")}
    return dict(total=totals,versus_gepa=contests,best_fixed=best,against_best=strongest,ablation=checks,
                interaction_loss_hits=interactions,
                passed=contests[MAIN]["passed"] and strongest["gain"][0]>0 and strongest["gain"][1]>=0)


if __name__=="__main__":
    print(json.dumps({k:report(k) for k in ("retention","coverage")},sort_keys=True,indent=2))
