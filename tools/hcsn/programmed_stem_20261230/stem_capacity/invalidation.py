"""Localized repair of score-cache dependencies. Data only, no actions."""
from bank import *
for path,h in json.loads((HERE/'TRACE_LOCK.json').read_bytes()).items():
    assert sha((HERE/path).read_bytes())==h
SPEC=json.loads((HERE/'COLUMNS.json').read_bytes())
N=18
ROLES=7
R=np.asarray(SPEC['columns'],dtype=np.int64).T
assert R.shape==(N,ROLES)
def support(matrix):return np.asarray(matrix!=0,dtype=float)
def direct(matrix):
    # Compare every selected integer score upon a unit change.
    start=np.zeros(N,dtype=np.int64)
    scores=np.vstack([(start+np.eye(N,dtype=np.int64)[i])@matrix-start@matrix for i in range(N)])
    out=np.any((scores[:,None,:]!=0)&(CODES[None,:,:]>0),axis=2)
    masks=(support(matrix).astype(int)@(1<<np.arange(ROLES)))
    assert np.array_equal(out,(masks[:,None]&np.arange(M))!=0)
    return out
def layout(d,L,fp=np.float32):
    k=N*ROLES
    D=np.zeros((k,27),dtype=fp)
    D[np.arange(k),np.arange(k)//ROLES]=.8*math.sqrt(1/d+1e-6)
    H=np.zeros_like(D)
    H[np.arange(k),20+np.arange(k)%ROLES]=math.log(C)*math.sqrt(7/d+1e-6)
    bias=np.zeros(k,dtype=fp)
    t=np.full(k,math.log(.30/.65),dtype=fp)
    return D,H,bias,t,fp(1/math.sqrt(L))
def axes(d,L,fp=np.float32):
    base,g,s=physical(layout(d,L,fp),d,*events(N),fp)
    B=base[:,::ROLES]
    Q=g[:,:ROLES]
    assert np.array_equal(base,np.repeat(B,ROLES,axis=1)) and np.array_equal(g,np.tile(Q,(1,N)))
    return B,Q,s
def inverse(d,L):
    a,b=restrict(axes(d,L,np.float64)[0])
    return math.sqrt(L)*(np.eye(N)-b/(a+(N-1)*b))/(a-b)
def zscore(uvw,W):
    U,V,s=uvw
    H=np.repeat(U,ROLES,axis=1)[:,None,:]*np.tile(V,(1,N))[None,:,:]
    return s*(H@W.ravel())-.5
def check_update(W,A,role,support_vector):
    if not 0<=role<ROLES or support_vector.shape!=(N,) or not np.isin(support_vector,[0,1]).all():
        raise ValueError('invalid role or support')
    old=W[:,role].copy()
    W[:,role]=A@support_vector
    return role,old
class CacheAudit:
    def __init__(self,d,L):
        if [d,L] not in [t[:2] for t in CFG['tiers']]:
            raise ValueError('profile')
        self.d,self.L=d,L
        self.A=inverse(d,L)
        self.W=(self.A@support(R)).astype('<f4')
    def affected(self,feature,roles):
        i=SPEC['features'].index(feature)
        ids={SPEC['roles'].index(r) for r in roles}
        x=np.zeros((1,32))
        x[0,i]=1
        y=np.zeros_like(x)
        y[0,20:27]=[1 if j in ids else -1 for j in range(ROLES)]
        b,g,s=physical(layout(self.d,self.L),self.d,x,y)
        return bool(s*((b[0]*g[0])@self.W.ravel())>.5)
def study(d,L):
    c=CacheAudit(d,L)
    W,A=c.W,c.A
    fs=axes(d,L)
    U,V,s=fs
    truth=direct(R)
    logit=zscore(fs,W)
    base=W.tobytes()
    assert np.array_equal(logit>0,truth)
    decoded=(s*(U@W)>.5).astype(float)
    assert np.array_equal(decoded,support(R))
    assert c.affected('button',['point']) and not c.affected('button',['focus','mother'])
    assert not c.affected('link',[])
    y=np.where(truth,1,-1)
    ref64=zscore(axes(d,L,np.float64),A@support(R))
    assert np.array_equal(ref64>0,truth)
    margin=float((logit*y).min())
    changed=[]
    for i in range(N):
        for j in range(ROLES):
            updated=R.copy()
            updated[i,j]=1 if updated[i,j]==0 else 0
            goal=direct(updated)
            current=(s*(U@W[:,j])>.5).astype(float)
            current[i]=1-current[i]
            patch=check_update(W,A,j,current)
            assert int(np.sum(W[:,j]!=patch[1]))==N
            z=zscore(fs,W)
            assert np.array_equal(z>0,goal)
            margin=min(margin,float((z*np.where(goal,1,-1)).min()))
            changed.append(int((goal!=truth).sum()))
            revert(W,patch)
            assert W.tobytes()==base
    # Independently bound all binary dependency patterns, using measured axes.
    # Kept separate from the trial-by-trial results.
    H=s*(U.astype(float)@A)
    e=float(np.max(np.sum(abs(H-np.eye(N)),axis=1)))+1e-10
    gr=float(abs(V-np.where(CODES>0,128/129,1/129)).max())+1e-10
    norm=lambda x:float(np.abs(x.astype(float)).sum(axis=1).max())
    u=2**-24
    source=ROLES*e+ROLES*(1+e)*gr
    eta=300*u/(1-300*u)
    rounding=(float(s)*norm(U)*norm(A)*norm(V)+1)*eta+1e-7
    lower=.5-ROLES/129-source-rounding
    assert lower>0
    return dict(k=N*ROLES,queries=int(truth.size),invalidate=int(truth.sum()),safe=int((~truth).sum()),
        initial_correct=int(((logit>0)==truth).sum()),flips=len(changed),
        affected_min=min(changed),affected_max=max(changed),verified_counterfactuals=len(changed)*truth.size,
        one_column_changed=N,restored=True,max_f64_gap=float(abs(logit-ref64).max()),minimum_margin=margin,
        conditioned_margin_estimate=lower,variable_count=W.size,
        nonzero=25+3*W.size+int(np.count_nonzero(W))+2,
        data_digest=sha(base),min_code_bits=126,distinct_support_rows=len(np.unique(R!=0,axis=0)))
def run():
    # Two coordinate deltas can cancel for the point score.
    x=SPEC['features'].index
    j=SPEC['roles'].index('point')
    a,b=x('button'),x('tab')
    assert R[a,j]!=0 and R[b,j]!=0 and R[a,j]-R[b,j]==0
    return dict(lock=sha((HERE/'TRACE_LOCK.json').read_bytes()),
                multi_change_point_score_delta=int(R[a,j]-R[b,j]),
                tiers={str(d):study(d,L) for d,L,_ in CFG['tiers']})
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
