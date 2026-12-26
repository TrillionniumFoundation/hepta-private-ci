"""Parallel XOR on the loaded tensors. One query constant becomes a round parameter."""
from snapshot import HERE, np, json, sources, sha256, up, VERIFIED
from itertools import product
from unittest.mock import patch
from scipy.sparse import csr_matrix, vstack
from four import edit
from parity import MODEL, BASE, MAX

SEED=9937271
assert sha256((HERE/'ROUND.md').read_bytes()).hexdigest()==(
    'bacc5fcf9d26d106de3891f269d694759a50a3e66216b81598a1b61388dfcd0d')


def parameters(offset,recurrent):
    p=edit('four')
    p['L0.Wq'][0,0]=-128*offset
    if recurrent:
        p['emb.tok'][1,2]=1
        p['L0.W1'][1,:4]=0
        p['L0.W1'][2,:4]=2
    layer={k[3:]:a for k,a in p.items() if k.startswith('L0.')}
    layer['heads']=MODEL['cfg']['layers'][0]
    return p,layer


def operator(offset):
    p,L=parameters(offset,True)
    h=p['emb.pos']+p['emb.tok'][0]
    q=h@L['Wq']
    k=h@L['Wk']
    z=np.arange(MAX+1)
    targets=np.maximum(0,z-offset)
    rows=[]
    min_gap=np.inf
    leak=0.
    pairs=0
    for start in range(0,len(z),128):
        i=z[start:start+128]
        prefix=z[:i[-1]+1]
        mask=prefix[None,:]>i[:,None]
        valid=~mask
        raw=q[i]@k[prefix].T
        expected=2*(i[:,None]-offset)*(prefix[None,:]-2048)-prefix[None,:]**2
        assert np.all(raw[valid]==64*expected[valid])
        pairs+=int(valid.sum())
        scores=raw/np.sqrt(np.float32(2))
        scores[mask]=-np.inf
        rows_ix=np.arange(len(i))
        best=scores[rows_ix,targets[i]]
        a=up.softmax(scores)
        r=csr_matrix(a)
        r.resize((len(i),MAX+1))
        rows.append(r)
        assert np.all(a[rows_ix,targets[i]]==1)
        a[rows_ix,targets[i]]=0
        leak=max(leak,float(a.sum(1).max()))
        scores[rows_ix,targets[i]]=-np.inf
        min_gap=min(min_gap,float((best-scores.max(axis=1)).min()))
    A=vstack(rows,format='csr')
    assert min_gap>=32 and leak<1e-10
    assert np.all(np.asarray(A.argmax(axis=1)).ravel()==targets)
    assert A.getnnz(axis=1).max()<=3
    # All 8 assignments to at most 3 nonzeros. Every row and every round.
    values=np.zeros((MAX+1,3),dtype='f4')
    ridx=np.repeat(z,np.diff(A.indptr))
    values[ridx,np.arange(A.nnz)-A.indptr[ridx]]=A.data
    for assignment in product((0,1),repeat=3):
        bits=np.array(assignment,dtype='f4')
        msg=(values*bits).sum(axis=1)
        val=bits[values.argmax(1)]
        for old in (0,1):
            x=h.copy()
            x[:,2]=old
            x[:,3]=msg
            out=x+np.maximum(x@L['W1']+L['b1'],0)@L['W2']
            assert np.array_equal(out[:,2],abs(old-val)) and not out[:,3].any()
    return (q,k,A),dict(distance=offset,min_gap=min_gap,max_leak=leak,pairs=pairs,nonzero=A.nnz)


def advance(h,offset,recurrent,cache):
    _,layer=parameters(offset,recurrent)
    if cache is None:
        return up.layer(layer,h,None,causal=True)
    want_q,want_k,A=cache[offset]
    def read(q,k,v,causal):
        n=len(q)
        assert causal and np.array_equal(q,want_q[:n]) and np.array_equal(k,want_k[:n])
        return A[:n,:n]@v
    with patch.object(up,'attend',read):
        out=up.layer(layer,h,None,causal=True)
    assert out.dtype==np.float32
    return out


def init(x,recurrent):
    p,_=parameters(1,recurrent)
    return p['emb.pos'][:len(x)+1]+p['emb.tok'][np.r_[2,x]]


def trace(x,cache,mode):
    n=len(x)
    full=(n-1).bit_length()
    count=full
    if mode=='short':
        count=max(0,full-1)
    if mode=='early':
        nz=np.flatnonzero(x)
        count=(n-int(nz[0])-1).bit_length() if nz.size else 0
    recurrent=mode!='shift_only'
    h=init(x,recurrent)
    truth=np.bitwise_xor.accumulate(np.r_[0,x])
    for t in range(count):
        offset=1 if mode=='fixed' else 1<<t
        h=advance(h,offset,recurrent,cache)
        if mode in ('full','early','short'):
            ref=truth.copy()
            width=1<<(t+1)
            ref[width:] ^= truth[:-width]
            assert np.array_equal(h[:,2],ref)
    logits=h@BASE['out.W']+BASE['out.b']
    correct=logits.argmax(axis=1)==truth
    if mode in ('full','early'):
        assert correct.all()
    return dict(rounds=count,last=int(correct[-1]),all_positions=int(correct.all()))


def trial():
    rng=np.random.default_rng(SEED)
    schedule=[1<<k for k in range((MAX-1).bit_length())]
    cache={}
    stats=[]
    for s in schedule:
        cache[s],item=operator(s)
        stats.append(item)
    matrix=rng.integers(0,2,(MAX,52),dtype='u1')
    matrix[:2047,32:48]=0
    matrix[:,48:]=0
    matrix[:,49]=1
    matrix[0,50]=matrix[-1,51]=1
    arms={}
    for name in ('full','early','short','fixed','shift_only'):
        group={}
        for label,a,b in [('random',0,32),('leading_zeros',32,48),('boundary',48,52)]:
            checked=[trace(x,cache,name) for x in matrix[:,a:b].T]
            group[label]={key:sum(r[key] for r in checked) for key in checked[0]}
            group[label]['n']=len(checked)
        arms[name]=group
    short=0
    for n in range(1,10):
        for x in product((0,1),repeat=n):
            data=np.array(x,dtype='u1')
            assert trace(data,None,'full')==trace(data,cache,'full')
            short+=1
    lengths=[]
    for n in sorted({2**k+adjust for k in range(4,13) for adjust in (-1,0,1) if 0<2**k+adjust<=MAX}):
        data=rng.integers(0,2,n,dtype='u1')
        a=trace(data,cache,'full')
        b=trace(data,cache,'early')
        if n<=257:
            assert trace(data,None,'full')==a and trace(data,None,'early')==b
        lengths.append(dict(n=n,dense_check=n<=257,full=a['rounds'],early=b['rounds']))
    p,_=parameters(1,True)
    changes=sum(int(np.count_nonzero(p[k]!=BASE[k].astype('f4'))) for k in p)
    assert changes==13 and len(schedule)==12
    return dict(seed=SEED,stats=stats,changes=changes,arms=arms,short_dense=short,lengths=lengths,
                inputs=sha256(matrix.tobytes()).hexdigest(),verified=VERIFIED,
                source=sources('parity.py','four.py','rounds.py','ROUND.md'))


if __name__=='__main__':
    print(json.dumps(trial(),indent=2,sort_keys=True,allow_nan=False))
