"""Recover fixed causal attention and verify the XOR recurrence on bounded prompts."""
import copy
from itertools import product
from scipy.sparse import csr_matrix
from snapshot import HERE, VERIFIED, json, up, arrays, np, sha256, sources

MODEL=up.load('parity')
BASE=arrays('parity')
SEED=76352031
MAX=4095


def check_connections():
    # Projection onto logits and addresses uses no stochastic step.
    w=BASE
    assert np.array_equal(np.flatnonzero(w['L0.Wq'].any(1)),[0,4])
    assert np.array_equal(np.flatnonzero(w['L0.Wk'].any(1)),[4,5])
    assert np.array_equal(np.flatnonzero(w['L0.W2'].any(0)),[2,3])
    assert np.array_equal(np.flatnonzero(w['L0.Wo'].any(0)),[3])
    assert not w['L0.b2'].any() and not w['emb.pos'][:,:4].any()
    assert np.array_equal(w['emb.tok'][:,1],[0,1,0])
    assert np.array_equal(w['emb.tok'][:,0],[1,1,1])
    M=w['L0.Wv'] @ w['L0.Wo']
    assert M[2,3]==1 and np.count_nonzero(M)==1
    grid=np.arange(4096)
    assert np.array_equal(w['emb.pos'][:,4:],np.column_stack([grid,grid**2]))
    for old,x,y in product((0.,1.),(0.,1.),(0.,.125,.25,.5,.75,.875,1.)):
        h=np.array([1,x,old,y,0.,0.])
        out=h+np.maximum(h@w['L0.W1']+w['L0.b1'],0)@w['L0.W2']
        assert out[2]==xor_gate(x,y) and out[3]==0
        logits=out@w['out.W']+w['out.b']
        assert np.array_equal(logits,[0.,2*out[2]-1])


def xor_gate(bit, message):
    x=2*(bit+message)
    return np.maximum(x-.5,0)-np.maximum(x-1.5,0)-np.maximum(x-2.5,0)+np.maximum(x-3.5,0)


def projected(n,dtype,center,power):
    h=BASE['emb.pos'][:n+1].astype(dtype)
    h[:,0]=1
    if center:
        h[:,4]-=2048
        h[:,5]=h[:,4]**2
    Wq=BASE['L0.Wq'].astype(dtype)
    if power:
        Wq[4,0]=128
        Wq[0,:]=[-128,-64]
    q=h@Wq
    k=h@BASE['L0.Wk'].astype(dtype)
    return q,k


def operator(n,dtype,center=False,power=False):
    q,k=projected(n,dtype,center,power)
    first=None
    margin,leak=np.inf,0.
    bad=tie=wrong=0
    rows=[]
    for start in range(0,n+1,128):
        i=np.arange(start,min(n+1,start+128))
        a=np.arange(len(i))
        target=np.maximum(i-1,0)
        scores=(q[i]@k.T)/dtype(2**.5)
        scores[np.arange(n+1)[None,:]>i[:,None]]=-np.inf
        with np.errstate(under='ignore'):
            prob=np.exp(scores-scores.max(axis=1,keepdims=True))
            prob/=prob.sum(axis=1,keepdims=True)
        assert np.isfinite(prob).all() and prob.dtype==dtype
        rows.append(csr_matrix(prob))
        hit=scores[a,target]
        scores[a,target]=-np.inf
        gap=hit-scores.max(axis=1)
        bad+=int(np.sum(gap<=0))
        wrong+=int(np.sum(gap<0))
        tie+=int(np.sum(gap==0))
        margin=min(margin,float(gap.min()))
        if first is None and np.any(gap<=0):
            first=int(i[gap<=0][0])
        prob[a,target]=0.
        leak=max(leak,float(prob.sum(1).max()))
    from scipy.sparse import vstack
    matrix=vstack(rows,format='csr')
    assert matrix.shape==(n+1,n+1)
    return matrix,dict(nonpositive=bad, wrong=wrong, ties=tie, min_gap=margin,
                       first_bad=first, max_other_mass=leak, stored=matrix.nnz)


