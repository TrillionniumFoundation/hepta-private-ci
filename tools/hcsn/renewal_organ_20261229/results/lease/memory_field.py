"""Fit no task labels. Separate the finite two-bit shift contract by direct affine weights.
The primal is materialized as F32. Rational convex mixtures independently bound its robustness.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib,os,sys,json
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
import numpy as np
BASE=Path(__file__).resolve().parent
BASE_ID='e83a67a5ec847e38e0595704aff7414819d22361c7f9149effc23916045c0173'
SOURCE='tools/hcsn/leased_stem_20261230/'
def sha(b):return hashlib.sha256(b).hexdigest()
def parent(prefix):
    src=Path(prefix).resolve()
    for k,v in json.loads((BASE/'sources.json').read_bytes()).items():
        if sha((src/k).read_bytes())!=v['sha256']:raise ValueError('pin '+k)
    sys.path.insert(0,str(src))
    from tools.hcsn.leased_stem_20261230.model import Stem
    model=Stem.loads((src/SOURCE/'hepta_hcsn_leased_stem_v1.npz').read_bytes())
    assert model.identity==BASE_ID and model.backend=='hia-f64' and model.exact_receipt
    return model
def copy_host(m):
    return type(m)(m.config,m.core,m.readout,m.rates,m.memory_weights,backend='numpy',
                   contract=m.contract,exact_receipt=m.exact_receipt)
def event(v):
    a=np.zeros(32)
    if v is not None:
        if v not in (0,1):raise ValueError('bit')
        a[1]=2*v-1
    return a
def graph(m,n,native=None,elapsed=1.):
    # Lexicographic breadth first. Position of nonempty length-L word u = 2**L-2+int(u,2).
    cur=[(m.initial(),0)]
    feats=[];targets=[];outputs=[]
    for j in range(n):
        nxt=[]
        for state,prev in cur:
            for bit in (0,1):
                _,s,_=m.step(event(bit),state,elapsed=elapsed,native=native)
                y,q,f=m.step(event(None),s,elapsed=elapsed,native=native)
                assert (q.receipt,q.receipt_cursor)==(0,-1)and (f[-3:]==[0.,1.,1.]).all()
                feats.append(f);targets.append([2*bit-1,2*prev-1]);outputs.append(y)
                nxt.append((q,bit))
        cur=nxt
    return np.array(feats),np.array(targets),np.array(outputs)
def dual_gap(A,t,mix):
    # A weighted sum of signed margins cancels the affine offset, including any constant feature.
    assert sum(mix.values())==1 and sum(w*int(t[i])for i,w in mix.items())==0 and min(mix.values())>=0
    return max(abs(sum(F(float(A[i,j]))*int(t[i])*w for i,w in mix.items()))for j in range(A.shape[1]))
def bound(q,t):
    w={i:F(float(x))for i,x in enumerate(q)if x>0}
    sums={s:sum(a for i,a in w.items()if t[i]==s)for s in (-1,1)}
    return {i:v/(2*sums[t[i]])for i,v in w.items()}
def intersection(A,t,z):
    from scipy.optimize import linprog
    m,n=A.shape
    mat=np.vstack((np.ones(m),t,z.T*t))
    b=np.r_[1.,np.zeros(1+n)]
    res=linprog(np.zeros(m),A_eq=mat,b_eq=b,method='highs')
    if not res.success:raise ValueError('no witness')
    cols=np.flatnonzero(res.x>0).tolist()
    rows=[[F(1)for i in cols]+[F(1)],[F(int(t[i]))for i in cols]+[F(0)]]
    for j in range(n):rows.append([F(float(A[i,j]))*int(t[i])for i in cols]+[F(0)])
    for j in range(len(cols)):
        k=next(k for k in range(j,len(rows))if rows[k][j])
        rows[k],rows[j]=rows[j],rows[k]
        rows[j]=[x/rows[j][j]for x in rows[j]]
        for i,r in enumerate(rows):
            if i!=j:rows[i]=[a-r[j]*b for a,b in zip(r,rows[j])]
    mix={i:rows[j][-1]for j,i in enumerate(cols)}
    assert dual_gap(A,t,mix)==0
    return mix
def encode(mix):return {str(i):str(w)for i,w in mix.items()}
def exact_margin(A,t,w):
    entries=[(j,F(float(v)))for j,v in enumerate(w)if v]
    norm=sum(abs(v)for j,v in entries if j!=len(w)-1)
    return min(int(y)*sum(F(float(x[j]))*v for j,v in entries) for x,y in zip(A,t,strict=True))/norm
def derive(X,t,sub):
    from scipy.optimize import linprog
    A=X[:,sub]
    m,n=A.shape
    mid=(A.max(0)+A.min(0))/2
    scale=np.ptp(A,axis=0)
    assert min(scale)>0
    z=(A-mid)/scale
    r=np.column_stack((z,-z,np.ones(m)))
    c=np.r_[1/scale,1/scale,0.]*max(scale)
    sol=linprog(c,A_ub=-t[:,None]*r,b_ub=-np.ones(m),bounds=[(0,None)]*(2*n)+[(None,None)],method='highs')
    if sol.status==2:
        return dict(columns=sub,intersection=encode(intersection(A,t,z)),upper='0')
    if not sol.success:raise ValueError(sol.message)
    mix=bound(-sol.ineqlin.marginals,t)
    upper=dual_gap(A,t,mix)
    w=np.zeros(X.shape[1]);w[sub]=(sol.x[:n]-sol.x[n:2*n])/scale
    w[-1]=sol.x[-1]-mid@w[sub]
    w=(w/sum(abs(w[:-1]))).astype('<f4')
    lower=exact_margin(X,t,w)
    if not 0<lower<=upper:raise ValueError('bounds')
    return dict(columns=sub,mix=encode(mix),upper=str(upper),lower=str(lower),upper_float=float(upper),
        lower_float=float(lower),nonzero=int(np.count_nonzero(w)),weights=w.tolist())
def child(m,head,which=(0,1)):
    w=m.readout.copy()
    for j in which:w[4+j]=head[j]['weights']
    new=m.replace_readout(w)
    assert new.parent==m.identity and new.core_id==m.core_id
    assert np.flatnonzero((m.readout!=w).any(axis=1)).tolist()==[4+j for j in which]
    return new
def build(src,dst):
    import scipy
    m=parent(src);host=copy_host(m)
    a,b,_=graph(host,8)
    groups={'joint':list(range(68)),'hidden':list(range(64)),'theta':list(range(64,68))}
    proof={}
    for name,sub in groups.items():
        proof[name]=[derive(a,b[:,j],sub)for j in range(2)]
        print(name,[(v.get('lower_float'),v.get('upper_float'))for v in proof[name]],flush=True)
    assert all('intersection'in row for row in proof['theta'])
    variants={'row':(0,1),'column':(0,),'older':(1,)}
    ids={k:child(m,proof['joint'],ix).identity for k,ix in variants.items()}
    record=dict(parent=m.identity,core=m.core_id,projections=proof,versions=ids,parameters=variants,scipy=scipy.__version__,
        numpy=np.__version__,features=sha(a.astype('<f8').tobytes()),spec=sha(b.astype('<i2').tobytes()),horizon=8,coordinate=1)
    with Path(dst).open('x')as f:print(json.dumps(record,indent=1,sort_keys=True),file=f)
if __name__=='__main__':build(*sys.argv[1:])
