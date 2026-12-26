"""Post-hoc alternative set proposals. Receive exactly the original dual arm's billed history packets."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from count_fit import proposals,PLAN
from forest_live import ONE as UNIT
from stack_live import Stack
from trace_fit import readout
from trace_source import HERE,check,digest,dump,put,rows,pin
from trace_rank import KEYS
from trace_state import Tree
from trace_text import predict

FIT="ed9b1a2c40d9720719e0c928c23be809e7024bba40f609b9e3ab1edc5d912005"


def extract(phase,models,free,panel):
    data=HERE/("trace_"+phase.lower()+"_orders.json")
    check(digest(data)==KEYS[phase][1],"original route")
    prior=json.loads(data.read_bytes())
    manifest=panel/"issue"
    receipt=panel/"dual.bill"
    result=panel/"dual.result"
    check(digest(manifest)==prior["issue"] and digest(receipt)==prior["arms"]["dual"]["bill"]
          and digest(result)==prior["arms"]["dual"]["receipt"],"committed packets")
    claim=json.loads(manifest.read_bytes())
    invoice=json.loads(receipt.read_bytes())
    committed=json.loads(result.read_bytes())
    orders=panel/"orders"/"dual.bin"
    frames=panel/"dual"/"packets"
    original=panel/"dual"/"answers"
    check(digest(free/"turns")==claim["free"] and digest(orders)==claim["orders"]["dual"],"visible inputs")
    check(digest(frames)==invoice["payload"] and digest(original)==committed["answers"],"original paid delivery")
    subjects=list(rows(free/"turns"))
    base=[g for _,g in rows(original)]
    buy=orders.read_bytes()
    check(len(buy)==len(subjects)==len(base) and sum(buy)==invoice["orders"],"requests")
    active=[i for i,v in enumerate(buy) if v]
    history=[json.loads(x) for x in frames.read_bytes().splitlines()]
    check(len(history)==len(active) and all(len(h)==min(3,subjects[i][3]*2)
          for h,i in zip(history,active,strict=True)),"charged history")
    lock=readout()
    raw,values=predict(models,lock,"free",subjects,[[]]*len(subjects))
    paid,scores=predict(models,lock,"paid",[subjects[i] for i in active],history)
    for i,a,v in zip(active,paid,scores,strict=True):
        raw[i]=a
        values[i]=v
    check(raw==base,"unchanged inputs")
    return lock["vocabulary"],subjects,buy,base,values,invoice["bytes"]


def issue(api,which,models,folder,free,panel,dest,*extra):
    spec=HERE/"count_fit.json"
    check(digest(spec)==FIT,"A heads")
    fitted=json.loads(spec.read_bytes())
    check(fitted["plan"]==PLAN==digest(HERE/"COUNT_PLAN.md") and fitted["code"]==digest(HERE/"count_fit.py"),"scope")
    trees={}
    for k,rec in fitted["families"].items():
        path=folder/(k+".json")
        check(digest(path)==rec["file"],"fixed selector")
        trees[k]=Tree(api,json.loads(path.read_bytes()))
        check(pin(trees[k].data)==rec["pack"]["code"],"machine inputs")
    choice=None
    if which=="C":
        record,expected=extra
        check(digest(Path(record))==expected,"B freeze")
        b=json.loads(Path(record).read_bytes())
        check(b["phase"]=="B" and b["fit"]==FIT,"B choice")
        choice=b["threshold"]
    else:
        check(which=="B" and not extra,"stage")
    labels,subjects,buy,raw,levels,nbytes=extract(which,models,free,panel)
    trace=sha256()
    calls=Counter()
    def score(k,v):
        result=trees[k].evaluate(v)[0]
        trace.update(dump([k,v,result]))
        calls[k]+=1
        return result
    with dest.open("xb") as out:
        for row,fee,guess,probs in zip(subjects,buy,raw,levels,strict=True):
            _,_,_,age,_,text=row
            keep=tuple(guess)
            options=list(proposals(labels,age,text,fee,guess,probs))
            paired={a:score("pair",x) for a,x in options if a!=keep}
            exact={a:score("exact",x) for a,x in options}
            # Ordered choices. argmax therefore prefers a smaller set in a tie.
            best=max(paired,key=paired.get)
            raw_best=max(exact,key=exact.get)
            g=paired[best]
            selected=best if g>0 else keep
            primary=next(a for a,x in options if len(a)==1 and a[0]==labels[probs.index(max(probs))])
            answers=dict(base=keep,one=primary,exact=raw_best,pair=selected,single=best if g>UNIT//16 else keep,
                         free_side=keep if fee else selected,paid_side=selected if fee else keep,
                         agree=selected if selected==raw_best else keep)
            if which=="C":
                answers["protected"]=best if g>choice else keep
            out.write(dump([row[0],row[1],row[2],fee,g,answers]))
    for t in trees.values():
        t.verify()
    return dict(phase=which,selection=choice,fit=FIT,issued=digest(dest),prior=KEYS[which][1],bytes=nbytes,
                decisions=len(buy),orders=sum(buy),source=digest(Path(__file__)),calls=dict(calls),trace=trace.hexdigest(),
                image=api.lock)


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    try:
        value=issue(api,sys.argv[2],*map(Path,sys.argv[3:8]),*sys.argv[8:])
        print(json.dumps(value,sort_keys=True,indent=2))
    finally:
        api.close()