def evolve(op,bits):
    # All nonzero IEEE probabilities are kept. ReLU and residual cancellation
    # are algebraically combined. Finite-precision summation order may differ.
    n,batch=bits.shape
    x=np.zeros((n+1,batch),dtype=op.dtype)
    signal=np.vstack([np.zeros((1,batch)),bits]).astype(op.dtype)
    parity=np.bitwise_xor.accumulate(signal.astype('u1'),axis=0)
    first_fix=[None]*batch
    last_stop=[None]*batch
    last_value=[None]*batch
    sentinel=None
    max_err=0.
    for t in range(1,n+1):
        y=xor_gate(signal,op@x)
        stable=np.all(y==x,axis=0)
        for j in range(batch):
            if first_fix[j] is None and stable[j]:
                first_fix[j]=t
            if last_stop[j] is None and t>1 and y[-1,j]==x[-1,j]:
                last_stop[j]=t
                last_value[j]=int(y[-1,j]>.5)
        if t==n-1:
            sentinel=(y[-1]>.5).astype(int).tolist()
        if t in (1,n) or t%127==0:
            reference=parity.copy()
            reference[t:] ^= parity[:-t]
            max_err=max(max_err,float(abs(y-reference).max()))
        x=y
    labels=parity[-1].tolist()
    decoded=(x[-1]>.5).astype(int).tolist()
    return dict(reference=labels,decoded=decoded,minus_one=sentinel,first_fixed=first_fix,
                correct=sum(a==b for a,b in zip(labels,decoded)),last_stop=last_stop,
                last_value=last_value,max_sampled_error=max_err)


def mutate(key,row,col):
    net=copy.deepcopy(MODEL)
    a=BASE[key].copy()
    assert a[row,col]!=0
    a[row,col]=0
    idx=np.flatnonzero(a)
    net['layers'][0][key.split('.')[1]]=up.Sparse(a.shape,idx,a.flat[idx])
    return net


def original(bits,mutants=True):
    text=''.join(map(str,bits))
    toks=up.prompt('parity',MODEL['cfg']['io'],text)
    ref=sum(bits)%2
    assert int(up.truth('parity',toks,MODEL['cfg']['io']))==ref
    n=len(bits)
    correct={'full':up.generate(MODEL,toks)[0]}
    for label,r in [('half',n//2),('minus_one',n-1),('one',1)]:
        correct[label]=int(up.forward(MODEL,toks,0,r).argmax())
    if mutants:
        for label,net in [('no_offset',OFFSET),('no_xor_knee',KNEE)]:
            correct[label]=up.generate(net,toks)[0]
    return {k:int(v==ref) for k,v in correct.items()}


OFFSET=mutate('L0.Wq',0,0)
KNEE=mutate('L0.W2',2,2)


def study():
    check_connections()
    rng=np.random.default_rng(SEED)
    from collections import Counter
    groups={}
    for n in range(1,10):
        score=Counter()
        matrix,_=operator(n,np.float64)
        samples=np.array(list(product((0,1),repeat=n)),dtype='u1')
        for bits in samples.tolist():
            score.update(original(bits))
        sim=evolve(matrix,samples.T)
        assert sim['correct']==score['full']==len(samples)
        groups[n]=dict(n=len(samples),correct=dict(score))
    medium={}
    for n in (16,32,64,128,256,512):
        x=rng.integers(0,2,n,dtype='u1')
        code=original(x.tolist(),False)
        sim=evolve(operator(n,np.float64)[0],x[:,None])
        assert code['full']==sim['correct']==1
        medium[n]=dict(digest=sha256(x.tobytes()).hexdigest(),correct=code)
    e=np.zeros(MAX,dtype='u1')
    lead,tail=e.copy(),e.copy()
    lead[0],tail[-1]=1,1
    sequences=[e,1-e,np.arange(MAX,dtype='u2')%2,lead,tail,
               *(rng.integers(0,2,MAX,dtype='u1') for j in range(3))]
    matrix=np.array(sequences,dtype='u1').T
    long={}
    for label,dtype,cent,power in [('f64',np.float64,False,False),('f32',np.float32,False,False),
                                 ('center',np.float32,True,False),('scale',np.float32,False,True),
                                 ('both',np.float32,True,True)]:
        A,report=operator(MAX,dtype,cent,power)
        report.update(evolve(A,matrix))
        long[label]=report
    return dict(source=sources('parity.py'),verified=VERIFIED,seed=SEED,short=groups,medium=medium,
        max_bits=MAX,long_digest=sha256(matrix.tobytes()).hexdigest(),long=long)


if __name__=='__main__':
    print(json.dumps(study(),sort_keys=True,indent=2,allow_nan=False))
