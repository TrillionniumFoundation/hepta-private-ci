"""Lock trial identities before building prefix histories or splitting folds."""
from pathlib import Path
import sys
import numpy as np
from conflicts import components,graph,history,require

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from learn import assignment,fingerprint,memory,prepare,sha,write


def panels(root,folder):
    _,_,_,_,table = prepare(root,folder,False)
    for d,(p,n,x,_,spec) in table.items():
        identities = np.column_stack((p.source,p.group,p.trial))
        group = np.unique(identities,axis=0,return_inverse=True)[1].ravel()
        folds = np.stack([assignment(n,k)[p.group]==2 for k in range(5)])
        require((folds.sum(axis=0)==1).all())
        for depth in (1,2,3):
            key = history(x,group,depth)
            if depth==2:
                observed = memory(x,identities)
                rows = np.unique(observed,axis=0,return_inverse=True)[1].ravel()
                require(len(set(rows))==len(set(key))==len(set(zip(rows,key))))
            for i,mask in enumerate([*folds,np.ones(len(group),bool)]):
                yield d,depth,i,(key[mask],group[mask],p.y[mask])


if __name__=="__main__":
    for d,depth,i,row in panels(*(Path(p).resolve() for p in sys.argv[1:])):
        nodes,e,info = graph(*row)
        sizes = [g.bit_count() for g in components(nodes,e)]
        print(d,depth,i,info["trials"],info["edges"],len(sizes),sorted(sizes,reverse=True)[:5],flush=True)
