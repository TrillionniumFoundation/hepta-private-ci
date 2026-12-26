"""Independent evaluation of immutable proposal bundles. No text classification code here."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

from sense_prepare import HERE,check,digest,dump,pin
from dialogue_source import read

BASE=("free","full","cell","coarse","leaf","fixed","margin","boost")


def metric(action,truth,buy,amount,schema):
    correct=int(action==truth)
    call=int(bool(action))
    trans=bool(action and schema[action[0][0]][action[0][1]][0]==2)
    return dict(n=1,correct=correct,net=32*correct-buy,orders=buy,bytes=amount,calls=call,
                hits=correct*call,targets=len(truth),transactions=int(trans),wrong_transaction=int(trans and not correct))


def combine(root,panel,manifest,names):
    requests=json.loads((panel/"route.json").read_bytes())
    record=json.loads(manifest.read_bytes())
    check(record["request"]==digest(panel/"route.json") and sorted(record["results"])==sorted(names),"bundle")
    check(digest(root/"free"/"turns")==requests["free"] and digest(root/"free"/"schema.json")==requests["schema"],
          "feature identity")
    check(digest(panel/"orders"/"proposals")==requests["sha"],"base predictions")
    results={}
    memory=digest(root/"memory"/"turns")
    for name in names:
        file=panel/name
        vector=panel/"orders"/(name+".bin")
        receipt=panel/(name+".delivery")
        actions=panel/(name+".json")
        check(dict(invoice=digest(receipt),answer=digest(actions))==record["results"][name],"claims")
        paid=json.loads(receipt.read_bytes())
        proposed=json.loads(actions.read_bytes())
        check(digest(file/"actions")==proposed["answers"] and digest(vector)==requests["orders"][name],"outputs")
        check(paid["ticket"]==record["request"] and paid["history"]==memory
              and paid["payload"]==digest(file/"packets") and proposed["invoices"]==digest(receipt),"delivery")
        check(paid["arm"]==proposed["arm"]==name and proposed["positions"]==requests["n"],"arm")
        results[name]=[vector.read_bytes(),read(file/"actions"),(file/"packets").read_bytes().splitlines(True),
                       paid["bytes"],paid["orders"]]
    return requests,results


def evaluate(root,panel,manifest,phase):
    check(phase in ("B","C"),"phase")
    names=BASE+(("Bmargin","selected") if phase=="C" else ())
    request,data=combine(root,panel,manifest,names)
    schema=json.loads((root/"free"/"schema.json").read_bytes())
    allnames=(*names,"wait","oracle")
    report={tag:{k:Counter() for k in allnames} for tag in ("overall","seen","new","distinct")}
    gross=Counter()
    margins=Counter()
    use=Counter()
    views=set()
    families=Counter()
    paths=Counter()
    delta={k:Counter() for k in names if k!="cell"}
    invoices=Counter()
    check(digest(HERE/"dialogue_seen.json")=="f2e141f30970ac2f2c8fd31ebfe105bc9e6e04e8f5057e6c5691929e2930a70c","service set")
    seen=set(json.loads((HERE/"dialogue_seen.json").read_bytes()))
    free=read(root/"free"/"turns")
    memories=read(root/"memory"/"turns")
    guessed=read(panel/"orders"/"proposals")
    targets=read(root/"judge"/"turns")
    for row,(h,past),(j,base,margin,new,g),(t,truth) in zip(free,memories,guessed,targets,strict=True):
        i,source,subject,turn,services,prompt=row
        check(i==j==t==h and new==int(any(s not in seen for s in services)),"user state")
        key=pin(dump([turn,services,prompt,past]))
        tags=["overall","new" if new else "seen"]
        if key not in views:
            tags.append("distinct")
            views.add(key)
        metrics={}
        proposed={}
        payload=dump(past)
        for name,(orders,iterator,packets,_,_) in data.items():
            step,action=next(iterator)
            req=orders[i]
            check(step==i and len(action)<=1 and all(s in services and m in schema[s] for s,m in action),
                  "single offered method")
            check(req in (0,1) and (not req or past),"invalid order")
            if req:
                check(packets[invoices[name]]==payload,"received actual prior utterances")
                invoices[name]+=1
            else:
                check(action==base,"unbilled update")
            proposed[name]=action
            metrics[name]=metric(action,truth,req,len(payload)*req,schema)
        check(metrics["free"]["orders"]==0 and metrics["full"]["orders"]==int(turn>0),"control coverage")
        check(all(proposed[k]==proposed["full"] for k in names if metrics[k]["orders"]),"full-read agreement")
        metrics["wait"]=metric([],truth,0,0,schema)
        metrics["oracle"]=max((metrics["free"],metrics["full"]),key=lambda m:m["net"])
        if phase=="C":
            check(metrics["selected"]==metrics[request["validation"]["keep"]] and
                  metrics["Bmargin"]["orders"]==int(turn>0 and margin<=request["validation"]["margin"]),
                  "frozen B")
        if turn:
            value=metrics["full"]["net"]-metrics["free"]["net"]
            gross[value]+=1
            margins[margin]+=value
            use[margin]+=1
        for tag in tags:
            for k,v in metrics.items():
                report[tag][k].update(v)
        for name in delta:
            delta[name][subject]+=metrics["cell"]["net"]-metrics[name]["net"]
        families[source]+=metrics["cell"]["net"]-metrics["full"]["net"]
        paths[subject]+=1
    for k,(orders,iterator,packets,nbytes,count) in data.items():
        check(len(orders)==i+1 and next(iterator,None) is None and invoices[k]==count==len(packets)
              and nbytes==report["overall"][k]["bytes"],"complete route")
    total=report["overall"]
    dyn=total["cell"]
    full=total["full"]
    fixed=total["free"]
    estimate=fixed["net"]+Fraction(dyn["orders"]*(full["net"]-fixed["net"]),full["orders"])
    exact=dict(random_expected=str(estimate),cell_minus_expected=str(dyn["net"]-estimate))
    pairs={k:dict(wins=sum(y>0 for y in v.values()),ties=sum(y==0 for y in v.values()),
                  losses=sum(y<0 for y in v.values()),worst=min(v.values()),best=max(v.values()),net=sum(v.values()))
           for k,v in delta.items()}
    out=dict(summary=report,files=dict(families),pairs=pairs,contributions=dict(gross),distinct=len(views),
             controls=exact,subjects=len(paths),bundle=digest(manifest),truth=digest(root/"judge"/"turns"),
             source=digest(Path(__file__)),phase=phase)
    if phase=="B":
        earned=best=ordered=used=0
        threshold=-1
        for x in sorted(margins):
            earned+=margins[x]
            ordered+=use[x]
            if earned>best:
                threshold,best,used=x,earned,ordered
        check(earned==full["net"]-fixed["net"] and ordered==full["orders"],"B enumeration")
        out["decision"]=dict(keep="cell" if dyn["net"]>full["net"] else "full",
                             margin=threshold,orders=used,margin_net=fixed["net"]+best)
    else:
        gates={k:dyn["net"]>total[k]["net"] for k in ("free","full","coarse","leaf","fixed","margin","boost","Bmargin")}
        gates["random"]=dyn["net"]>estimate
        novel=report["new"]
        gates["novel"]=bool(novel["full"]) and novel["cell"]["net"]>novel["full"]["net"]
        gates["transactions"]=dyn["wrong_transaction"]<=full["wrong_transaction"]
        out.update(gates=gates,passed=all(gates.values()),selection=request["validation"])
    return out


if __name__=="__main__":
    print(json.dumps(evaluate(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True,indent=2))
