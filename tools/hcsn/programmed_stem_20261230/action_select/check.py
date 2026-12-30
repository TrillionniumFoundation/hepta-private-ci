"""Verify invariants, leakage boundaries, and paired scoring without accessing any device."""
import json,sys,itertools
from pathlib import Path
from fetch import check,HERE
from selector import W,TARGET,Model,ARMS
from decode import Box,center,inside,near,observation,episode,label
from evaluate import locked,Stats


def varint(n):
    out=bytearray()
    while n>=128:
        out.append(128|(n&127))
        n>>=7
    return bytes(out)+bytes([n])


def field(k,b):
    return varint(8*k+2)+varint(len(b))+b


def example(answer,later):
    kv={"goal":[b"organize"],"step_instructions":[b"Tap violet",later],
        "accessibility_trees":[b"first",later,b"final"],"actions":[answer,b"null"]}
    obj=field(1,field(1,b"episode_id")+field(2,field(3,field(1,b"\x05"))))
    for key,values in kv.items():
        raw=b"".join(field(1,v) for v in values)
        obj+=field(1,field(1,key.encode())+field(2,field(1,raw)))
    return field(1,obj)


def synthetic():
    raw=example(b'{"action_type":"click","x":2,"y":3}',b"next")
    altered=example(b"malformed answer",b"changed")
    x=episode(raw)
    check(b"actions" not in x and observation(x,0)==observation(episode(altered),0),"time and label isolation")
    check(label(episode(raw,True),0)==(2,3),"ground truth")
    q=Model()
    frame=(0,0,100,200)
    a=Box((1,1,20,20),"button",("violet",),(),False)
    b=Box((31,1,50,20),"button",("amber",),(),False)
    twin=Box(b.rect,b.role,a.names,b.hints,b.selected)
    def choose(cmd,items):
        return q.predict("organize",cmd,frame,items)[ARMS.index("main")]
    check(choose("Tap Violet",[a,b])==0,"first title")
    check(choose("Tap Violet",[b,a])==1,"index permutation")
    check(choose("Tap Amber",[a,b])==1,"different object")
    check(choose("Tap Violet",[a,twin])==-1,"duplicate")
    check(choose("Tap Violet",[])==-1,"empty")
    check(choose("Long press Violet",[a,b])==-1,"different action")
    check(not inside(a.rect,(20,20)) and near(a.rect,center(a.rect),frame),"rectangle")
    check(sum(max(w,0) for i,w in enumerate(W["weights"]) if i not in TARGET)<W["threshold"],"missing target")
    # Exact equality on every single binary axis implies equality of the sums.
    for i in range(len(W["weights"])):
        for bit in (0,1):
            s=[0]*len(W["weights"])
            s[i]=bit
            check(q.score(s,True)[0]==W["weights"][i]*bit,"basis")
    t=Stats()
    output=tuple(-1 for _ in ARMS)
    t.add([(("",(),frame,output),None)])
    check(not t.summary()["arms"]["main"]["tasks_click_exact"],"all-negative task")


def verify(data,crc):
    check(data["lock"]==locked(),"lock")
    check(len(crc)==len(data["files"]),"crc files")
    for a,b in zip(data["files"],crc,strict=True):
        check(all(a[k]==b[k] for k in ("shard","bytes","sha256","complete")),"verified frames")
    group=data["groups"]
    whole=group["all"]["counts"]
    check(whole["rows"]==data["info"]["steps"],"all rows")
    check(whole["tasks"]+data["exclusion"]["empty"]==sum(x["complete"] for x in crc),"whole tasks")
    check(whole["boxes"]*len(W["weights"])==data["hia_calls"],"native calls")
    check(group["strict"]["counts"]["tasks"]<=whole["tasks"]-data["exclusion"]["any"],"de-duplication")
    for k,g in group.items():
        c=g["counts"]
        check(c["rows"]==c["clicks"]+c["nonclick"],"count")
        check(c["center5"]<=c["cover"]<=c["clicks"],"candidate oracle")
        check(c["unique_cover"]<=c["cover"]<=c["hit_boxes"]<=c["boxes"],"box positives")
        check(c["all_reachable_tasks"]<=c["click_tasks"]<=c["tasks"],"reachability")
        check(g["arms"]["main"]==g["arms"]["integer"],"direct formula")
        for arm,a in g["arms"].items():
            check(a["hit"]+a["wrong"]+a["miss"]==c["clicks"],"short press")
            check(a["stay"]+a["false_click"]==c["nonclick"],"other")
            check(a["hit"]+a["error"]==a["selected"]==c["rows"]-a["refusal"],"abstention")
            check(a["hit"]-4*a["error"]==a["utility4"],"utility")
            check(a["near"]<=a["hit"]<=c["cover"],"hit")
            check(a["tasks_click_exact"]<=c["all_reachable_tasks"],"trajectory")
            check(a["tasks_clean_hit"]+a["tasks_error"]==a["tasks_acted"],"acted")
            if arm in ("stop","no_target"):
                check(not a["selected"],"structural abstention")
    pairs=data["paired"]
    for arm in ("high","direct_exact","direct_span","direct_object","no_type","no_role","no_target"):
        check(sum(pairs.get(arm+"_"+s,0) for s in ("gain","loss","tie"))==group["strict"]["counts"]["rows"],"pairs")


if __name__=="__main__":
    synthetic()
    for k,m in (("DEVELOPMENT","DEV"),("HOLDOUT","HOLD")):
        verify(json.loads((HERE/(k+".json")).read_bytes()),json.loads((HERE/("CRC_"+m+".json")).read_bytes()))
    print("verified")
