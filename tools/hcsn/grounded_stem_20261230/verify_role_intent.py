"""Standard-library verifier for cross-source role edits and paired accounting."""
from hashlib import sha256
import json
from pathlib import Path
from copy import deepcopy
HERE=Path(__file__).resolve().parent


def require(a,reason):
    if not a:
        raise ValueError(reason)


def verify(r=None):
    if r is None:
        r=json.loads((HERE/"role_intent_results.json").read_bytes())
    need=r["physical"]
    require(r["lock"]==sha256((HERE/"ROLE_INTENT_FROZEN.sha256").read_bytes()).hexdigest(),"lock")
    require(r["device_actions"]==0 and r["authority"] is False and r["hia_calls"]>0,"authority")
    require(need==json.loads((HERE/"role_intent_readback.json").read_bytes()) and
            need["replay"]==need["patched"] and need["patched"]["changed"]==495 and
            need["original"]["physical"]==need["rollback"]["physical"] and need["ACT"]["events"]==129,"readout")
    parent=json.loads((HERE/"intent_results.json").read_bytes())
    dev=r["panels"]["dev"]["seal"]
    require(dev["predictions"]["original"]==parent["seal"]["predictions"]["5_2"] and
            dev["scores"]["original"]==parent["seal"]["scores"]["hcsn"],"reference drift")
    gates=[]
    summary={}
    for k,(n,m,size) in dict(dev=(4500,1000,450),same_source=(3000,100,300),new_source=(160,2920,40)).items():
        panel=r["panels"][k]
        require([panel["inside"],panel["outside"]]==[n,m],"partition")
        results=panel["counts"]
        require(set(results)=={"original","coefficients","dedup","extra","edited","joint","attention","symbolic"},
                "ablations")
        for block in (results,panel["seal"]["predictions"],panel["seal"]["scores"]):
            require(block["joint"]==block["symbolic"]==block["attention"],"reference agreement")
        for arm,x in results.items():
            totals=[x[i] for i in ("correct","wrong","miss")]
            require(sum(totals)==n and x["all_emitted"]==n-x["miss"]+x["outside_false"],"inside")
            require(0<=x["outside_false"]<=x["all_open_outside_false"]<=m and
                    x["wrong"]<=x["all_open_wrong"]<=n-x["correct"],"outside")
            rows=list(x["by_group"].values())
            require(all(sum(q)==size and min(q)>=0 for q in rows) and
                    list(map(sum,zip(*rows)))==totals,"count")
        a,b=results["original"],results["joint"]
        p=panel["paired"]
        require(b["correct"]-a["correct"]==p["inside_gain"]-p["inside_loss"] and
                a["outside_false"]-b["outside_false"]==p["outside_gain"]-p["outside_loss"] and
                0<=p["inside_gain"]<=min(b["correct"],n-a["correct"]) and
                0<=p["inside_loss"]<=min(a["correct"],n-b["correct"]) and
                0<=p["outside_gain"]<=min(a["outside_false"],m-b["outside_false"]) and
                0<=p["outside_loss"]<=min(b["outside_false"],m-a["outside_false"]),"paired")
        checks=dict(more_correct=b["correct"]>a["correct"],no_more_false=b["outside_false"]<=a["outside_false"],
                    at_least_60=5*b["correct"]>=3*n,at_most_5=b["outside_false"]*20<=m)
        if k!="new_source":
            checks["domain_40"]=min(y[0] for y in b["by_group"].values())*5>=2*size
        require(checks==panel["gates"],"threshold")
        if k!="dev":
            gates.append(all(checks.values()))
        summary[k]=(b["correct"],b["outside_false"],all(checks.values()))
    require(r["passes"]==all(gates),"deployment")
    return summary


def negative():
    source=json.loads((HERE/"role_intent_results.json").read_bytes())
    for i in range(6):
        x=deepcopy(source)
        p=x["panels"]["new_source"]
        if i==0:
            x["authority"]=True
        elif i==1:
            x["passes"]=not x["passes"]
        elif i==2:
            p["paired"]["outside_loss"]+=1
        elif i==3:
            p["seal"]["scores"]["attention"]="0"*64
        elif i==4:
            p["counts"]["original"]["correct"]+=1
        else:
            x["panels"]["same_source"]["gates"]["at_least_60"]=True
        try:
            verify(x)
        except ValueError:
            continue
        raise ValueError("unnoticed mutation")
    return 6


if __name__=="__main__":
    print(verify(),negative())
