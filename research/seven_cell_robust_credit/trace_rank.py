"""Post-test representational diagnostics for the two fixed multilabel readers."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys

from trace_fit import readout
from trace_source import HERE,check,digest,dump,put,rows
from trace_text import predict

KEYS={"B":("a1140986e009511e986378a554a094ac26d3b43e085fa6608195b44133d705df",
           "a13281b04df76adf332ed1d292a32b6bcfeffb3a1d073ad6008340808a60b838"),
      "C":("9638f89ef4c8eba876e01fd2a4dd8ee8131706739af642eb62cbd42ac4e4ed8d",
           "5b6efb91388caf21f7cf686964bafa30de0434b76f4da778a2ed9f8054f2324d")}


def remove_needed(gaps):
    total=sum(gaps)
    if total==0:
        return 0
    favorable=sorted((x if total>0 else -x for x in gaps),reverse=True)
    score=abs(total)
    for i,x in enumerate(favorable,1):
        score-=x
        if score<=0:
            return i
    raise ValueError("exact deletion")


def analyze(record,folder,source,panel,phase,work):
    ref=HERE/("trace_"+phase.lower()+".json")
    book=HERE/("trace_"+phase.lower()+"_orders.json")
    check((digest(ref),digest(book))==KEYS[phase],"test pins")
    result=json.loads(ref.read_bytes())
    arms=json.loads(book.read_bytes())
    head=json.loads((panel/"issue").read_bytes())
    check(arms["issue"]==digest(panel/"issue") and head["free"]==digest(source/"free"/"turns"),"features")
    check(digest(source/"judge"/"turns")==result["truth"],"test targets")
    free=list(rows(source/"free"/"turns"))
    past=[a for _,a in rows(source/"memory"/"turns")]
    truth=[set(a) for _,a in rows(source/"judge"/"turns")]
    free_set,x=predict(folder,record,"free",free,[[]]*len(free))
    paid_set,y=predict(folder,record,"paid",free,past)
    actual={}
    bits={}
    for arm in arms["arms"]:
        f=panel/(arm+".result")
        path=panel/arm/"answers"
        command=panel/"orders"/(arm+".bin")
        check(digest(f)==arms["arms"][arm]["receipt"] and digest(path)==json.loads(f.read_bytes())["answers"],"readout")
        check(digest(command)==head["orders"][arm],"purchases")
        bits[arm]=command.read_bytes()
        actual[arm]=[set(a) for _,a in rows(path)]
    check(len(free)==len(past)==len(truth)==len(bits["dual"]),"positions")
    labels=record["vocabulary"]
    def rank(v):
        return [labels[i] for i in sorted(range(len(v)),key=lambda k:(-v[k],k))]
    hits=defaultdict(Counter)
    gaps={arm:Counter() for arm in actual}
    scores={arm:Counter() for arm in actual}
    ceilings=Counter()
    for i,(row,target) in enumerate(zip(free,truth,strict=True)):
        subject=row[2]
        f=set(free_set[i])
        p=set(paid_set[i]) if row[3] else f
        a,b=rank(x[i]),rank(y[i] if row[3] else x[i])
        size=len(target)
        bucket=hits[("empty","one","multi")[min(2,size)]]
        top_free=target==set(a[:size])
        top_paid=target==set(b[:size])
        either=target==f or target==p
        mixed=(f&p)<=target<=(f|p)
        reachable=target<=(f|p)
        check(not either or mixed,"inclusion")
        check(not mixed or reachable,"subset")
        # Both policies can emit the free answer before paying. A change requires a purchase.
        for name,possible in dict(whole=either,coordinate=mixed,subset=reachable).items():
            ceilings[name]+=32*int(target==f)+31*int(target!=f and possible)
        ceilings["rank"]=ceilings["rank"]+32*int(top_free)+31*int(not top_free and top_paid)
        chosen=bits["dual"][i]
        best=top_paid if chosen else top_free
        bucket.update(dict(n=1,free=int(target==f),paid=int(target==p),either=int(either),mix=int(mixed),
                           subset=int(reachable),union=int(f|p==target),missing=int(not reachable),
                           top_free=int(top_free),top_paid=int(top_paid),top_either=int(top_free or top_paid),
                           top_current=int(best),dual=int(actual["dual"][i]==target),
                           wide=int(actual["wide"][i]==target),unknown=int(not target.issubset(labels))))
        for k,choices in actual.items():
            order=bits[k][i]
            check(choices[i]==(p if order else f),"recomputed action")
            gain=32*int(choices[i]==target)-order
            scores[k][subject]+=gain
            gaps[k][subject]+=32*int(actual["dual"][i]==target)-chosen-gain
    widths={}
    histograms={}
    for k,units in gaps.items():
        series=list(units.values())
        check(sum(series)==result["pairs"][k]["net"],"exact net")
        check(sum(scores[k].values())==result["summary"]["overall"][k]["net"],"absolute score")
        widths[k]=remove_needed(series)
        histograms[k]=sorted(Counter(series).items())
    check(ceilings["whole"]==result["oracle"],"selection upper bound")
    if phase=="C":
        put(work,dump({k:v for k,v in histograms.items() if k in ["instant","last","slow","wide","full"]}))
    return dict(groups=hits,upper=ceilings,dialogues_to_remove=widths,reference=KEYS[phase],n=len(truth))


def run(models,dev,bo,test,co,aggregate):
    record=readout()
    b=analyze(record,models,dev,bo,"B",aggregate)
    c=analyze(record,models,test,co,"C",aggregate)
    return dict(B=b,C=c,histogram=digest(aggregate),source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
