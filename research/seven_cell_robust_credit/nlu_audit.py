"""Re-read original Git inputs, independently count all outcomes and determine attainable sets after the trial."""
from collections import Counter,defaultdict
import hashlib
from math import comb
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
REF="57ec275d8078af65b7731c2a98be812d844a6d6b"


def need(value):
    if not value:
        raise ValueError("independent audit")


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def raw(repo,path):
    return json.loads(subprocess.check_output(
        ["git","-C",repo,"--no-lazy-fetch","show",REF+":nlupp/data/"+path+".json"]))


def contrast(win,loss):
    # A conditional, descriptive sign comparison only. No exchangeability claim for folds.
    n=win+loss
    num=sum(comb(n,i) for i in range(win,n+1))
    return dict(win=win,loss=loss,tail=num/(1<<n))


def audit(repo,root,domain):
    ontology=raw(repo,"ontology")["intents"]
    labels=sorted(k for k,v in ontology.items() if domain in v["domain"] or "general" in v["domain"])
    special={"hotels":"booking","banking":"transfer_payment_deposit"}[domain]
    texts=set()
    def read(folds):
        for fold in folds:
            for x in raw(repo,domain+"/fold"+str(fold)):
                yield fold," ".join(x["text"].casefold().split()),frozenset(x.get("intents",()))
    texts.update(t for _,t,_ in read(range(13)))
    stages={}
    policy=None
    for name,folds in (("b",range(13,15)),("c",range(15,20))):
        prefix=f"nlu_{domain}_{name}"
        receipt=HERE/(prefix+"_orders.json")
        path=HERE/(prefix+".json")
        record=json.loads(path.read_bytes())
        meta=json.loads(receipt.read_bytes())
        file=root/(prefix+".bin")
        if name=="b":
            policy=record["selection"]
        else:
            need(meta["selection"]==record["selection"]==policy)
        need(meta["proposals"]==sha(file) and sha(receipt)==record["ticket"])
        values=defaultdict(Counter)
        novel=defaultdict(Counter)
        by_fold=defaultdict(Counter)
        ceilings=Counter()
        attribution=Counter()
        switches=defaultdict(Counter)
        gap=Counter()
        observed=set()
        def allowed(x,y):
            return (x==y or len(x)<=1) and special not in y-x
        for i,((fold,text,y),line) in enumerate(zip(read(folds),file.open("rb"),strict=True)):
            pos,v,m=json.loads(line)
            p=dict(zip(labels,v,strict=True))
            a={k:frozenset(act) for k,act in m.items()}
            b=frozenset(k for k in labels if p[k]>=8388608)
            need(i==pos and b==a["base"])
            ranked=sorted(p,key=lambda k:-p[k])
            choices={b}|{frozenset(ranked[:n]) for n in range(5)}
            legal={t for t in choices if allowed(b,t)}
            need(a["safe"] in legal and a["exact_safe"] in legal and a["transfer"] in legal)
            need(a["raw"] in choices and a["veto"]==(a["raw"] if a["raw"] in legal else b))
            for k in ("threshold","threshold_safe"):
                pred=frozenset(s for s in labels if p[s]>=policy[k]["threshold"])
                if k=="threshold_safe" and not allowed(b,pred):
                    pred=b
                if k in a:
                    need(pred==a[k])
                a[k]=pred
            if name=="c":
                need(a["selected"]==a[policy["arm"]])
            for k,act in a.items():
                stats=dict(n=1,correct=int(act==y),multi=int(len(y)>=2 and act==y),extra=int(special in act-y),
                           missed=int(special in y-act),hits=len(act&y),proposed=len(act),target=len(y),
                           fixed=int(act==y!=b),lost=int(act!=y==b),changed=int(act!=b))
                values[k].update(stats)
                if text not in texts:
                    novel[k].update(stats)
                if act==y:
                    by_fold[fold][k]+=1
                switches[k]["up"]+=int(act!=y==a["safe"])
                switches[k]["down"]+=int(act==y!=a["safe"])
            observed.add(text)
            ceilings.update(rows=1,keep=int(y==b),unrestricted=int(y<=p.keys()),
                            prefix4=int(y in choices),legal4=int(y in legal),legal_any=int(allowed(b,y)),
                            safe=int(y==a["safe"]),exact=int(y==a["exact_safe"]),
                            either=int(y in (a["safe"],a["exact_safe"])))
            if y!=a["safe"]:
                if b!=y and len(b)>1:
                    attribution["must_preserve_multiple"]+=1
                elif special in y-b:
                    attribution["cannot_add_sensitive"]+=1
                elif y not in choices:
                    gap[max((ranked.index(k)+1 for k in y),default=0)-len(y)]+=1
                    attribution["long" if len(y)>4 else "rank"]+=1
                else:
                    attribution["choice"]+=1
        for collection,k in ((values,"summary"),(novel,"unseen")):
            for method,stats in collection.items():
                stats["micro_f1"]=round(2*stats["hits"]/max(1,stats["proposed"]+stats["target"]),8)
            need(collection==record[k])
        if name=="b":
            need(policy["arm"]==max(("base","count","transfer","threshold_safe","exact_safe","safe"),
                                    key=lambda k:values[k]["correct"]))
        else:
            need(record["passed"] and all(record["gates"].values()))
        need(ceilings["safe"]+sum(attribution.values())==ceilings["rows"]==ceilings["unrestricted"])
        need(ceilings["safe"]+attribution["choice"]==ceilings["legal4"] and
             ceilings["legal4"]+attribution["long"]+attribution["rank"]==ceilings["legal_any"])
        texts.update(observed)
        stages[name]=dict(receipt=sha(path),ceilings=ceilings,causes=attribution,skip_gap=gap,
                          comparisons={k:contrast(v["up"],v["down"]) for k,v in switches.items()},by_fold=by_fold)
    return stages


if __name__=="__main__":
    out={d:audit(Path(sys.argv[1]),Path(sys.argv[2]),d) for d in ("banking","hotels")}
    print(json.dumps(dict(code=sha(Path(__file__)),upstream=REF,results=out,posthoc=True),indent=2,sort_keys=True))
