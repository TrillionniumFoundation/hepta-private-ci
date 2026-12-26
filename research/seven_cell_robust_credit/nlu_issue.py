"""Generate label-free predictions. Native HIA decides scores and guards, references only check them."""
from collections import Counter,defaultdict
import json
import os
from pathlib import Path
import sys

import numpy as np
from count_fit import proposals
from count_issue import FIT
from dialogue_credit import apply_tree
from nlu_fit import LOCK,read,forward,features
from nlu_source import PLAN,HERE,digest,check,dump,pin
from parts import pieces
from quarter_bare import mapped
from stack_live import Stack
from trace_state import Tree


def issue(api,gate,root,prior,domain,phase,dest,*extra):
    source=HERE/f"nlu_{domain}_a.json"
    spec=json.loads(source.read_bytes())
    check(spec["domain"]==domain and spec["plan"]==PLAN and spec["stack"]==api.lock and spec["gate"]==LOCK,
          "training receipt")
    check(all(digest(HERE/k)==v for k,v in spec["code"].items()),"training definitions")
    selection=None
    if phase=="c":
        record,expected=extra
        check(digest(Path(record))==expected,"frozen validation decision")
        decision=json.loads(Path(record).read_bytes())
        check(decision["plan"]==PLAN and decision["phase"]=="b" and decision["domain"]==domain and
              decision["code"]==digest(HERE/"nlu_score.py") and decision["issuer"]==digest(Path(__file__)) and
              decision["fit"]==digest(source),"validation specification")
        selection=decision["selection"]
    else:
        check(phase=="b" and not extra,"phase")
    labels=spec["labels"]
    book=spec["sensitive"]
    model=root/(domain+"_model")
    check(digest(model/"weights")==spec["weights"],"weights")
    w=np.fromfile(model/"weights",dtype="<f8").reshape(spec["shape"])
    x,info=read(root,domain,"fit","free")
    query,rec=read(root,domain,phase,"free")
    check(info["labels"]==rec["labels"]==labels and rec["sensitive"]==book,"vocabulary")
    readers=list(features(x))
    check([v.shape[1] for _,v in readers]==spec["vocabulary"],"text features")
    base,prob=forward(readers,w,query,labels)
    fixed=HERE/"count_fit.json"
    check(digest(fixed)==FIT,"fixed transfer")
    heads=dict(spec["parameters"],transfer=json.loads(fixed.read_bytes())["families"]["pair"])
    models={}
    reference={}
    for key,entry in heads.items():
        file=prior/"pair.json" if key=="transfer" else model/(key+".json")
        check(digest(file)==entry["file"],"parameters")
        data=json.loads(file.read_bytes())
        models[key]=Tree(api,data if key=="transfer" else data["fixed"])
        reference[key]=data if key=="transfer" else data["raw"]
        check(pin(models[key].data)==entry["pack"]["code"],"tree")
    def mask(a):
        return sum(1<<labels.index(k) for k in a)
    protected=mask((book,))
    design=defaultdict(list)
    native=defaultdict(list)
    spans=[]
    cost=Counter()
    with dest.open("xb") as f:
        for i,(s,old,v) in enumerate(zip(query,base,prob,strict=True)):
            xmask=mask(old)
            def grant(action):
                code=gate(xmask,mask(action),protected)
                legal=(len(old)<2 or action==old) and (book not in action or book in old)
                check(code==int(legal)+2*int(len(action)>1),"per-action protection")
                cost["mask"]+=1
                return bool(code&1)
            rank=sorted(labels,key=lambda k:(-v[labels.index(k)],k))
            allowed=[k for k in rank if k!=book or k in old]
            n=len(pieces(s)[0])
            count=old if len(old)>1 else tuple(sorted(allowed[:n]))
            check(grant(count),"count")
            out=dict(base=old,one=(rank[0],),count=count)
            useful={}
            indices={k:{} for k in models}
            for a,row in proposals(labels,0,s,0,old,v):
                useful[a]=grant(a)
                for name,tree in models.items():
                    if name!="exact" and a==old:
                        indices[name][a]=None
                        continue
                    indices[name][a]=len(native[name])
                    design[name].append(row)
                    native[name].append(tree.evaluate(row)[0])
                    cost[name]+=1
            def best(name,restrict):
                choices=[old]+[a for a in useful if a!=old and (not restrict or useful[a])]
                ids=[indices[name][a] for a in choices]
                j=max(range(len(ids)),key=lambda t:0 if ids[t] is None else native[name][ids[t]])
                spans.append((name,ids,j))
                return choices[j]
            raw=best("pair",False)
            out.update(raw=raw,veto=raw if useful[raw] else old,safe=best("pair",True),
                       transfer=best("transfer",True),exact_safe=best("exact",True))
            if selection is not None:
                for k in ["threshold","threshold_safe"]:
                    t=selection[k]["threshold"]
                    choice=tuple(name for name,z in zip(labels,v,strict=True) if z>=t)
                    out[k]=choice if k=="threshold" or grant(choice) else old
                out["selected"]=out[selection["arm"]]
            f.write(dump([i,v,out]))
    approx={}
    diff=Counter()
    gap={}
    for key,tree in models.items():
        tree.verify()
        z=apply_tree(reference[key],design[key])
        scale=heads[key]["pack"]["factor"]
        err=max(abs(float(a)-b*scale/(1<<64)) for a,b in zip(z,native[key],strict=True))
        check(err<1e-11,"tree evaluation")
        gap[key]=err
        approx[key]=z
    for key,ids,j in spans:
        alternate=max(range(len(ids)),key=lambda t:0 if ids[t] is None else approx[key][ids[t]])
        diff[key]+=int(alternate!=j)
    return dict(plan=PLAN,domain=domain,phase=phase,code=digest(Path(__file__)),fit=digest(source),gate=LOCK,
                transfer=FIT,query=rec["free"],proposals=digest(dest),n=len(query),calls=cost,
                maximum_gap=gap,decision_differences=diff,selection=selection)


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    owned=[]
    try:
        gate=mapped(Path(sys.argv[2]),LOCK,"nlu",owned)["nlu_allowed"]
        result=issue(api,gate,Path(sys.argv[3]),Path(sys.argv[4]),*sys.argv[5:7],Path(sys.argv[7]),*sys.argv[8:])
        print(json.dumps(result,sort_keys=True,indent=2))
    finally:
        api.close()
        for fd in owned:
            os.close(fd)
