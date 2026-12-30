"""Post-score audit of prospective gates. Requires the frozen seals, never opens a raw dialogue."""
from pathlib import Path
from hashlib import sha256
import json,sys
from collections import Counter
from copy import deepcopy
D=Path(__file__).resolve().parent
SEAL="0dc8a54d6701f7eab4a7cadb3e08cd29a88523d27cde67612649b27dd51e0dd0"
LOCK="e8e8dcca667f8dfad36a6e123b649273f8f580275744dd913d0c6edc2363a38b"
SPLIT=(("primary","previous","first","tail","current","never"),
       ("seed","flat","transfer","reverse","agree"))
LANGS=("en","zh")


def need(ok,reason):
    if not ok: raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def export(raw):
    source=read(raw)
    need(source["split"]=="test" and source["predictions"]==SEAL and not source["device_actions"],"prediction identity")
    for lang in LANGS:
        for i,keys in enumerate(SPLIT):
            out={k:source["results"][lang][k] for k in keys}
            dest=D/("venue_test_%s%d.json"%(lang,i))
            with dest.open("x") as f:
                print(json.dumps(out,sort_keys=True),file=f)


def total(data,pairs):
    table={}
    for k,r in data.items():
        a=r["by_group"]["all"]
        p=pairs["arms"][k]
        req=a["call"]
        exact=a["timely_exact_request"]
        wrong=a["timely_wrong_arguments"]
        miss=a["omitted_call"]
        clash=a["timely_possible_unresolved"]
        extra=a["early_or_extra_call"]
        need(exact+wrong+miss+clash==req and exact+wrong+clash+extra==a["would_call"],"request accounting")
        need(all(p.get(t,0)==v for t,v in [("ok",exact),("bad",wrong),("miss",miss),
             ("unclear",clash),("extra",extra)]),"paired aggregates")
        need(a["size"]==sum(p.get(t,0) for t in ("ok","bad","miss","unclear","idle","extra")),"support")
        table[k]=dict(calls=req,full=exact,wrong=wrong,unknown=clash,miss=miss,extra=extra,
                      positive=p["positive_dialogs"],whole=p.get("all_requests_and_no_extra",0),
                      names_wrong=p.get("any_name_error",0),rows=a["size"])
    return table


def evaluate(data,pairs):
    rows=total(data,pairs)
    ours=rows["primary"]
    passed=dict(minimum=4*ours["full"]>=3*ours["calls"],
                zero_early=ours["extra"]==0,zero_wrong=ours["wrong"]==0,
                better_tail=ours["full"]>rows["tail"]["full"],
                better_current=ours["full"]>rows["current"]["full"])
    diffs={}
    for k,r in rows.items():
        if k=="primary":continue
        c=pairs["to_primary"][k]
        gain=sum(v for key,v in c.items() if key.startswith("request_") and key.endswith("_to_ok") and key!="request_ok_to_ok")
        loss=sum(v for key,v in c.items() if key.startswith("request_ok_to_") and key!="request_ok_to_ok")
        wins=c.get("dialog_0_to_1",0)
        losses=c.get("dialog_1_to_0",0)
        need(gain-loss==ours["full"]-r["full"] and wins-losses==ours["whole"]-r["whole"],"paired differences")
        diffs[k]=dict(request_gains=gain,request_losses=loss,dialog_gains=wins,dialog_losses=losses)
        if k in ("previous","seed"):
            passed[k+"_better_requests"]=gain>loss
            passed[k+"_better_dialogues"]=wins>losses
            passed[k+"_no_regressions"]=loss==0
            passed[k+"_no_extra_risk"]=ours["wrong"]<=r["wrong"] and ours["unknown"]<=r["unknown"]
    return dict(table=rows,against=diffs,checks=passed,stable_theta=ours["full"]>rows["flat"]["full"])


def run():
    source=D/"booking_test_seal1.json"
    need(sha(source)==SEAL and sha(D/"venue_frozen.sha256")==LOCK,"frozen")
    seal=read(source)
    pairs=read(D/"booking_test1_pair.json")
    need(pairs["seal"]==SEAL and seal["lock"]==LOCK and seal["split"]=="test","versions")
    result={}
    sums={k:Counter() for k in sum(SPLIT,())}
    for lang in LANGS:
        data={}
        for i,keys in enumerate(SPLIT):
            part=read(D/("venue_test_%s%d.json"%(lang,i)))
            need(set(part)==set(keys),"arm list")
            data.update(part)
        rep=seal["reports"][lang]
        need(set(data)==set(rep) and len({r["input_sha256"] for r in rep.values()})==1,"input identity")
        result[lang]=evaluate(data,pairs["pairs"][lang])
        for k,row in result[lang]["table"].items():
            need(row["rows"]==rep[k]["rows"],"row count")
            sums[k].update(row)
    return dict(split="test",observed=result,combined=sums,
                meets_all=all(all(x["checks"].values()) for x in result.values()),
                stable_theta=all(x["stable_theta"] for x in result.values()),
                external_actions=0,automatic_deployment=False)


if __name__=="__main__":
    if len(sys.argv)>1:
        export(Path(sys.argv[1]))
    print(json.dumps(run(),sort_keys=True))
