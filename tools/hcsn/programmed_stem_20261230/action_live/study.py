"""Compare policies on an unmodified external X.Org application."""
from reader import *
from cases import CASES,REJECT
from collections import Counter


def preflight():
    with session() as p:
        lcd=LCD(p)
        root=Executor(p,lcd)
        c=Controller("hia")
        out=[]
        for i in (0,3,4,8,12,13):
            result=root.run(c,CASES[i][0])
            out.append([i,result])
        return out


def experiment():
    runs=[]
    for xy in ((40,50,""),(270,130,"300x500")):
        with session(*xy) as p:
            if not runs:
                lcd=LCD(p)
            root=Executor(p,lcd)
            asks=tuple(row[0] for row in CASES)+REJECT
            policies={arm:Controller(arm) for arm in ("direct","hia","zero","flat","no_lcd")}
            trials={a:{} for a in policies}
            start=lcd.n
            observed=p.reads
            calibration=p.presses
            for i,q in enumerate(asks):
                arms=["direct","hia"][::1 if i%2==0 else -1]
                if not runs and i<len(CASES):
                    arms.extend(["flat","zero"])
                    if i>=12:
                        arms.append("no_lcd")
                for arm in arms:
                    trials[arm][str(i)]=root.run(policies[arm],q)
            check(sum(t["presses"] for a in trials.values() for t in a.values())+calibration==p.presses,"click ledger")
            check(p.reads-observed==lcd.n-start,"read ledger")
            runs.append(dict(window=p.window[2:4],lcd=p.lcd[2:4],code=lcd.fingerprint,
                             presses=p.presses,calibration=calibration,calibration_reads=observed,
                             reads=lcd.n-start,trials=trials,
                             calls={a:c.calls for a,c in policies.items()}))
    return runs
