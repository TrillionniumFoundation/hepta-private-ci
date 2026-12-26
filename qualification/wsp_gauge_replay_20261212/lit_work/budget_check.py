"""Exploratory capped-cost comparison. All menus use 9 validation calls incl. source."""
from public_repair import (SEEDS, adam, analytical, choose, features, gate, images,
                           predict, save_csv, score, source, split, verify)
from pathlib import Path
import sys
import time
import numpy as np

def run(root):
    selected=[]
    data=[]
    for ds,targets in [('mnist',[7]),('fashion',[2,9])]:
        r,v=split(root,ds)
        for seed in SEEDS:
            for t in targets:
                model=source(root,ds,seed,'US1' if ds=='mnist' else 'US1_'+str(t))
                w,b=model[2:]
                h,y=features(model,r)
                val=features(model,v)
                c=int(np.argmin(score(y,predict((h,y),(w,b)))))
                data.append((ds,seed,t,model,h,y,val,c))
    for ds,seed,t,model,h,y,val,c in data:
        w,b=model[2:]
        menus={
            'analytical':lambda: analytical(h,y,w,b,c,True),
            'adam_8':lambda: adam(h,y,w,b,c,range(1,9)),
            'adam_128':lambda: adam(h,y,w,b,c,(1,2,4,8,16,32,64,128)),
        }
        for name,evaluate in menus.items():
            times=[]
            chosen=None
            for i in range(6):
                start=time.perf_counter()
                choice,pair,_,_,num=choose(evaluate(),val,(w,b))
                assert num==9
                if i:
                    times.append((time.perf_counter()-start)*1e3)
                    assert chosen==choice
                chosen=choice
            selected.append((ds,seed,t,model,name,chosen,pair,float(np.median(times))))
    tests={ds:images(root/ds,'t10k') for ds in ['mnist','fashion']}
    results=[]
    for ds,seed,t,model,name,choice,pair,ms in selected:
        tst=features(model,tests[ds])
        raw=score(tst[1],predict(tst,model[2:]))
        rec=score(tst[1],predict(tst,pair))
        results.append(dict(dataset=ds,target=t,seed=seed,method=name,choice=choice,median_ms=ms,
                            test_gain_pp=100*(rec-raw).mean(),heldout=gate(raw,rec),
                            worst_recall_loss_pp=max(0,100*(raw-rec).max())))
    for key in menus:
        z=[r for r in results if r['method']==key]
        print(key,np.mean([r['test_gain_pp'] for r in z]),sum(r['heldout'] for r in z),
              np.median([r['median_ms'] for r in z]))
    return results

if __name__=='__main__':
    save_csv(Path(sys.argv[2])/'equal_budget.csv',run(verify(sys.argv[1])))
