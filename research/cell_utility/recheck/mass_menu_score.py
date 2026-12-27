"""Two-panel label evaluation after frozen domain tuning."""
import json
from pathlib import Path
import sys
import numpy as np
from .mass_inputs import panel,checked,need,code,D,N
from .mass_menu import select,features,inputs,corrected,services,forced,readout
from .mass_direct import best
from .mass_score import comparison,decision

EXTERNAL = {"shift":"f1226de6cf8f1f6c3a3ca681ccb67a92f0b37456dedd1b1e653a31fa3183bec7","add":"c5f67842861de1e55e77f7ad35d5f3ea89b629cfc8bcc9cff44cb337a14fc1fb","prior":"32f590d67e50a21b79c38e3a78a12cd3ca2cde10913a3146d360203d2c65b8df","zero":"e35ea7fd827b197b160a1bc0f0ccfa525125d705839175f5aca2de4becc25288"}


def panels(root):
    labels,lang,_ = panel(root,True)
    a,_ = features(root,"e")
    b,d = features(root,"v")
    desc = d["second"]
    old = checked(root,"panel")
    all_ids = {str(i) for v in old["ids"].values() for i,_ in v}
    fresh = {str(i) for i,k in desc["selection"]}
    need(len(fresh)==len(desc["selection"])==220 and not fresh&all_ids,"disjoint ids")
    need(np.array_equal(lang[D:].reshape(-1,10),np.tile(np.arange(10),(232,1))),"languages")
    first = np.array([v=="0" for v in old["exact"]])
    yield "one",a[D:],labels[D:],first
    second = np.repeat([k for i,k in desc["selection"]],10)
    yield "two",b[:2200],second,np.array([v=="0" for v in desc["all_prior"]])


def predict(root):
    design = json.loads(Path(__file__).with_name("mass_menu.json").read_bytes())
    need(design==select(root),"development choice")
    def spec(name):
        return design["models"][name]["choice"][0]
    x,p,ix,y,o,sets,_,_ = inputs(root)
    weights = {m:readout(x[ix],y,p,m,*spec(m)) for m in ("shift","add","zero")}
    weights["prior"] = p
    w = weights["shift"]
    hard = {}
    for k,(rows,d) in sets.items():
        hard[k] = services(x[rows],d,*spec("hard_"+k))
        for key,params in ((k,spec(k)),("at_any_"+k,spec("any"))):
            r,t = params
            weights[key] = corrected(w,services(x[rows],d,r),o,t)
    return weights,hard,y,o


def evaluate(root):
    weights,hard,labels,o = predict(root)
    result = {}
    for name,x,y,keep in panels(root):
        idx = np.arange(len(y))%10>=4
        need(keep.shape==y.shape and np.all(np.ptp(y.reshape(-1,10),axis=1)==0),"fixed labels")
        base = x@weights["shift"]
        pred = {}
        for k,w in weights.items():
            s = x@w
            pred[k] = best(s)
            if k in ("any","full","partial") or k.startswith("at_any"):
                for j in range(18):
                    # Keep original global tie priority even inside a menu.
                    m = o==j
                    def within(a):
                        return (a[:,m]-1e-10*np.flatnonzero(m)).argmax(1)
                    need(np.array_equal(within(s),within(base)),"within-menu action")
        for k,h in hard.items():
            pred["hard_"+k] = forced(base,x@h,o)
        if name=="two":
            for key,stamp in EXTERNAL.items():
                need(decision(pred[key])==stamp,"pinned policy "+key)
        result[name] = {}
        for k,a in pred.items():
            wrong_class = ~np.isin(y,labels)
            def counts(mask):
                return [int(mask.sum()),int((o[a[mask]]==o[y[mask]]).sum()),int((y[mask]==a[mask]).sum())]
            def aligned(v):
                return (v[idx]==y[idx]).reshape(-1,6)
            result[name][k] = dict(new=counts(idx),missing=counts(idx&wrong_class),
                                   prior_disjoint=counts(idx&keep),all_rows=counts(np.ones(len(y),bool)),
                                   languages=aligned(a).sum(0).tolist(),actions=decision(a),
                                   change=comparison(aligned(a),aligned(pred["shift"])))
        need(np.array_equal(pred["any"],pred["at_any_any"]),"matched control")
    return dict(panels=result,passed=all(
        row["any"]["new"][2]>max(row["full"]["new"][2],row["shift"]["new"][2]) and
        min(row["any"]["change"]["languages"])>=0 for row in result.values()))


if __name__=="__main__":
    print(code(evaluate(sys.argv[1])))
