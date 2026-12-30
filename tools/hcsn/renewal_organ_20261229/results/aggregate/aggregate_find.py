"""Optional discovery only. The published integer witnesses are checked without a solver."""
import numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.sparse import lil_matrix
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
def one(row,k,losses=None):
    p,t,minimum=row['groups']
    data=np.arange(1800).reshape(60,10,3)
    rel=[]
    def add(indices,lo,hi=None):
        rel.append((indices,lo,lo if hi is None else hi))
    def term(v,c=1):return [(x,c)for x in v.flat]
    for i,rowv in enumerate(data):
        for cells in rowv:add(term(cells),0,50)
        a,b=term(rowv[:,0]),term(rowv[:,1],-1)
        if i<p:
            add(a+b,1,500)
            if k is not None:add(a+b+b,*( (6,500) if i<k else (-500,5) ))
        elif i<60-t:add(a+b,0)
        elif i==59:add(a+b,minimum)
        else:add(a+b,minimum,-1)
    for j in range(10):
        if losses is not None:add(term(data[:,j,1]),losses[j])
        add(term(data[:,j,0])+term(data[:,j,2]),row['new'][j])
        add(term(data[:,j,1])+term(data[:,j,2]),row['old'][j])
    add(term(data[:,:,0]),row['wins'])
    add(term(data[:,:,1]),row['losses'])
    x=lil_matrix((len(rel),1800));L=[];U=[]
    for i,(expr,lo,hi) in enumerate(rel):
        for j,c in expr:x[i,j]+=c
        L.append(lo);U.append(hi)
    from warnings import catch_warnings,simplefilter
    with catch_warnings():
        simplefilter('ignore',RuntimeWarning)
        fit=milp(np.zeros(1800),integrality=1,bounds=Bounds(0,50),constraints=LinearConstraint(x.tocsr(),L,U),
            options={'threads':1,'time_limit':18})
    print(k,fit.success,fit.message,file=sys.stderr)
    if fit.x is not None:return np.rint(fit.x).astype(int).reshape((60,10,3)).tolist()

if __name__=='__main__':
    z=json.loads((ROOT/'aggregate_input.json').read_bytes())['results']
    if len(sys.argv)>1 and sys.argv[1]=='shift':
        r=json.loads((ROOT/'aggregate_classes.json').read_bytes())['audio/negative1/parent']
        ex=r['example_fixed_shift']['1/20']
        result=[one(z['audio/negative1/parent'],None,v['losses'])for v in ex]
        print(json.dumps(result,sort_keys=True,separators=(',',':')))
        raise SystemExit
    out={}
    for w,lo in [('negative1',9),('negative4',1)]:
        row=z['audio/'+w+'/parent']
        out[w]={str(k):one(row,k) for k in [lo,58]}
    print(json.dumps(out,sort_keys=True,separators=(',',':')))
