"""Apply the hard admissibility set to frozen cardinality alternatives, before any access to scoring labels."""
import json
import os
from pathlib import Path
import sys

from count_fit import proposals
from count_issue import extract,FIT
from preserve_proof import PLAN,LOCK,guard,formula
from stack_live import Stack
from trace_source import HERE,check,digest,put,dump,pin
from trace_state import Tree


def issue(api,allowed,which,models,folder,free,panel,dest,*extra):
    lock=HERE/"count_fit.json"
    meta=json.loads(lock.read_bytes())
    check(digest(lock)==FIT and digest(HERE/"count_fit.py")==meta["code"],"original heads")
    path=folder/"pair.json"
    check(digest(path)==meta["families"]["pair"]["file"],"same fitted weights")
    engine=Tree(api,json.loads(path.read_bytes()))
    check(pin(engine.data)==meta["families"]["pair"]["pack"]["code"],"machine representation")
    labels,subjects,orders,base,levels,size=extract(which,models,free,panel)
    def mask(action):
        check(set(action)<=set(labels),"alphabet")
        return sum(1<<labels.index(k) for k in action)
    booking=mask([k for k in labels if k.startswith("book_")])
    check(booking==7 and len(labels)==11,"domain")
    cap=None
    if which=="C":
        ref,expected=extra
        check(digest(Path(ref))==expected,"B receipt")
        decision=json.loads(Path(ref).read_bytes())
        check(decision["phase"]=="B" and decision["plan"]==PLAN,"frozen B")
        cap=decision["cap"]
    else:
        check(which=="B" and not extra,"stage")
    total=visits=0
    with dest.open("xb") as out:
        for row,paid,guess,values in zip(subjects,orders,base,levels,strict=True):
            keep=tuple(guess)
            old=mask(keep)
            scores={}
            flags={}
            options=proposals(labels,row[3],row[5],paid,guess,values)
            for act,features in options:
                if act==keep:
                    scores[act]=0
                else:
                    scores[act]=engine.evaluate(features)[0]
                    visits+=1
                d=mask(act)
                verdict=allowed(old,d,booking)
                check(verdict==formula(old,d,booking),"exact admissibility")
                flags[act]=verdict
                total+=1
            def best(choices):
                ans=max(choices,key=scores.get)
                return ans if scores[ans]>0 else keep
            unguarded=best(scores)
            veto=unguarded if flags[unguarded]&1 else keep
            first=best(a for a in scores if flags[a]&1)
            expansion=first
            regret=None
            if len(first)<2:
                many=[a for a in scores if flags[a]==3]
                if many:
                    expansion=max(many,key=scores.get)
                    regret=scores[first]-scores[expansion]
                    check(regret>=0,"confidence cost")
            chosen=expansion if cap is not None and regret is not None and regret<=cap else first
            arms=dict(base=keep,raw=unguarded,veto=veto,safe=first)
            if which=="C":
                arms["expand"]=chosen
            out.write(dump([row[0],row[1],row[2],paid,arms,regret,expansion]))
    engine.verify()
    return dict(phase=which,code=digest(Path(__file__)),plan=PLAN,original=FIT,library=LOCK,score_image=api.lock,
                decisions=len(orders),paid=sum(orders),bytes=size,guard_calls=total,head_calls=visits,
                issued=digest(dest),cap=cap)


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    owned=[]
    try:
        rule=guard(Path(sys.argv[2]),owned)
        result=issue(api,rule,sys.argv[3],*map(Path,sys.argv[4:9]),*sys.argv[9:])
        print(json.dumps(result,sort_keys=True,indent=2))
    finally:
        api.close()
        for fd in owned:
            os.close(fd)
