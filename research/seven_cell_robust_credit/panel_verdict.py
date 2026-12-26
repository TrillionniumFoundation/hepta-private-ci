"""Apply the two archived decision rules to all four panels, including zero-use columns."""
import json

from sense_prepare import HERE,check,digest


def read(name):
    return json.loads((HERE/name).read_bytes())


def apply():
    primary = {}
    nested = {}
    files = ["PANEL_PROTOCOL.md","WATCH_PLAN.md","panel_verdict.py"]
    cols = 0
    for phase in ("B","C"):
        panel = read(f"panel_{phase}.json")
        watch = read(f"watch_{phase}.json")
        files.extend([f"panel_{phase}.json",f"watch_{phase}.json"])
        for name,group in panel["groups"].items():
            n = group["source"]["columns"]
            series = group["trials"]
            check(n*group["steps"]==series,"extent")
            ok = group["totals"]["both"]["exhausted"]<=group["totals"]["reserve"]["exhausted"]
            check(ok==group["exhaustion_ok"],"cash")
            for key,r in group["gaps"].items():
                check(r["win"]+r["lose"]+r["tie"]==n,"columns")
                check(r["net"]==group["totals"]["both"]["net"]-group["totals"][key]["net"],"net")
                good = r["net"]>series and r["win"]>r["lose"] and r["without_two"]>0
                check(r["passed"]==good,"threshold")
                ok &= good
            check(group["passed"]==ok,"primary")
            primary[name] = dict(phase=phase,trials=series,columns=n,passed=ok)
            if phase!="C":
                continue
            cols += n
            secondary = watch["groups"][name]
            check(secondary["trials"]==series,"same tasks")
            arms = secondary["arms"]
            detail = {}
            for k,r in secondary["pair"].items():
                check(r["wins"]+r["losses"]+r["ties"]==n,"pairs")
                check(r["net"]==arms["admit"]["net"]-arms[k]["net"],"paired returns")
                detail[k] = dict(mean=r["net"]>series,majority=r["wins"]>r["losses"],
                                 trimmed=r["without_two"]>0)
            cash = arms["admit"]["exhausted"]<=arms["buy"]["exhausted"]
            passed = all(detail["matched"].values())
            nested[name] = dict(match=passed,cash=cash,details=detail,
                                eligible=cash and passed and all(all(v.values()) for v in detail.values()))
    check(0<cols<=2048 and len(primary)==4 and len(nested)==2,"panel count")
    return dict(primary=primary,secondary=nested,eligible=all(x["passed"] for x in primary.values()),
                matched=all(x["match"] for x in nested.values()),
                upgrade=all(x["eligible"] for x in nested.values()),columns_C=cols,
                trials=sum(x["trials"] for x in primary.values()),code={k:digest(HERE/k) for k in files})


if __name__=="__main__":
    print(json.dumps(apply(),sort_keys=True,indent=2))
