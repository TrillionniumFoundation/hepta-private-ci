"""Post hoc certificate on the exact, finite, label-free training proxy."""
from shared import np,TRAIN,sample,survey,first,try_bias,record,load,tag,F,sys
from library import N,K,POINTS,DX

Q=10**12

def bound(A,ids):
    n=len(A)
    pool=K
    levels=np.zeros(n,dtype=np.int64)
    upper=int(A.max(axis=1).sum())+n
    path=[]
    for j in ids:
        extra=(A-levels[:,None]).clip(min=0).sum(axis=0)
        cap=int(levels.sum())+int(np.sort(extra)[-pool:].sum())+(pool+1)*n
        upper=min(upper,cap)
        levels=np.maximum(levels,A[:,j])
        path.append(int(levels.sum()))
    return dict(lower=path[-1],upper=upper,fraction=str(F(path[-1],upper)))

def audit():
    book=load('bank.json')
    panel=sample(TRAIN,N)
    assert tag(panel)==book['panel']
    matrix=np.zeros((2*N,len(POINTS)),dtype=np.int64)
    for k,p in enumerate(panel['plain']+panel['stress']):
        options=try_bias(POINTS,*survey(p,first(p)))
        for d,z,cuts in options:
            g=z+F(1,500)
            assert 0<g<=3
            matrix[k,round(d/DX)-1]=int(g*Q)
    assert 3*Q*len(matrix)*K<2**63
    data={}
    for key,row in book['arms'].items():
        ids=[round(x/DX)-1 for x in row['offsets']]
        d=bound(matrix,ids)
        assert d['lower']<=d['upper']
        data[key]=d
    return dict(scale=Q,items=len(matrix),scores=data)

if __name__=='__main__':
    data=audit()
    print(data,flush=True)
    print(record('fit_bound.json',data,sys.argv[1]))
