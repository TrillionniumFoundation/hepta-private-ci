"""Evaluate only the transfer subset, with the original item-level controls."""
import sys
from reg124_fixed import decode,source
from reg124_freeze import data,rows,COUNT,PANEL
from reg123_route import RULES,BASES
from lineage_source import check,wire,digest


def evaluate():
    v=rows()
    q=data("reg124_t")
    r=data("reg124_rules")
    s=data("reg124_stats")
    check(digest([r,s])==q["frozen"])
    check(q["input"]==r["input"]==s["input"]==digest(v) and r["source"]==s["source"]==digest(source()))
    check(set(r["actions"])==set(RULES) and set(s["actions"])==set(BASES))
    answers=list(map(int,q["labels"]))
    check(set(answers)<={0,1} and len(answers)==PANEL)
    diff={i for i,(p,_,b,*_) in enumerate(v[:PANEL]) if p!=b}
    same=set(range(PANEL))-diff
    easy=sum(v[i][0]==answers[i] for i in same)
    actions={}
    for group in (r,s):
        for key,packed in group["actions"].items():
            bits=decode(packed,COUNT)
            check(all(bits[i]=="0" or v[i][0]!=v[i][2] for i in range(COUNT)))
            actions[key]=[int(x) for x in bits[:PANEL]]
    check(sum(actions["parent"])==0 and sum(actions["qwen"])==len(diff))
    ok={k:{i for i in diff if v[i][2*z[i]]==answers[i]} for k,z in actions.items()}
    baseline=RULES[:7]+BASES
    best=max(len(ok[k]) for k in baseline)
    check(ok["parent"]|ok["qwen"]==diff and not ok["parent"]&ok["qwen"])
    tally={k:[sum(actions[k]),len(hit),len(hit)+easy,len(ok["vote"]-hit),len(hit-ok["vote"])]
           for k,hit in ok.items()}
    return dict(n=PANEL,diff=len(diff),agree_hits=easy,results=tally,
                best=[k for k in baseline if len(ok[k])==best],delta=len(ok["vote"])-best,
                passed=bool(diff) and len(ok["vote"])>best)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(evaluate()))
