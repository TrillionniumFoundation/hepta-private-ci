"""Read the published receipts with the standard library, without accessing user data."""
from datetime import datetime
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent


def read(key):
    return json.loads((ROOT/(key+".json")).read_bytes())


def check(value):
    if not value:
        raise ValueError("joint record differs")


def history(old,delta):
    check(len(delta)==len(old["through"])==2)
    begin = datetime.fromisoformat(old["history"]["first"])
    end = datetime.fromisoformat(old["history"]["last"])
    heads = list(old["through"])
    counts = list(old["history"]["counts"])
    for i,commits in enumerate(delta):
        for h,parent,when in commits:
            check(parent==heads[i] and len(h)==40 and int(h,16)>0)
            heads[i] = h
            counts[i] += 1
            end = max(end,datetime.fromisoformat(when.replace("Z","+00:00")))
    return dict(heads=heads,counts=counts,first=begin.isoformat(),last=end.isoformat(),
                seconds=int((end-begin).total_seconds()))


def cost():
    rows = [read("menu_cost_"+k) for k in ("x86","arm")]
    check(rows[0]["actions"]==rows[1]["actions"] and rows[0]["result"]==rows[1]["result"])
    for obj in rows:
        check(not obj["production"] and not obj["settlement"])
        for k,data in obj["ns"].items():
            check(len(data)==19)
            for key,pairs in data.items():
                check(len(pairs)==10)
                for i,values in enumerate(zip(*[(u,v,u+v) for u,v in pairs])):
                    a = sorted(values)
                    check(a[0]>0 and obj["quartiles"][k][key][i]==[a[2],(a[4]+a[5])/2,a[7]])
    results = {}
    for name,row in rows[0]["result"].items():
        a = row["scores"]
        t = {k:sum(v[4:]) for k,v in a.items()}
        check(row["wins"][0]-row["wins"][1]==t["direct"]-t["ce80"]==row["paired"]["delta"])
        check(any(x<y for x,y in zip(a["direct"][4:],a["ce80"][4:])))
        results[name] = [t[k] for k in ("direct","lin80","ce80")]
    check(len(results)==4)
    return results


def withdrawals():
    r,s = [read("menu_retract_"+k) for k in ("x86","arm")]
    for doc in (r,s):
        for row in doc["runs"].values():
            check(all(0<=v<1e-9 for v in row.pop("errors").values()))
            check(row["checks"]==216 and row["exits"]==108 and row["unwanted"]==72)
    check(r==s and len(r["runs"])==4)
    return {"transitions":sum(v["checks"] for v in r["runs"].values()),
            "max_changed":max(v["worst"][2] for v in r["runs"].values())}


def report():
    old = read("evidence_menu")
    hist = history(old,read("commits_heads"))
    check(hist["counts"]==[469,106] and hist["seconds"]==85884)
    check(old["reproduced"]==23 and not old["production"] and not old["settlement"])
    scan = read("scan190")
    main = read("main195")
    check(main["base"]==scan[0]["main"] and main["chain"]==scan[1]["main"])
    check(sum(z["heads"] for z in scan)==6347)
    check(read("review190")["qualified"]==0)
    review = read("review_main195")
    check(review["composed"]["mean"]<0<review["composed"]["J"])
    fee = read("menu_mix")["fees"]
    check([fee[k]["eligible"] for k in ("0","0.0001","0.001","1")]==[255,215,0,0])
    obj = read("menu_objective")
    check(obj["decisions"]==len(obj["scores"])*2320==417600)
    return dict(history=hist,main=[main["head"],main["chain"]],withdrawals=withdrawals(),
                fresh_scores=cost(),replayed_before_heads=old["reproduced"],production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,separators=(",",":")))
