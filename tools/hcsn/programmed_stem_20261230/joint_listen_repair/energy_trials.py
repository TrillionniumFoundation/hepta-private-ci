"""Check voiced energy duration and absolute dominance on known clips."""
import material as m
import onset,edges
import json,sys
from pathlib import Path
import numpy as np

def diagnostic(held,fit,work):
    old=m.known(held)
    result={}
    for cond,w in [('clean',old),('noise',m.record.noise(old)),('fit',m.corpus.fetch(fit,'trial'))]:
        y=m.corpus.labels('trial')[1]if cond=='fit'else np.arange(len(w))%10
        seen=np.load(work/('fitbook.npz'if cond=='fit'else'base.npz'),allow_pickle=False)
        x=np.stack([onset.info(edges.analyse(u)) for u in w])
        for name in ['native','small']:
            prefix=(''if cond=='fit'else cond+'_')+name+'__'
            z,d=[seen[prefix+k]for k in ('z','d')]
            rank=np.argsort(-z,kind='stable').argsort(1)
            out={}
            for level in (6.5,7.,7.5,8.,8.5,9.):
                for minframe in (0,12):
                    for cap in (.12,.15):
                        active=(rank[:,6]==0)&(rank[:,8]<3)&(x[:,8]<3)&(z[:,6]-z[:,8]<=cap)
                        active&=(x[:,0]>=minframe)&(x[:,2]>=level)
                        issued=active&(d>=0)
                        out[str((level,minframe,cap))]=[int(a.sum())for a in [active&(y==8),active&(y==6),issued&(y==8),issued&(y==6)]]
            result[cond+'_'+name]=out
            print(cond,name,[(k,v)for k,v in out.items()if '12, 0.15' in k],flush=True)
    (work/'ENERGY.json').write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    diagnostic(*map(Path,sys.argv[1:]))
