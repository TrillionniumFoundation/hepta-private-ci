"""Score a locked four-language selection on 232 groups of ten requests."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from .mass_inputs import data,admit,need,code,N,D,T
from .mass_direct import best,fit,values,select
from .mass_baselines import train,predict

HERE = Path(__file__).resolve().parent


def decision(a):
    return sha256(a.astype("u1").tobytes()).hexdigest()


def choice(root):
    choice0 = json.loads((HERE/"mass_choice.json").read_bytes())
    x,y,lang,_,flags,_ = data(root)
    need(code(select(x,y,lang,flags))==code(choice0),"development lock")
    return choice0["choice"][0]


def comparison(a,b):
    delta = a.sum(1)-b.sum(1)
    return dict(wins=int((a&~b).sum()),losses=int((b&~a).sum()),
                languages=(a.sum(0)-b.sum(0)).tolist(),
                groups=[int((delta>0).sum()),int((delta==0).sum()),int((delta<0).sum())],
                histogram=np.bincount(delta+6,minlength=13).tolist())


def study(root):
    spec = choice(root)
    x,y,lang,owner,flags,acts = data(root,True)
    test = (np.arange(T)>=D)&(lang>=4)
    need(np.array_equal(lang[test].reshape(232,6),np.tile(np.arange(4,10),(232,1))),"languages")
    need(np.all(np.ptp(y[test].reshape(232,6),axis=1)==0),"groups")
    ref = json.loads((HERE/"mass_reference.json").read_bytes())
    records,completed,verified = {},{},[]
    def save(name,pred,labels,check=False):
        stamp = decision(pred)
        if check:
            need(stamp==ref[name],"action mismatch "+name)
            verified.append(name)
        solved = (pred==y)
        hold = solved[test].reshape(232,6)
        covered = np.isin(y[test],np.unique(labels))
        completed[name] = hold
        records[name] = dict(decision=stamp,train=len(labels),classes=len(set(labels)),
                             dev=int(solved[N:D].sum()),known=int(solved[D:].sum()-hold.sum()),
                             languages=hold.sum(0).tolist(),total=int(hold.sum()),
                             service=int((owner[pred[test]]==owner[y[test]]).sum()),
                             uncovered=[int((~covered).sum()),int(solved[test][~covered].sum())])
    for mode,t in enumerate(("raw","center")):
        for j,k in enumerate("sqm"):
            save("teacher_"+t+"_"+k,acts[:,mode,j],[],True)
        for p,s in [(1,7),(2,7),(4,7),(8,7)]+[(15,i) for i in range(1,8)]:
            idx,truth = admit(y,lang,flags,p,s,mode)
            if mode:
                save(f"selected_{p}_{s}",best(values(fit(x[idx],truth,spec),x)),truth)
            for method in (("ridge","bp","separate") if (p,s)==(15,7) else ("ridge",)):
                key = f"{t}_m_{p}_{s}_{method}"
                pred = predict(train(x[idx],truth,method,owner),x,method,owner)
                save(key,pred,truth,key in ref)
    name = "selected_15_7"
    old = records["center_m_15_7_ridge"]
    bp = records["center_m_15_7_bp"]
    picked = records[name]
    primary = (picked["total"]>=bp["total"] and
               min(np.subtract(picked["languages"],old["languages"]))>=0)
    paired = {k:comparison(completed[name],v) for k,v in completed.items()}
    return dict(rows=records,primary=bool(primary),verified=verified,spec=spec,vs=paired)


if __name__=="__main__":
    print(code(study(sys.argv[1])))
