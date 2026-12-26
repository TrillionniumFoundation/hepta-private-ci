"""Score only after the D order digests are fixed. Export masks to the controlled witness process."""
from collections import Counter
import json
from pathlib import Path
import sys
import zlib

from intent_host import ROW, SYSTEMS
from intent_pack import ARMS
from sense_prepare import HERE, check, digest, pin, put
from trace_source import rows

SOURCE = "6536cf48a739b3f6eada74fa6aa89fcbb345bf04c6586cc44e0b58757b864bdd"
ORDERS = ("2d125f88ef1dd9137e6ea53ab2c06ffce1e21d4d08813502daa579da51eea0cf",
          "a138ab46f672cd9a4d0ea27c094d3fec5ef068b6ba57cee0bbff414aecff6816")
COMPARE = ("base","exact_safe","one")


def evaluate(retained):
    totals = {}
    for name in (*COMPARE,"issued"):
        hits = [answers[name]==gold for answers,gold in retained]
        gains = sum(not h and a["issued"]==g for h,(a,g) in zip(hits,retained,strict=True))
        losses = sum(h and a["issued"]!=g for h,(a,g) in zip(hits,retained,strict=True))
        totals[name] = dict(correct=sum(hits),gained=gains,lost=losses,
                            false_booking=sum("BookRestaurant" in a[name]-g for a,g in retained),
                            exact_many=sum(a[name]==g and len(g)>1 for a,g in retained))
    for row in totals.values():
        check(row["correct"]+row["gained"]-row["lost"]==totals["issued"]["correct"],"paired")
    changed = sum(a["base"]!=a["issued"] for a,_ in retained)
    protected = sum(len(a["base"])>1 for a,_ in retained)
    return dict(n=len(retained),changed=changed,protected=protected,
                truth_size=dict(Counter(len(g) for _,g in retained)),counts=totals,
                win=all(totals["issued"]["correct"]>totals[k]["correct"] for k in COMPARE))


def run(folder,out):
    check(digest(HERE/"follow_source.json")==SOURCE,"D inputs")
    sources = json.loads((HERE/"follow_source.json").read_bytes())["domains"]
    report = {}
    records = bytearray()
    for d,k in enumerate(SYSTEMS):
        f = HERE/("follow_"+k+"_orders.json")
        check(digest(f)==ORDERS[d],"D orders")
        order = json.loads(f.read_bytes())
        spec = sources[k]
        model = order["proposal_api"]
        check(order["inputs"]==SOURCE and order["phase"]=="D" and order["arm"]==ARMS[order["index"]],"role")
        check(model["domain"]==k and model["features"]==spec["free"],"order domain")
        vocab = model["vocabulary"]
        labels = vocab+(["atis_day_name"] if d==0 else [])
        def mask(ans):
            return sum(1<<labels.index(z) for z in ans)
        p = folder/k
        files = [p/"orders"/"all",p/"orders"/"chosen",p/"judge"/"items",p/"group"/"items"]
        check(list(map(digest,files))==[model["proposals"],order["emitted"],spec["judge"],spec["group"]],"channels")
        groups = {"all":[], "unseen":[], "strict":[]}
        extra = 0
        for i,(options,issued,truth,grp) in enumerate(zip(*map(rows,files),strict=True)):
            _,_,pred,_,_ = options
            a = {name:frozenset(pred[name]) for name in COMPARE}
            a["issued"] = frozenset(issued[1])
            gold = frozenset(truth[1])
            check(issued[1]==pred[order["arm"]] and len(issued[1])==len(a["issued"]),"issued output")
            check(all(z<=set(vocab) for z in a.values()) and 1<=len(gold)<=3,"label domain")
            check(len(a["base"])<2 or a["base"]==a["issued"],"protected multi")
            check("BookRestaurant" not in a["issued"]-a["base"],"protected booking")
            extra += int(not gold<=set(vocab))
            check(grp[1] in (0,1,2),"group")
            for cut,bucket in enumerate(groups.values()):
                if grp[1]>=cut:
                    bucket.append((a,gold))
            records.extend(ROW.pack(d,2,order["index"],1,i,mask(a["base"]),mask(a["issued"]),mask(gold)))
        check(list(map(len,groups.values()))==[spec[x] for x in ("n","novel","strict")],"D counts")
        report[k] = dict(unknown=extra,groups={name:evaluate(v) for name,v in groups.items()})
    put(out,zlib.compress(records,level=9))
    win = all(v["groups"][g]["win"] for v in report.values() for g in ("all","strict"))
    return dict(code=digest(Path(__file__)),inputs=SOURCE,orders=ORDERS,domains=report,win=win,
                cases=pin(records),size=len(records),violations=0,independently_curated=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
