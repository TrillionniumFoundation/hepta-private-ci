"""Post-hoc paired decompositions, a fixed-pool bound and actual-score corrections."""
from fractions import Fraction as F
import json
from collections import Counter
from pathlib import Path
import sys

from coupled_int import DELAYS,Q,exact,nearest
from evaluate import require
from mix_credit import K,R,INIT,quantize,decode,series,exact as refresh
from mix_study import raw,source
from replay import digest,read,same
from lineage import slots


def analyze(seq,proposals,item,choices,j,d):
    r,_,adopt=choices["weighted"]
    made=proposals[j]
    n=len(seq)-d
    costs={k:[] for k in ("rule0","after_gate","after_clip","matched_radius","short_mean","all_mean","weighted")}
    _,_,report,answers=series(seq,made,d,r,refresh)
    slot=item["chosen"]["0"]+1
    local=[0]+[1+k for k in slots(0)]
    inner=[0]*K
    full=[0]*K
    clip=[0]*K
    outer=[0]*K
    count=Counter()
    for t,(guess,avg,_) in enumerate(answers):
        u=seq[t]
        y=seq[t+d]
        z=[quantize(v-u,r) for v in made[t]]
        delta=quantize(y-u,r)
        clipped=max(-4*Q,min(4*Q,made[t][slot]))
        estimates=[made[t][slot],made[t][slot],clipped,decode(z[slot],u,r),
                   decode(nearest(sum(z[k] for k in local),len(local)),u,r),avg,guess]
        for index,(name,est) in enumerate(zip(costs,estimates,strict=True)):
            out=est if adopt or index==0 else u
            costs[name].append((out-y)**2)
        if not adopt:
            continue
        count["active"]+=1
        count["changed"]+=int(guess!=avg)
        count["outside"]+=int(abs(y-u)>r)
        # Recover the pre-projection aggregate by an independent delayed scan below.
        for k,v in enumerate(z):
            p=u+v*(r//R)
            q=decode(v,u,r)
            inner[k]+=(v-delta)**2
            full[k]+=(q-y)**2
            clip[k]+=(p-y)**2-(q-y)**2
    losses={k:F(sum(row),4*n*Q*Q) for k,row in costs.items()}
    if not adopt:
        return losses,count,None
    ix=min(range(K),key=full.__getitem__)
    gap=losses["weighted"]*2-F(full[ix],2*n*Q*Q)
    bucket=[[INIT]*K for _ in range(d)]
    own=0
    for t,(guess,_,_) in enumerate(answers):
        u=seq[t]
        y=seq[t+d]
        wt=bucket[t%d]
        z=[quantize(v-u,r) for v in made[t]]
        a=nearest(sum(x*b for x,b in zip(z,wt,strict=True)),sum(wt))
        same(guess,decode(a,u,r),"noninteracting residue classes")
        value=quantize(y-u,r)
        own+=(a-value)**2
        for k,p in enumerate(z):
            outer[k]+=abs((u+value*(r//R)-y)*(a-p)*(r//R))
        # Advancing now is valid only within this lane. No earlier ticket
        # reads the next weights until t+d.
        bucket[t%d]=[refresh(w,a,value,p) for w,p in zip(wt,z,strict=True)]
    scaled=F((own-inner[ix])*(r//R)**2,2*n*Q*Q)
    correction=F(2*outer[ix]+clip[ix],2*n*Q*Q)
    require(gap<=scaled+correction,"outside and clipping bound")
    unit_bound=sum(lane[-1] for lane in report["lanes"])/n
    upper=unit_bound*(r/(4*Q))**2+float(correction)
    require(float(gap)<=upper+1e-12,"raw-scale upper bound")
    return losses,count,dict(best_slot=ix,deploy_gap=float(gap),inside=float(scaled),
                             correction=float(correction),upper=upper,internal_bound=unit_bound)


def main(root,path):
    same(read("mix_lock.json")["jobs"],digest(path),"choices")
    masks=json.loads(path.read_bytes())
    scores=read("mix_scores.json")
    by_source={}
    totals=[Counter(),Counter()]
    count=[Counter(),Counter()]
    bounds=[]
    for name,pair in masks.items():
        seq,meta=source(root,name)
        b=meta["b"]
        by_source[name]=[]
        for i,(item,choice) in enumerate(pair):
            forecasts=raw(seq,b,item,exact)
            panel=Counter()
            budget=[]
            for j,d in enumerate(DELAYS):
                loss,metrics,bound=analyze(seq[b:],forecasts,item,choice,j,d)
                panel.update(loss)
                count[i].update(metrics)
                if bound is not None:
                    bounds.append(bound)
                budget.append(bound)
            for before,after in (("rule0","initial_program"),("weighted","weighted"),("all_mean","equal_same_radius")):
                same(float(panel[before]),scores["details"][name][i]["loss"][after],"original outcome")
            totals[i].update(panel)
            by_source[name].append(dict(loss={k:float(v) for k,v in panel.items()},bounds=budget))
    summaries=[]
    for row in totals:
        names=list(row)
        sums={k:float(v/len(masks)) for k,v in row.items()}
        changes={k:float((row[k]-row[prev])/len(masks)) for prev,k in zip(names,names[1:])}
        summaries.append(dict(average=sums,changes=changes))
    return dict(summaries=summaries,counts=count,by_source=by_source,
                bounds=dict(n=len(bounds),largest=max(t["upper"] for t in bounds),
                         smallest=min(t["upper"] for t in bounds),
                         worst_gap=max(t["deploy_gap"] for t in bounds)))


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
