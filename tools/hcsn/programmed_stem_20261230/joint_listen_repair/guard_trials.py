"""Evaluate the direction of the edit on the four fit sources and previously scored recordings."""
import material as m
import numpy as np
import onset,edges
from pathlib import Path
import json,sys


def analyze(w,y,z,d):
    rank=np.argsort(-z,kind='stable').argsort(1)
    pos=rank[:,6]==0
    win=pos&(y==8)
    harm=pos&(y==6)
    x=np.stack([onset.info(edges.analyse(u))for u in w])
    delta=z[:,6]-z[:,8]
    outs={}
    for key,match in [('win',win),('harm',harm)]:
        outs[key]=np.histogram(delta[match],[-10.,.05,.1,.15,.2,.3,2.])[0].tolist()
    for name,sel in [('all',pos),('weak',pos&(x[:,8]<3)),('lead',pos&(rank[:,8]<3))]:
        outs[name]=[int(np.sum(sel&win)),int(np.sum(sel&harm))]
    for length in (12,13,14):
        for cap in (.1,.15,.2,1.):
            keep=pos&(x[:,8]<3)&(rank[:,8]<3)&(x[:,0]>=length)&(delta<=cap)
            a=keep&(d>=0)
            outs[f'{length}_{cap}']=[int(t.sum())for t in (keep&win,keep&harm,a&win,a&harm)]
    return outs


def run(held,fit,work):
    old=m.known(held)
    seen=np.load(work/'base.npz',allow_pickle=False)
    result={}
    fitbook={}
    for cond,w in [('known',old),('noise',m.record.noise(old)),('fit',m.corpus.fetch(fit,'trial'))]:
        y=m.corpus.labels('trial')[1]if cond=='fit'else np.arange(len(w))%10
        for k in ['native','small']:
            if cond=='fit':
                model=m.dl.Listener()if k=='native'else m.dl.small()
                z,d,ok=model.score(w)
                fitbook[k+'__z']=z
                fitbook[k+'__d']=d
                fitbook[k+'__ok']=ok
            else:
                prefix=('clean'if cond=='known'else'noise')+'_'+k+'__'
                z,d=seen[prefix+'z'],seen[prefix+'d']
            r=analyze(w,y,z,d)
            result[cond+'_'+k]=r
            print(cond,k,r,flush=True)
    np.savez(work/'fitbook.npz',**fitbook)
    (work/'DEVELOP.json').write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
