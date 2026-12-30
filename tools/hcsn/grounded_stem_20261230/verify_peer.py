"""Standard-library checks for denominators, HIA readout seals and paired transitions."""
import json
from pathlib import Path
from hashlib import sha256

HERE=Path(__file__).resolve().parent


def require(ok,name):
    if not ok:
        raise ValueError(name)


def read(f):
    return json.loads((HERE/f).read_text(encoding="utf8"))


def verify(result=None,plan=None,post=None):
    plan=read("peer_plan.json") if plan is None else plan
    result=read("peer_results.json") if result is None else result
    post=read("peer_post.json") if post is None else post
    require(not (result["production"] or result["device_actions"] or plan["authority"] or plan["labels_used"]),"scope")
    require(sha256((HERE/"PEER_FROZEN.sha256").read_bytes()).hexdigest()==result["frozen"],"protocol")
    require(result["overlap_ids"]==0 and result["calls"]>0,"protocol")
    parent=read("massive_readback.json")["0.1B"]["edited"]
    for arm in ("audited","proposals"):
        a=plan[arm]
        require(len({(x["event"],x["intent"]) for x in a["log"]})==len(a["log"])==a["accepted"],"edit")
        require(a["accepted"]+sum(a["failures"].values())==a["investigated"]==min(128,a["candidates"]),"accounting")
        for x in a["log"]:
            require(-12<=x["before"]<x["after"]<=12,"delta")
            for part in (("audit","proposal") if arm=="audited" else ("proposal",)):
                u=x[part]
                require(u["gain"]>0 and u["loss"]==u["free_loss"]==0,"locality")
    for row,proof in zip(plan["audited"]["log"],plan["commits"],strict=True):
        require(proof["parent"]==parent==proof["restored"]!=proof["child"]==proof["replay"] and
                0<=proof["maximum"]<.25 and row["digest"]==proof["h"],"physical write")
        parent=proof["child"]
    fields=("miss","wrong","correct")
    for label,n in (("development",2974),("reserved",2033)):
        v=result[label]
        require(v["groups"]==n,"groups")
        rows=v["score"]
        b,a=rows["baseline"],rows["audited"]
        t=v["teacher"]
        delta=v["against_parent"]["replace"]
        require(sum(t.values())==delta["changed"] and t["gain"]==delta["gain"] and
                t["harm"]==delta["loss"] and rows["replace"]["joint"]==b["joint"]+t["gain"],"direct")
        for k,row in rows.items():
            require(set(row["per"])==set(("zh","en","es","fr")),"languages")
            require(all(min(part.values())>=0 and sum(part.values())==n for part in row["per"].values()),"local")
            for name in fields:
                require(row["total"][name]==sum(x[name] for x in row["per"].values()),"total")
            require(0<=row["joint"]<=min(x["correct"] for x in row["per"].values()),"joint")
        for name in ("audited","proposals"):
            require(v["seal"][name]["weights"]==plan[name]["weights"],"final")
            if label=="development":
                require(v["seal"][name]["predictions"]==plan[name]["predictions"],"initial")
        last=b
        count=len(plan["commits"])
        for j in range(1,count+1):
            d=v["individual"][str(j)]
            cur=rows[str(j)]
            paired(last,cur,d,n)
            require(v["seal"][str(j)]["weights"]==plan["commits"][j-1]["h"],"intermediate")
            last=cur
        require(last==a,"terminal")
        for k,d in v["against_parent"].items():
            paired(b,rows[k],d,n)
        gates=dict(transactions=count>=3,correct=a["total"]["correct"]>b["total"]["correct"],
                   each=all(a["per"][k]["correct"]>=b["per"][k]["correct"] for k in a["per"]),
                   wrong=a["total"]["wrong"]<=b["total"]["wrong"],joint=a["joint"]>=b["joint"],
                   better_than_proposal=a["total"]["correct"]>rows["proposals"]["total"]["correct"])
        require(gates==v["gates"] and all(gates.values())==v["passed"],"eligibility")
        for key,q in post[label].items():
            flow=q["flow"]
            require(q["groups"]*4==q["n"]==sum(map(sum,flow)) and 0<=q["no_event"]<=flow[0][0],"matrix")
            for i,field in enumerate(fields):
                require(sum(flow[i])==q["start"]["total"][field] and
                        sum(x[i] for x in flow)==q["end"]["total"][field],"column")
                for j in range(3):
                    goal=flow[i][j] if i!=j else q["wrong_to_different_wrong"] if i==1 else 0
                    require(q["with_peer"][i][j]+q["no_peer"][i][j]==goal,"decomposition")
            if key=="all":
                require(q["groups"]==n and all(q[k][f]==z[f] for k,z in (("start",b),("end",a))
                                               for f in ("total","joint")),"posthoc")
    return dict(commits=len(plan["commits"]),passed=result["reserved"]["passed"])


def paired(b,a,d,n):
    require(0<=d["gain"]+d["loss"]<=d["changed"]<=4*n and
            sum(d["pairs"])==n and min(d["pairs"])>=0 and
            sum((k-4)*x for k,x in enumerate(d["pairs"]))==d["gain"]-d["loss"]==
            a["total"]["correct"]-b["total"]["correct"] and
            d["extra_wrong"]==a["total"]["wrong"]-b["total"]["wrong"],"paired")


def negative():
    for i in range(8):
        r,p,s=map(read,("peer_results.json","peer_plan.json","peer_post.json"))
        if i==0: p["commits"][0]["child"]="0"*64
        if i==1: p["audited"]["log"][1]["audit"]["gain"]=0
        if i==2: r["reserved"]["passed"]=True
        if i==3: r["reserved"]["score"]["audited"]["per"]["zh"]["correct"]+=1
        if i==4: r["reserved"]["individual"]["1"]["pairs"][0]+=1
        if i==5: s["reserved"]["new_groups"]["flow"][0][0]+=1
        if i==6: r["reserved"]["teacher"]["gain"]+=1
        if i==7: r["production"]=True
        try:
            verify(r,p,s)
        except ValueError:
            continue
        raise ValueError("missed mutation")
    return 8


if __name__=="__main__":
    print(verify(),negative())
