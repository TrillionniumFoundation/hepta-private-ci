"""Compare realized charges and exact Q48 totals. Never select using C outcomes."""
import json
import sys

from share_core import HERE, W, digest, encode, require


def compare(methods, proposal, baseline):
    a,b = methods[proposal],methods[baseline]
    require(len(a)==4 and a.keys()==b.keys(), "support")
    wins = 0
    safe = True
    changes = {}
    for city,x in a.items():
        y=b[city]
        for key in ("queries","verified","pending","not_started"):
            require(x[key]==y[key], "matched tasks")
        n=x["verified"]
        require(n>0, "denominator")
        dr=x["reads"]-y["reads"]
        ds=x["squared"]-y["squared"]
        improves=dr<0 and ds<0
        wins+=int(improves)
        safe &= dr<=3 and 500*ds<=n*W*W
        changes[city]=[dr,ds,n]
    r,s,count = map(sum,zip(*changes.values(),strict=True))
    return dict(proposal=proposal,baseline=baseline,by_city=changes,
                reads=r,squared=s,delta_brier=s/(count*W*W),strict_cities=wins,
                floors=safe,passed=bool(r<0 and s<0 and wins>=3 and safe))


def select():
    file=HERE/"receipt_b.json"
    report=json.loads(file.read_bytes())
    require(report["year"]==2014 and report["chosen"] is None and report["selection"]=="none"
            and report["trained"]==digest(HERE/"receipt_train.json")
            and report["runs"]==digest(HERE/"receipt_runs_b.json"), "B input")
    selected="latest"
    transitions=[]
    for name in ("level","motion"):
        evidence=compare(report["methods"],name,selected)
        if evidence["passed"]:
            selected=name
        transitions.append(dict(evidence,decision="Adopt" if evidence["passed"] else "NoUpdate",
                                selected=selected))
    return dict(plan="259965f9efb39d292af6c26be169365175019bc1",trained=report["trained"],stage="B",
                reviewed=digest(file),selected=selected,steps=transitions)


def application():
    decision=HERE/"receipt_selection.json"
    saved=json.loads(decision.read_bytes())
    require(select()==saved, "B changed")
    arm=saved["selected"]
    reports={}
    for stage in ("c","cold"):
        meta=json.loads((HERE/("receipt_"+stage+".json")).read_bytes())
        ledger=HERE/("receipt_runs_"+stage+".json")
        require(meta["selection"]==digest(decision) and meta["chosen"]==arm and
                meta["trained"]==saved["trained"] and meta["year"]==2015 and
                meta["runs"]==digest(ledger), "consumption")
        reports[stage]=meta,json.loads(ledger.read_bytes())["arms"][arm]
    full,again=reports["c"],reports["cold"]
    methods=full[0]["methods"]
    require(again[0]["methods"]=={arm:methods[arm]} and full[1]==again[1],"cold replay")
    base=compare(methods,arm,"latest")
    strong=[compare(methods,arm,m) for m in ("level","motion","boost","extra") if m!=arm]
    return dict(B=digest(decision),C=digest(HERE/"receipt_c.json"),cold=digest(HERE/"receipt_cold.json"),
                selected=arm,matched=True,replayed=full[1],primary=base,strong=strong,upgrade=arm!="latest" and
                base["passed"],advantage=arm!="latest" and base["passed"] and all(v["passed"] for v in strong))


if __name__=="__main__":
    require(sys.argv[1:] in (["B"],["C"]), "B or C")
    sys.stdout.buffer.write(encode(select() if sys.argv[1]=="B" else application()))
