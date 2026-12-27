"""Retrospective per-year policy comparisons using only declared labels."""
from datetime import date, timedelta
import json
from pathlib import Path
import sys

from actionrange import M, NA, Range, check
from daycenter import Kernel, features, train
from day_grid_source import CASES, key
from fremont_daily import fingerprint, wire
from second_counter import parse, secure

HERE=Path(__file__).resolve().parent
PRICE=20
CHILD="transfer"
PARENTS=("gap","E_gap","E_auto","shared","auto")


def read(name):
    return json.loads((HERE/name).read_bytes())


def decide(low,high):
    check(low<=high)
    return "gain" if low>0 else "retain" if high<=0 else "open"


def plan(view,weights,kernel):
    selected=set()
    predicted={}
    actions=[]
    for day,xs,_ in view:
        scores=[]
        for hour,group,_,m,d,z,t in xs:
            value=kernel(m,d,z,t,weights[group])%2**32
            predicted[day,hour]=value
            scores.append((-value,hour))
        chosen=sorted(h for _,h in sorted(scores)[:len(scores)//4])
        actions.append((day,chosen))
        selected.update((day,h) for h in chosen)
    return selected,predicted,fingerprint(actions)


def verify_scores(keys,errors,costed,signed):
    selected,_,signature=costed
    check(signature==signed["actions"])
    check(PRICE*len(selected)==signed["fees"] and len(keys)==signed["labels"])
    check(sum(PRICE if i in selected else errors[i] for i in keys)==signed["loss"])
    check(sum((i in selected)==(errors[i]>PRICE) for i in keys)==signed["hits"])


def compare(k,visible,parent,child,estimate,parent_reads,oracle):
    # The oracle is called only for a paid historical read and final audit.
    now=[0,0]
    end=[0,0]
    unresolved=[]
    witnesses=[]
    seen=0
    def span(a,b,x,value):
        skip=M-abs(value-x) if value is not None else NA
        low,high=k(M if a else skip,M if b else skip,PRICE*int(a),PRICE*int(b),int(a!=b))
        if not a and b and value is None:
            # A lag x is already known. The largest possible error is max(x,M-x).
            high-=min(x,M-x)
        check(low<=high)
        return low,high
    for i,x in visible.items():
        dt,hour=i
        a,b=i in parent,i in child
        value=parent_reads.get(i)
        check(a==(value is not None))
        immediate=span(a,b,x,value)
        lag_key=((date.fromisoformat(dt)+timedelta(days=7)).isoformat(),hour)
        later=visible.get(lag_key)
        if later is not None and value is not None:
            check(later==value)
        if not a and b:
            if later is None:
                unresolved.append(i)
            else:
                seen+=1
        delayed=span(a,b,x,later if value is None else value)
        check(immediate[0]<=delayed[0]<=delayed[1]<=immediate[1])
        for j in range(2):
            now[j]+=immediate[j]
            end[j]+=delayed[j]
        witnesses.append([i,immediate,delayed])

    def update(order):
        lo,hi=end
        history=[]
        for i in order:
            if decide(lo,hi)!="open":
                break
            x=visible[i]
            value=oracle(i)
            lo+=abs(x-value)-PRICE
            hi+=abs(x-value)-max(x,M-x)-PRICE
            history.append((i,lo,hi))
        return dict(lower=lo,upper=hi,decision=decide(lo,hi),reads=len(history),
                    fee=PRICE*len(history),trace=fingerprint(history))

    paid=update(sorted(unresolved,key=lambda i:(-estimate[i],i)))
    audit=update(sorted(unresolved,key=lambda i:(-abs(visible[i]-oracle(i)),i)))
    truth={i:oracle(i) for i in visible}
    errors={i:abs(x-truth[i]) for i,x in visible.items()}
    def gain(e):
        return sum((PRICE if i in parent else e[i])-(PRICE if i in child else e[i])
                   for i in visible)
    value=gain(errors)
    check(now[0]<=end[0]<=value<=end[1]<=now[1])
    check(paid["lower"]<=value-paid["fee"]<=paid["upper"])
    check(audit["lower"]<=value-audit["fee"]<=audit["upper"])
    # Build the two limiting completions after all stopping decisions.
    for j in range(2):
        world=dict(truth)
        for i in unresolved:
            x=visible[i]
            world[i]=(M if x*2<=M else 0) if j else x
        for (dt,hour),y in world.items():
            other=((date.fromisoformat(dt)+timedelta(days=7)).isoformat(),hour)
            if other in visible:
                check(y==visible[other])
        check(all(world[i]==v for i,v in parent_reads.items()))
        check(gain({i:abs(x-world[i]) for i,x in visible.items()})==end[j])
    ranked=sorted((errors[i]-PRICE for i in unresolved),reverse=True)
    upper=end[0]+sum(ranked[:paid["reads"]])
    check(upper>=paid["lower"])
    check(seen+len(unresolved)==len(child-parent)==len(parent-child))
    return dict(swaps=len(child-parent),parent_reads=len(parent),delayed=seen,unknown=len(unresolved),
                instant=now,period=end,initial=decide(*now),post=decide(*end),paid=paid,
                oracle=audit,oracle_lower_at_paid_count=upper,full=value,net=value-paid["fee"],
                proof=fingerprint(witnesses))


def run(ab,c,day,action):
    secure(ab,"AB")
    secure(c,"C")
    lock=read("second_lock.json")
    score=read("second_score.json")
    check(fingerprint(lock)==score["lock"])
    dayk=Kernel(day)
    k=Range(action)
    result={}
    for site,year in CASES:
        name=key(site,year,"")
        record=lock["cases"][name]
        target=score["cases"][name]
        check(record["available"] and target["available"])
        a,ma=parse(ab/(name+"A.csv"),site,year,"A")
        b,mb=parse(ab/(name+"B.csv"),site,year,"B")
        batch,mc=parse(c/(name+"C.csv"),site,year,"C")
        check([ma,mb,mc]==[record["a"],record["b"],target["c"]])
        post=train(a+b)
        check(fingerprint([train(a),post])==record["fit"])
        view=features(batch,post)
        visible={(d,h):x for d,xs,_ in batch for h,_,x in xs}
        labels={(d,h):y for d,xs,ys in batch for (h,_,_),y in zip(xs,ys,strict=True)}
        check(len(visible)==len(labels)==mc["pairs"])
        policies={p:plan(view,record["policy"][p],dayk) for p in (*PARENTS,CHILD)}
        chosen,estimate,_=policies[CHILD]
        rows={}
        for p in PARENTS:
            selected=policies[p][0]
            rows[p]=compare(k,visible,selected,chosen,estimate,
                            {i:labels[i] for i in selected},labels.__getitem__)
            check(rows[p]["full"]==target["scores"][p]["loss"]-target["scores"][CHILD]["loss"])
        errors={i:abs(x-labels[i]) for i,x in visible.items()}
        for p,frozen in policies.items():
            verify_scores(visible,errors,frozen,target["scores"][p])
        result[name]=rows
    return dict(cases=result,lock=fingerprint(lock),score=fingerprint(score),
                day_calls=dayk.calls,range_calls=k.calls)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
