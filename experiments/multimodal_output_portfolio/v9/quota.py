"""Pathwise batch budgets with the same templates as the best dev plans."""
import media as m
import timing
from media import np, json, Path, sys


def quota(data,event):
    a,x,p,y,w = m.banks(data,event)
    moments,_,_ = m.costs(p,y,w)
    tr,ev = np.flatnonzero(a<48),np.flatnonzero(a>=64)
    row = [m.PLANS.index((1,j)) for j in (2,3)]
    diff = moments[:,row[1]]-moments[:,row[0]]
    forecasts = {}
    for key,z in [("initial",m.features(x,p,0)), ("early",timing.design(x,p,1,1)),
                  ("late",timing.design(x,p,2,1))]:
        forecasts[key] = m.ridge(z,diff,tr,ev,.12)
    people = a[ev]
    g = np.unique(people)
    n = len(ev)
    def block(values):
        return np.array([values[people==j].mean() for j in g])
    boot = np.random.default_rng(48771).integers(len(g),size=(9999,len(g)))
    rng = np.random.default_rng(825914)
    ids = rng.permutation(n)
    # Predeclared batch membership, labels and actor identities excluded.
    batches = [ids[k:k+16] for k in range(0,n,16)]
    out = {}
    for pct in (35,60):
        chosen = {k:np.zeros(n) for k in (*forecasts,"random","oracle","early_capped","late_capped")}
        used, limits, slots = [], [], 0
        for ii in batches:
            b = 1664*pct*len(ii)//100
            k = min(len(ii),(b-104*len(ii))//860)
            assert 0<=k<=len(ii)
            chosen["random"][ii] = k/len(ii)
            # Exactly k spectral and n-k image updates. Capped may buy fewer.
            for name,score in {**forecasts,"oracle":diff[ev]}.items():
                order = ii[np.argsort(-score[ii],kind="stable")]
                chosen[name][order[:k]] = 1.
                if name in ("early","late"):
                    ids_k = order[:k]
                    chosen[name+"_capped"][ids_k[score[ids_k]>0]] = 1.
            used.append(104*len(ii)+860*k)
            limits.append(b)
            slots+=k
            for weights in chosen.values():
                assert 104*len(ii)+860*weights[ii].sum() <= b+1.e-9
        for name in ("image","audio"):
            if name=="image" or pct==60:
                chosen[name] = np.full(n,float(name=="audio"))
        risk = {k:block(moments[ev,row[1]]-v*diff[ev]) for k,v in chosen.items()}
        scores = {k:dict(ce=float(np.log(u.mean())/m.ETA),
                         work=float((104+860*chosen[k].mean())/1664)) for k,u in risk.items()}
        contrasts={}
        for key,base in [("late","initial"),("late","random"),("late","early"),
                         ("late","image"),("late_capped","initial"),("late_capped","image")]:
            x1,x0 = risk[key],risk[base]
            interval = np.quantile(np.log(x1[boot].mean(1)/x0[boot].mean(1))/m.ETA,[.025,.975])
            contrasts[key+"-"+base] = dict(delta=scores[key]["ce"]-scores[base]["ce"],
                                           wins=int((x1<x0).sum()),interval=interval.tolist())
        out[str(pct)] = dict(requests=n,people=len(g),batches=len(batches),quotas=slots,
                             min_slack=min(b-u for b,u in zip(limits,used,strict=True)),
                             rows_spent=sum(used),rows_available=sum(limits),
                             scores=scores,contrasts=contrasts)
    return out


if __name__=="__main__":
    base,extra = map(Path,sys.argv[1:])
    result = {}
    for name,path in [("reference",None),("two_phrases",extra)]:
        d,_ = m.load_cache(base,path)
        for e in (True,False):
            result[name+("_event" if e else "_plain")] = quota(d,e)
    print(json.dumps(result,allow_nan=False))
