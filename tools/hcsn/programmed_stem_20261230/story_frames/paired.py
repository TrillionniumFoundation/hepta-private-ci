"""After-first-score paired sensitivity. No read access by any prediction program."""
from pathlib import Path
from collections import Counter,defaultdict
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from aggregate import history,view,split,get,normalize,AGG,numeric,state,h
NAMES=['parent','main','single','revised','early','no_mask','no_secondary']
def group_stats(x,idx,values):
    ix=defaultdict(list)
    for i in idx:ix[normalize(x[i])].append(i)
    def units(sub):
        z=values[sub]
        sums=z.sum(0)
        benefit=(z==1).sum(0)
        err=(z==-4).sum(0)
        return [len(sub),sums[1],sums[1]-sums[0],sums[1]-sums[2],sums[1]-sums[3],
                benefit[1]-benefit[0],err[1]-err[0]]
    matrix=np.asarray([units(rows) for rows in ix.values()])
    assert matrix[:,0].sum()==len(idx)
    gen=np.random.Generator(np.random.PCG64(347812))
    rates=[]
    for _ in range(100):
        q=matrix[gen.integers(0,len(matrix),size=(100,len(matrix)))].sum(1)
        rates.extend(q[:,1:]/q[:,:1])
    dist=np.quantile(rates,[.025,.5,.975],axis=0).round(8)
    r=values[idx]
    utility={str(k):dict(zip(NAMES,((r==1).sum(0)-k*(r==-4).sum(0)).tolist(),strict=True)) for k in [0,1,2,4,8,10,12]}
    return dict(n=len(idx),groups=len(ix),largest_group=int(matrix[:,0].max()),
       positive=int((matrix[:,2]>0).sum()),negative=int((matrix[:,2]<0).sum()),
       score_penalty=utility,rates=dist.tolist())
def main(root,raw,pred):
    assert h(pred.read_bytes())==json.loads((D/'SEALED.json').read_bytes())['sealed']
    xs=view(raw);flags=split(history(root),xs)
    events=json.loads(pred.read_bytes())['events']
    labels=[numeric(z['lSolutions']) for z in json.loads(get(raw,AGG,598951))]
    ar=np.asarray([[{'Y':1,'X':-4,'-':0}[state(events[k][i][0],y)] for k in NAMES] for i,y in enumerate(labels)])
    out={k:group_stats(xs,[i for i,t in enumerate(flags) if k=='all' or t==k],ar) for k in ['all','far']}
    out['columns']=['main','main_minus_parent','main_minus_single','main_minus_revised',
        'right_minus_parent','wrong_minus_parent']
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))
