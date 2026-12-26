"""Judge issued orders with no model imports. A joint breakpoint sweep includes every equality case."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

from mixed_score import sweep as interval_optimum
from nlu_source import PLAN,HERE,digest,check,normalize
from trace_source import rows

PRIORITY=("base","count","transfer","threshold_safe","exact_safe","safe")
PROTECTED=(*PRIORITY,"veto","selected")
ORDERS={"base","one","count","raw","veto","safe","transfer","exact_safe"}
ONE=1<<24


def guard(base,a,key):
    return base if len(base)>1 or key in a-base else a


def sweep(batch,key,protected):
    events=defaultdict(list)
    top=ONE+1
    events[top]=[]
    active=[set() for _ in batch]
    hits=size=0
    for i,(old,y,p) in enumerate(batch):
        a=guard(old,set(),key) if protected else set()
        hits+=int(a==y)
        size+=len(a)
        for name,score in p.items():
            events[score].append((i,name))
    best=(-1,0,0)
    for step in sorted(events,reverse=True):
        for i,name in events[step]:
            old,y,p=batch[i]
            act=active[i]
            before=guard(old,act,key) if protected else act
            hits-=int(before==y)
            size-=len(before)
            act.add(name)
            after=guard(old,act,key) if protected else act
            hits+=int(after==y)
            size+=len(after)
        best=max(best,(hits,-size,step))
    return dict(correct=best[0],emitted=-best[1],threshold=best[2],intervals=len(events))


def judge(root,d,phase,ticket,outputs):
    name=f"nlu_{d}_"
    record=HERE/(name+phase+"_input.json")
    info=json.loads(record.read_bytes())
    labels=info["labels"]
    sensitive=info["sensitive"]
    q=json.loads(ticket.read_bytes())
    check(phase in ("b","c") and q["domain"]==d==info["domain"] and q["phase"]==info["phase"]==phase and
          q["plan"]==PLAN==info["plan"]==digest(HERE/"NLU_PLAN.md"),"partition")
    check(q["code"]==digest(HERE/"nlu_issue.py") and q["proposals"]==digest(outputs) and
          q["fit"]==digest(HERE/(name+"a.json")),"receipt")
    known=set()
    for part in (["fit","a"] if phase=="b" else ["fit","a","b"]):
        path=root/(d+"_"+part)/"free"
        check(digest(path)==json.loads((HERE/(name+part+"_input.json")).read_bytes())["free"],"earlier text")
        known.update(normalize(s) for _,s in rows(path))
    source=root/(d+"_"+phase)
    free=source/"free"
    truth=source/"judge"
    check(digest(truth)==info["judge"] and digest(free)==q["query"]==info["free"],"channels")
    batch=[]
    data=[]
    repeated=Counter()
    for i,((j,text),(k,goal),(m,scores,a)) in enumerate(zip(rows(free),rows(truth),rows(outputs),strict=True)):
        check(i==j==k==m and all(type(p) is int and 0<=p<=ONE for p in scores),"position")
        check(set(a)==(ORDERS if phase=="b" else ORDERS|{"threshold","threshold_safe","selected"}),"arms")
        check(goal==sorted(set(goal)) and set(goal)<=set(labels),"target")
        check(all(arr==sorted(set(arr)) and set(arr)<=set(labels) for arr in a.values()),"candidate")
        p=dict(zip(labels,scores,strict=True))
        old=set(a["base"])
        check(old=={k for k,v in p.items() if 2*v>=ONE},"original decision")
        check(a["one"]==[max(labels,key=p.get)],"top one")
        batch.append((old,set(goal),p))
        repeated[normalize(text)]+=1
        data.append((normalize(text) not in known,{k:set(v) for k,v in a.items()}))
    check(len(data)==q["n"]==info["rows"],"denominator")
    if phase=="b":
        check(q["selection"] is None,"B stage")
        policy={k:sweep(batch,sensitive,k=="threshold_safe") for k in ("threshold","threshold_safe")}
        ref=interval_optimum([(list(p.values()),y) for _,y,p in batch],labels)
        check(all(ref[k]==v for k,v in policy["threshold"].items()),"unprotected breakpoints")
    else:
        b=json.loads((HERE/(name+"b.json")).read_bytes())
        policy=q["selection"]
        check(policy==b["selection"] and b["code"]==digest(Path(__file__)),"fixed selection")
    total=defaultdict(Counter)
    novel=defaultdict(Counter)
    tags=defaultdict(lambda:defaultdict(Counter))
    sizes=Counter()
    paired=defaultdict(Counter)
    for (old,y,p),(fresh,choices) in zip(batch,data,strict=True):
        sizes[len(y)]+=1
        for name in ("threshold","threshold_safe"):
            proposed={k for k,v in p.items() if v>=policy[name]["threshold"]}
            expected=proposed if name=="threshold" else guard(old,proposed,sensitive)
            if phase=="b":
                choices[name]=expected
            check(expected==choices[name],"threshold replay")
        if phase=="c":
            check(choices["selected"]==choices[policy["arm"]],"frozen secondary")
        for name,act in choices.items():
            if name in PROTECTED:
                check(guard(old,act,sensitive)==act and not (len(y)>1 and old==y and act!=y)
                      and not (sensitive in act-y-old),"per-example invariants")
            ok=act==y
            metrics=dict(n=1,correct=int(ok),multi=int(ok and len(y)>1),fixed=int(ok and y!=old),
                         lost=int(not ok and y==old),changed=int(act!=old),extra=int(sensitive in act-y),
                         missed=int(sensitive in y-act),hits=len(act&y),target=len(y),proposed=len(act))
            total[name].update(metrics)
            if fresh:
                novel[name].update(metrics)
            main=choices["safe"]
            paired[name].update(win=int(main==y and not ok),loss=int(main!=y and ok),different=int(main!=act))
            for item in act|y:
                tags[name][item]["hit" if item in act&y else "extra" if item in act else "miss"]+=1
    for view in [total,novel]:
        for value in view.values():
            check(value["fixed"]-value["lost"]==value["correct"]-view["base"]["correct"],"paired accounting")
            value["micro_f1"]=round(2*value["hits"]/max(1,value["target"]+value["proposed"]),8)
    result=dict(plan=PLAN,domain=d,phase=phase,code=digest(Path(__file__)),issuer=q["code"],fit=q["fit"],
                source=digest(record),ticket=digest(ticket),sensitive=sensitive,summary=total,by_tag=tags,
                paired=paired,unseen=novel,within_duplicates=len(data)-len(repeated),sizes=sizes,selection=policy)
    if phase=="b":
        for k in ("threshold","threshold_safe"):
            check((policy[k]["correct"],policy[k]["emitted"])==(total[k]["correct"],total[k]["proposed"]),
                  "direct threshold replay")
        policy["arm"]=max(PRIORITY,key=lambda k:total[k]["correct"])
    else:
        main=total["safe"]
        gates={k:main["correct"]>total[k]["correct"] for k in PRIORITY[:4]}
        gates.update(multi=main["multi"]>=total["base"]["multi"],sensitive=main["extra"]<=total["base"]["extra"])
        result.update(gates=gates,passed=all(gates.values()))
    return result


if __name__=="__main__":
    print(json.dumps(judge(Path(sys.argv[1]),*sys.argv[2:4],*map(Path,sys.argv[4:])),sort_keys=True,indent=2))
