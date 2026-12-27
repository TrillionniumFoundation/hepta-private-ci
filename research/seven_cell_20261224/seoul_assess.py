"""Score Seoul once frozen. Whole and restarted prequential consumers must agree."""
from pathlib import Path
import sys
import tempfile

from room_data import check,digest,encode
from site_data import HERE,read
from bikes_native import pin
from niche_native import Engine,P,kt,parts
from seoul_state import apply,deploy,nodes,route
from seoul_alloc import frontier,inputs,restart


def metrics(p,y):
    n=len(p)
    check(len(y)==n==4439 and set(y)<={0,1},"test set")
    bins=[0]*10
    for q,t in zip(p,y,strict=True):
        check(type(q)==int and 0<=q<=P,"probability")
        bins[min(9,10*q//P)]+=q-t*P
    sq=[(q-t*P)**2 for q,t in zip(p,y,strict=True)]
    return dict(total=sum(sq),brier=sum(sq)/(n*P*P),mean=sum(p)/(n*P),
                ece=sum(map(abs,bins))/(n*P),first=sum(sq[:2219])/(2219*P**2),
                second=sum(sq[2219:])/(2220*P**2),stream=pin(p))


def assess(doc,y,niche,leaf,lib):
    check(all(digest((HERE/k).read_bytes())==v for k,v in doc["source"].items()),"sealed source")
    x=inputs()["keys"][4320:]
    check(len(x)==doc["n"]==len(y)==4439,"future rows")
    fixed={name:metrics([table[k] for k in x],y) for name,table in doc["table"].items()}
    check({k:v["stream"] for k,v in fixed.items()}==doc["predictions"],"frozen scores")
    target=fixed["prequential"]["total"]
    margins={k:v["total"]-target for k,v in fixed.items() if k!="prequential"}
    primary=all(margins[k]>0 for k in ("day","map"))
    online={}
    finished={}
    calls={}
    words=doc["training"]["words"]
    for name,plan in doc["plans"].items():
        compact=deploy(plan,words)
        engine=Engine(niche,leaf)
        pred,dst=apply(compact,x,y,engine)
        online[name]=metrics(pred,y)
        finished[name]=dst
        calls[name]=engine.audit()
        check(sum(parts(w)[0] for w in dst["words"])==8759,"final mass")
        check(sum(parts(w)[1] for w in dst["words"])==sum(inputs()["train"])+sum(y),"final successes")
    # A fresh process starts the first segment; the next receives no first-segment records.
    with tempfile.TemporaryDirectory() as tmp:
        root=doc["service"]
        a=restart(Path(tmp),"first",root,x[:2219],y[:2219],0,pin(root),niche,leaf)
        b=restart(Path(tmp),"second",a["state"],x[2219:],y[2219:],2219,pin(a),niche,leaf)
        check(b["state"]==finished["prequential"] and
              pin(a["predictions"]+b["predictions"])==online["prequential"]["stream"],
              "restarted state")
    costs=[0]*168
    for k,t in zip(x,y,strict=True):
        for v in route(k):
            costs[v]+=(kt(words[v])-t*P)**2
    curve,report=frontier(costs,lib)
    for name,plan in doc["plans"].items():
        check(sum(costs[i] for i in nodes(plan))==fixed[name]["total"],"decomposition")
    best=min(curve,key=lambda k:curve[k][0])
    for n in ("prequential","day","map"):
        check(curve[48][0]<=fixed[n]["total"],"same budget upper comparison")
    return dict(freeze=pin(doc),labels=pin(y),n=len(y),positive=sum(y),first_positives=sum(y[:2219]),
                primary=primary,strict=all(v>0 for v in margins.values()),margins_q40=margins,
                fixed=fixed,online=online,calls=calls,finished={k:pin(v) for k,v in finished.items()},
                restart=dict(first=pin(a),second=pin(b),checkpoint=a["state"],
                             terminal=b["state"],first_calls=a["calls"],second_calls=b["calls"]),
                oracle=dict(costs=costs,best=best,transitions=report,
                            records=[[k,v,list(path)] for k,(v,path) in curve.items()]))


if __name__=="__main__":
    doc=read(HERE/"seoul_freeze.json")
    check(pin(doc)==sys.argv[4],"forecast lock")
    outcomes=read(HERE/"seoul_outcomes.json")
    check(outcomes["archive"]==inputs()["archive"],"label identity")
    sys.stdout.buffer.write(encode(assess(doc,outcomes["y"],*sys.argv[1:4])))
