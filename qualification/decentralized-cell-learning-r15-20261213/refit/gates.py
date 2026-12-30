"""Exploratory rank-constrained hidden edits of the same width after the pair baseline."""
from compare_heads import (HERE,ct,d,X,Y,y,L,np,solve,library,design,time,csv,hashlib,
                           tempfile,sys,Path,random,json)
from scipy.linalg import solve_triangular

def pencil(tr,h):
    cache=np.zeros((2,d.T),dtype='i4')
    x,t=X[tr],y[tr]
    h.apply(cache.ctypes.data,x.ctypes.data,t.ctypes.data,len(t),1)
    m=cache.sum(axis=0,dtype='i4')
    rows=m[d.S:].reshape(d.P,27).astype(float)
    G=np.empty((62,d.P))
    for j in range(62):
        h.rectangle(m.ctypes.data,j,G[j].ctypes.data)
    fixed=G[:,:62]+L*np.eye(62)
    T=solve(fixed,G[:,62:])
    residual=rows[62:]-T.T@rows[:62]
    candidates=[]
    index=np.zeros((61,61),dtype=int)
    index[d.A,d.B]=np.arange(len(d.A))
    index+=index.T
    for i in range(61):
        others=np.delete(np.arange(61),i)
        js=index[i,others]
        if not rows[i].sum():
            continue
        cross=G[:,62+js]
        cov=cross[others]+L*np.eye(60)-cross.T@T[:,js]
        ch=np.linalg.cholesky(cov)
        Z=solve_triangular(ch,residual[js],lower=True,check_finite=False)
        u,s,_=np.linalg.svd(Z,full_matrices=False)
        V=solve_triangular(ch.T,u,lower=False,check_finite=False)
        V/=np.linalg.norm(V,axis=0)
        for k,gain in enumerate(s**2):
            if gain<=1e-9:
                continue
            v=V[:,k]
            candidates.append((gain,k,i,np.insert(v,i,0.)))
    return sorted(candidates,key=lambda z:-z[0])

def fit(tr,rank,h,scale):
    keep=[c for c in pencil(tr,h) if c[1]<rank][:48]
    A=np.zeros((62,48))
    gates=[]
    for j,(_,_,i,v) in enumerate(keep):
        A[:61,j]=v*scale
        gates.append(i)
    x=X[tr].astype(float)
    # Fit on signed products before implementing the exact skip correction.
    H=x@A[:61]
    H[:,:len(gates)]*=x[:,gates]
    Z=np.column_stack((x,np.ones(len(x)),H))
    B=solve(Z.T@Z+L*np.eye(110),Z.T@Y[tr])
    for j,i in enumerate(gates):
        v=A[:61,j]
        hi=v.clip(min=0).sum()
        lo=v.clip(max=0).sum()
        A[61,j]=-hi
        A[i,j]=hi-lo
        B[i]+=lo*B[62+j]
    return A,B,len(keep)

def test():
    # Distinct signs, zero entries, table boundaries and all gate patterns.
    rng=np.random.default_rng(515)
    for _ in range(100):
        a=rng.integers(-8,9,7)
        xy=np.arange(256)[:,None]>>np.arange(8)&1
        z=xy[:,1:]@a
        hi,lo=a.clip(min=0).sum(),a.clip(max=0).sum()
        f=np.maximum(z+(hi-lo)*xy[:,0]-hi,0)+lo*xy[:,0]
        assert np.array_equal(f,z*xy[:,0])

def run(out):
    test()
    specs=[(1,1),(2,1),(4,1),(27,1),(27,.5),(27,2)]
    rows=[]
    scores={spec:np.zeros(len(y),'u1') for spec in specs}
    rng=random.Random(1315)
    with tempfile.TemporaryDirectory() as tmp:
        h=library(tmp)
        for f,blocks,te in d.splits(True):
            tr=np.concatenate(blocks)
            rng.shuffle(specs)
            for rank,scale in specs:
                before=time.process_time_ns()
                A,B,used=fit(tr,rank,h,scale)
                elapsed=time.process_time_ns()-before
                x=np.column_stack((X[te],np.ones(len(te))))
                pred=(design(x,A)@B).argmax(1)
                scores[rank,scale][te]=pred
                rows.append([rank,scale,f,used,int((pred==y[te]).sum()),elapsed,
                             hashlib.sha256(A.tobytes()+B.tobytes()).hexdigest()])
    with (out/'gates.csv').open('w') as fd:
        w=csv.writer(fd,lineterminator='\n')
        w.writerow('rank,scale,fold,units,hits,cpu_ns,digest'.split(','))
        w.writerows(rows)
    result={}
    for (r,s),pred in sorted(scores.items()):
        t=sum(row[5] for row in rows if row[:2]==[r,s])
        result[f'r{r}x{s}']=dict(hit=int((y==pred).sum()),active=int(((y!=0)&(y==pred)).sum()),
             extra=int(((y==0)&(pred!=0)).sum()),cpu_ms=t/1e6)
    (out/'gates.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(result)

if __name__=='__main__':
    run(HERE if len(sys.argv)==1 else Path(sys.argv[1]))
