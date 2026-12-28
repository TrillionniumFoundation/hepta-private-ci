"""Recompute all count and sign decisions and the medians from each timing log."""
from fractions import Fraction as F
from math import comb
from statistics import median
import sys

from massive_data import ROOT,checked
from massive_panel import body,require

FROZEN="4820087d74d215822a0a89f82871af2b08c99723550d0fc91b83bc6f03f73b92"
STUDY="b57b8ceab8bc2f341d9390992a03853ae16d08398dd9a3528881e104c434098a"
CLOCKS={"local":"f31d1cbed37deae7c5439ab355c194973f2b6efd55521bd41b7847cacb5c90a0",
        "desktop":"c01003ca2b9e67a273a5a38ed0d85b65d698c19e89baa68f9803a4486a64e243"}
KEYS=("four","six","reserve")


def verify(row,n,count):
    h=row["hits"]
    controls={"bp","bp16","menu","rival","prior","ridge"}
    require(row["requests"]==count and set(h)==controls|{"direct"}
            and all(0<=v<=count for v in h.values()) and set(row["effects"])==controls,"counts")
    for k,v in row["effects"].items():
        w,l=v["wins"],v["losses"]
        require(w+l+v["ties"]==n and 0<=w<=v["rescued"] and 0<=l<=v["lost"]
                and v["gain"]==v["rescued"]-v["lost"]==h["direct"]-h[k]
                and h["direct"]>=v["rescued"] and h[k]+v["rescued"]<=count,"paired hits")
        tail=F(sum(comb(w+l,j) for j in range(l+1)),2**(w+l))
        require(F(v["tail"])==tail and v["meets"]==(120*tail<=1),"complement")
    ok=h["direct"]==max(h.values())
    require(ok==row["noninferior_counts"],"ranking")
    return h["direct"]-h["bp"],ok,row["effects"]["bp"]["meets"]


def audit():
    d=checked(ROOT/"feedback_study.json",STUDY)
    frozen=checked(ROOT/"feedback_frozen.json",FROZEN)
    require(d["frozen"]==FROZEN and d["sign_threshold"]==frozen["sign_threshold"]=="1/120"
            and not d["promotion"] and not d["old_gate_changed"],"design")
    ledger={}
    for w in ("0","3"):
        entry=d["results"][w]
        gates=[]
        failed=[]
        for scope,sizes in [("all",(4524,6786,3000)),("clean",(4422,6519,2998))]:
            rows=[verify(entry[scope][k],n,m) for k,n,m in zip(KEYS,(1131,1131,150),sizes,strict=True)]
            signs=all(v[2] for v in rows)
            count=all(v[1] for v in rows) and rows[2][0]>0 and max(v[0] for v in rows[:2])>0
            gates.append(dict(counts=count,signs=signs))
            failed.extend([scope+"/"+k for k,(_,_,ok) in zip(KEYS,rows,strict=True) if not ok])
        passed=all(all(v.values()) for v in gates)
        require(entry["gates"]==gates and entry["pass_both"]==passed,"verdict")
        ledger[w]=dict(passed=passed,failed_signs=failed)
    speed={}
    for machine,pin in CLOCKS.items():
        name="feedback_bench.json" if machine=="local" else "feedback_desktop_bench.json"
        doc=checked(ROOT/name,pin)
        require(doc["frozen"]==FROZEN and set(doc["cases"])==set(frozen["choices"]),"timings")
        speed[machine]={}
        for name,record in doc["cases"].items():
            for k in ("bp","direct"):
                times=record["chosen"][k]
                grid=record["grid"][k]
                require(len(times)==31 and len(grid)==3 and all(0<a<=b for a,b in times)
                        and min(grid)>0,"cost")
                med=[sorted(v)[15] for v in zip(*times,strict=True)]+[median(grid)]
                require(record["median_ns"][k]==med,"median")
            m=record["median_ns"]
            speed[machine][name]=[str(F(a,b)) for a,b in zip(m["bp"],m["direct"],strict=True)]
    for w,row in ledger.items():
        row["time_pass"]=all(F(v)>1 for t in "AB" for data in speed.values() for v in data[t+w][:2])
        row["joint"]=row["passed"] and row["time_pass"]
    return dict(bench=CLOCKS,study=STUDY,selection=FROZEN,speed=speed,conditions=ledger)


if __name__=="__main__":
    sys.stdout.buffer.write(body(audit())+b"\n")
