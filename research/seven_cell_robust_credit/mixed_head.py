"""Predict per-sentence sets with no access to the evaluation labels."""
from collections import Counter
import json
from pathlib import Path
import sys
import os
from count_fit import proposals
from count_issue import FIT
from dialogue_credit import apply_tree
from mixed_fit import data
from mixed_source import HERE,PLAN,check,digest,dump,put,pin
from quarter_bare import mapped
from stack_live import Stack
from trace_source import rows
from trace_text import predict
from trace_state import Tree

LOCK="a9b13f7979ce0938f2127001fc792b200f541c2875652518417e649ec29b4344"


def issue(api,gate,domain,phase,checkpoints,prior,free,out,*extra):
    source=HERE/("mixed_"+domain+"_a.json")
    spec=json.loads(source.read_bytes())
    check(spec["domain"]==domain and spec["plan"]==PLAN,"A data")
    check(all(digest(HERE/k)==v for k,v in spec["code"].items()),"A definitions")
    selection=None
    if phase=="C":
        record,expected=extra
        check(digest(Path(record))==expected,"fixed B")
        decision=json.loads(Path(record).read_bytes())
        check(decision["domain"]==domain and decision["phase"]=="B" and decision["plan"]==PLAN,"B policy")
        selection=decision["selection"]
    else:
        check(phase=="B" and not extra,"only validation")
    models={}
    references={}
    for k,r in spec["policy"].items():
        file=checkpoints/(k+".json")
        check(digest(file)==r["sha"],"fit")
        obj=json.loads(file.read_bytes())
        models[k]=Tree(api,obj["stored"])
        references[k]=(obj["raw"],r["pack"]["factor"])
        check(pin(models[k].data)==r["pack"]["code"],"compiled fit")
    old=HERE/"count_fit.json"
    check(digest(old)==FIT,"frozen source task")
    record=json.loads(old.read_bytes())["families"]["pair"]
    check(digest(prior/"pair.json")==record["file"],"old model")
    models["transfer"]=Tree(api,json.loads((prior/"pair.json").read_bytes()))
    check(pin(models["transfer"].data)==record["pack"]["code"],"original image")
    meta=spec["model"]
    labels=meta["vocabulary"]
    def mask(ans):
        return sum(1<<labels.index(k) for k in ans)
    sensitive=mask(["BookRestaurant"]) if "BookRestaurant" in labels else 0
    texts=[s for _,s in rows(free/"items")]
    base,p=predict(checkpoints,meta,"free",data(texts),[[]]*len(texts))
    calls=Counter()
    rawrows={k:[] for k in references}
    native={k:[] for k in references}
    def value(name,features):
        q=models[name].evaluate(features)[0]
        calls[name]+=1
        if name in references:
            rawrows[name].append(features)
            native[name].append(q)
        return q
    with out.open("xb") as f:
        for i,(s,base_i,v) in enumerate(zip(texts,base,p,strict=True)):
            oldset=tuple(base_i)
            original=mask(oldset)
            def grant(action):
                code=gate(original,mask(action),sensitive)
                legal=(len(oldset)<2 or action==oldset) and ("BookRestaurant" not in action or "BookRestaurant" in oldset)
                check(code==int(legal)+2*int(len(action)>1),"mask boundary")
                calls["guard"]+=1
                return legal
            valid={}
            paired={}
            exact={}
            moved={}
            for a,row in proposals(labels,0,s,0,base_i,v):
                valid[a]=grant(a)
                exact[a]=value("exact",row)
                paired[a]=0 if a==oldset else value("pair",row)
                moved[a]=0 if a==oldset else value("transfer",row)
            def best(scores,restrict):
                # Preserve an exact tie, then prefer the earlier, smaller set.
                winner=oldset
                for a,score in scores.items():
                    if (not restrict or valid[a]) and score>scores[winner]:
                        winner=a
                return winner
            raw=best(paired,False)
            selected=best(paired,True)
            higher=[a for a in paired if valid[a] and len(a)>1]
            possible=selected
            gap=None
            if len(selected)<2 and higher:
                possible=max(higher,key=paired.get)
                gap=paired[selected]-paired[possible]
                check(gap>=0,"gap")
            output=dict(base=oldset,raw=raw,veto=raw if valid[raw] else oldset,safe=selected,
                        transfer=best(moved,True),transfer_raw=best(moved,False),one=[labels[v.index(max(v))]],
                        exact=best(exact,False),exact_safe=best(exact,True))
            if phase=="C":
                cutoff=selection["threshold"]
                fixed=tuple(k for k,z in zip(labels,v,strict=True) if z>=cutoff)
                output["threshold"]=fixed
                output["threshold_safe"]=fixed if grant(fixed) else oldset
                cap=selection["expansion"]
                output["expanded"]=oldset if cap is None else possible if gap is not None and gap<=cap else selected
            f.write(dump([i,v,output,gap,possible]))
    for t in models.values():
        t.verify()
    diagnostics={}
    for k,(tree,scale) in references.items():
        score=apply_tree(tree,rawrows[k])
        q=native[k]
        err=max(abs(float(a)-b*scale/(1<<64)) for a,b in zip(score,q,strict=True))
        signs=sum(int((a>0)!=(b>0)) for a,b in zip(score,q,strict=True))
        check(err<1e-11,"frozen output agreement")
        diagnostics[k]=dict(maximum=err,sign_disagreements=signs)
    return dict(domain=domain,phase=phase,fit=digest(source),selection=selection,proposals=digest(out),n=len(texts),
                calls=dict(calls),vocabulary=labels,code=digest(Path(__file__)),library=LOCK,origin=FIT,
                distribution=api.lock,features=digest(free/"items"),diagnostics=diagnostics,plan=PLAN)


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    owned=[]
    try:
        gate=mapped(Path(sys.argv[2]),LOCK,"mixed",owned)["set_wide"]
        report=issue(api,gate,*sys.argv[3:5],*map(Path,sys.argv[5:9]),*sys.argv[9:])
        print(json.dumps(report,sort_keys=True,indent=2))
    finally:
        api.close()
        for fd in owned:
            os.close(fd)
