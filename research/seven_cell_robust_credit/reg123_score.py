"""All reference labels are separate from the action producers. Ties fail the primary comparison."""
from pathlib import Path
import json,sys
from lineage_source import wire,check,digest
from reg123_freeze import file,DOMAINS
from reg123_route import LOCK,RULES,BASES,TEST_D

CONTROL=RULES[:7]+BASES
ALL=RULES+BASES


def tally(rows,truth,choices,items):
    equal=[i for i in items if rows[i][0]==rows[i][2]]
    ids=[i for i in items if rows[i][0]!=rows[i][2]]
    easy=sum(rows[i][0]==truth[i] for i in equal)
    correct={}
    selected={}
    pairs={}
    for k in ALL:
        bits=list(map(int,choices[k]))
        check(len(bits)==1064 and set(bits)<={0,1} and not any(bits[i] for i in equal))
        selected[k]=sum(bits[i] for i in ids)
        correct[k]={i for i in ids if rows[i][2*bits[i]]==truth[i]}
    for k in ALL:
        gain=len(correct["vote"]-correct[k])
        loss=len(correct[k]-correct["vote"])
        pairs[k]=[gain,loss,gain-loss]
    check(correct["parent"].isdisjoint(correct["qwen"]) and
          correct["parent"]|correct["qwen"]==set(ids))
    counts={k:len(v) for k,v in correct.items()}
    hi=max(counts[k] for k in CONTROL)
    return dict(n=len(items),agreed=len(equal),agreed_correct=easy,disagree=len(ids),
                hits=counts,all_hits={k:v+easy for k,v in counts.items()},switched=selected,pairs=pairs,
                best=[k for k in CONTROL if counts[k]==hi],
                delta=counts["vote"]-hi,vs_single=counts["vote"]-max(counts["parent"],counts["qwen"]))


def main():
    f=file("frozen")
    ans=file("labels")
    r=file("route")
    c=file("controls")
    check(digest(f)==LOCK and ans["frame"]==f["frame"])
    check(digest(r)==ans["route"]=="3acb9d53f9ed24b4d73ff8453a6706b187ad89cc0b9646b781e98f5f0a2cca3a")
    check(digest(c)==ans["controls"]=="efdaf467ccb88edc3111e3e047652b7bd74b149ea0f56274cafccc2177525ae1")
    check(digest(ans)=="238aafcc90e3243070ca346b8a36ebfc01655d3895d746f33219af876bb4233a")
    check(set(r["actions"])==set(RULES) and set(c["actions"])==set(BASES))
    y=list(map(int,ans["labels"]))
    rows=f["results"][192:]
    check(len(y)==len(rows)==len(TEST_D)==1064 and set(y)=={0,1})
    routes={**r["actions"],**c["actions"]}
    check(routes["parent"]=="0"*1064 and routes["qwen"]=="".join(str(int(v[0]!=v[2])) for v in rows))
    domains={d:tally(rows,y,routes,[i for i,t in enumerate(TEST_D) if t==k]) for k,d in enumerate(DOMAINS)}
    total=tally(rows,y,routes,list(range(1064)))
    check(total["disagree"]==389)
    check(all(total["hits"][k]==sum(t["hits"][k] for t in domains.values()) for k in ALL))
    passed=total["delta"]>0 and min(t["vs_single"] for t in domains.values())>=0
    return dict(total=total,domains=domains,passed=passed)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
