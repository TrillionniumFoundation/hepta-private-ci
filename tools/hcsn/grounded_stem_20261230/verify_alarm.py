"""Replay published contingency tables and the four-panel pass rule with the standard library."""
import json
from pathlib import Path
from hashlib import sha256

HERE=Path(__file__).resolve().parent


def ok(x,k):
    if not x:
        raise ValueError(k)


def load(k):
    return json.loads((HERE/k).read_bytes())


def verify(d=None):
    d=load("alarm_results.json") if d is None else d
    ok(not d["production"] and d["device_actions"]==0 and d["hia"]>0,"scope")
    ok(sha256((HERE/"ALARM_FROZEN.sha256").read_bytes()).hexdigest()==d["frozen"],"frozen")
    x=load("alarm_physical.json")
    ok(x["old"]==x["back"]!=x["new"]==x["replay"] and x["max_error"]<.25 and
       x["shape"]==[1012,62] and x["coefficients"]==54 and x["act"]["count"]==129,"physical")
    ok(set(d["panels"])=={"mtop_en","mtop_es","mtop_fr","topv2_en"},"panels")
    all_gates={"specialist":True,"transfer":True}
    for panel,item in d["panels"].items():
        ok(sum(item["files"].values())==item["all"]["n"]>=item["fresh"]["n"]>0,"file lengths")
        roots=item["roots"]
        ref=[roots[k] for k in ("CREATE_ALARM","DELETE_ALARM","GET_ALARM")]
        for split in ("all","fresh"):
            group=item[split]
            n=group["n"]
            scores=group["scores"]
            ok(set(scores)==set(item["seals"]) and len(scores)==12,"arms")
            rowcounts=list(map(sum,scores["none"]["table"]))
            ok(sum(rowcounts)==n and sum(rowcounts[:3])==group["positive"]>0,"support")
            if split=="all":
                ok(rowcounts[:3]==ref and sum(roots.values())-sum(ref)==scores["none"]["unavailable"],"gold")
            for name,x in scores.items():
                mat=x["table"]
                ok(len(mat)==4 and all(len(row)==4 and min(row)>=0 for row in mat),"four classes")
                ok(list(map(sum,mat))==rowcounts,"rows")
                correct=sum(mat[i][i] for i in range(3))
                missed=sum(mat[i][-1] for i in range(3))
                wrong=group["positive"]-correct-missed
                outside=sum(mat[-1][:3])
                ok([x[k] for k in ("correct","wrong","unanswered","outside","utility")]==
                   [correct,wrong,missed,outside,correct-6*(wrong+outside)],"totals")
                ok(x["unavailable"]==scores["none"]["unavailable"]<=rowcounts[-1] and
                   0<=x["unavailable_sent"]<=min(outside,x["unavailable"]),"other alarms")
                if name=="none":
                    ok(correct==outside==wrong==0,"null")
                if split=="fresh":
                    parent=item["all"]["scores"][name]["table"]
                    ok(all(i<=j for a,b in zip(mat,parent,strict=True)
                           for i,j in zip(a,b,strict=True)),"subset")
            main=scores["guard_main"]
            old=scores["parent"]
            tr=scores["alarm"]
            c=main["correct"]
            g=dict(recall=c*5>=group["positive"]*3,precision=c>0 and c>=19*(main["wrong"]+main["outside"]),
                   useful=main["utility"]>0,controls=all(main["utility"]>scores[k]["utility"]
                     for k in ("parent","strong","guard_parent","rules")))
            ok(g==group["gates"] and all(g.values())==group["specialist"],"specialist")
            ok(group["transfer"]==(tr["utility"]>old["utility"] and tr["correct"]>=old["correct"]
                                    and tr["outside"]<=old["outside"]),"transfer")
            for k in all_gates:
                all_gates[k]&=group[k]
    ok(all_gates==d["passed"],"summary")
    return all_gates


def negative():
    for i in range(7):
        d=load("alarm_results.json")
        en=d["panels"]["mtop_en"]
        if i==0: en["all"]["scores"]["main"]["table"][1][1]+=1
        if i==1: en["roots"]["GET_ALARM"]+=1
        if i==2: en["fresh"]["scores"]["rules"]["utility"]+=1
        if i==3: d["passed"]["transfer"]=True
        if i==4: en["all"]["gates"]["precision"]=True
        if i==5: d["device_actions"]=1
        if i==6: en["fresh"]["n"]-=1
        try:
            verify(d)
        except ValueError:
            continue
        raise ValueError("not rejected")
    return 7


if __name__=="__main__":
    print(verify(),negative())
