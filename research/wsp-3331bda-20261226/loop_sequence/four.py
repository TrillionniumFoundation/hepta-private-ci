"""Four scalar edits; unmodified positional table, verified via all causal address rows."""
from snapshot import np, json, sources, sha256, up, VERIFIED
from parity import BASE, MAX, evolve, MODEL
from scipy.sparse import csr_matrix, vstack
from unittest.mock import patch

SEED=506922017
LOCATIONS=(1,2,1024,1976,1977,2048,3072,4094)


def edit(label):
    p={k:w.astype('f4') for k,w in BASE.items()}
    if label in ('three','table','four'):
        p['L0.Wq'][0,:]=[-128,-64]
        p['L0.Wq'][4,0]=128
    if label in ('key','four'):
        p['L0.Wk'][0,0]=-2048
    if label=='table':
        p['emb.pos'][:,4]-=2048
        p['emb.pos'][:,5]=p['emb.pos'][:,4]**2
    return p


def inspect(label):
    p=edit(label)
    h=p['emb.pos']+p['emb.tok'][0]
    q=h@p['L0.Wq']
    k=h@p['L0.Wk']
    blocks=[]
    count=ties=0
    minimum=1e9
    leak=0.
    min_winner=1.
    z=np.arange(MAX+1)
    max_raw=0
    for u in range(0,MAX+1,128):
        i=z[u:u+128]
        t=np.maximum(i-1,0)
        mask=z[None,:]>i[:,None]
        raw=q[i]@k.T
        if label=='four':
            # Compare the entire live triangle with signed integer arithmetic.
            exact=2*(i[:,None]-1)*(z[None,:]-2048)-z[None,:]**2
            assert np.all(raw[~mask]==64*exact[~mask])
            max_raw=max(max_raw,int(abs(exact[~mask]).max()))
        scores=raw/np.sqrt(np.float32(2))
        scores[mask]=-np.inf
        a=up.softmax(scores)
        blocks.append(csr_matrix(a))
        row=np.arange(len(i))
        min_winner=min(min_winner,float(a[row,t].min()))
        a[row,t]=0
        leak=max(leak,float(a.sum(1).max()))
        target=scores[row,t]
        scores[row,t]=-np.inf
        gap=target-scores.max(axis=-1)
        count+=int(np.sum(gap<0))
        ties+=int(np.sum(gap==0))
        minimum=min(minimum,float(gap.min()))
    A=vstack(blocks,format='csr')
    changes=sum(np.count_nonzero(v!=BASE[name].astype('f4')) for name,v in p.items())
    details=dict(changes=int(changes), wrong=count,ties=ties,min_gap=minimum, max_leak=leak,
                 min_target_weight=min_winner,integer_limit_checked=max_raw if label=='four' else None)
    return p,q,k,A,details


def official_layer(p,q,k,A,bits):
    # Preserve the generic MLP, skip connections, projections and causal flags.
    L={name:p['L0.'+name] for name in ('Wq','Wk','Wv','Wo','W1','W2','b1','b2')}
    L['heads']=MODEL['cfg']['layers'][0]
    def memo(actual_q,actual_k,v,causal):
        assert causal and np.array_equal(actual_q,q) and np.array_equal(actual_k,k)
        return A@v
    predictions=[]
    with patch.object(up,'attend',memo):
        for x in bits.T:
            h=p['emb.pos']+p['emb.tok'][np.r_[2,x]]
            for _ in range(MAX):
                h=up.layer(L,h,None,causal=True)
            assert h.dtype==np.float32 and np.array_equal(h[:,2],np.bitwise_xor.accumulate(np.r_[0,x]))
            predictions.append(int((h[-1]@p['out.W']+p['out.b']).argmax()))
    return predictions


def trial():
    rng=np.random.default_rng(SEED)
    raw=rng.integers(0,2,(MAX,24),dtype='u1')
    singles=np.zeros((MAX,8),dtype='u1')
    singles[np.array(LOCATIONS)-1,np.arange(8)]=1
    bits=np.column_stack([raw,singles])
    truth=np.bitwise_xor.reduce(bits,axis=0)
    arms={}
    for name in ('base','key','three','table','four'):
        p,q,k,A,info=inspect(name)
        output=evolve(A,bits)
        decoded=output['decoded']
        ok=(np.array(decoded)==truth)
        info.update(random=int(ok[:24].sum()),single=int(ok[24:].sum()),
                    first_errors=np.flatnonzero(~ok).tolist(),max_sampled_error=output['max_sampled_error'])
        if name=='four':
            assert info['changes']==4 and info['min_target_weight']==1.
            assert info['max_leak']<1e-10 and info['min_gap']>25
            pred=official_layer(p,q,k,A,bits)
            info.update(official_layers=int(np.sum(pred==truth)),disagreements=int(np.sum(np.array(pred)!=decoded)))
        arms[name]=info
    return dict(seed=SEED,locations=LOCATIONS,tests_digest=sha256(bits.tobytes()).hexdigest(),
                results=arms,source=sources('FOUR.md','four.py','parity.py'),verified=VERIFIED)


if __name__=='__main__':
    print(json.dumps(trial(),indent=2,sort_keys=True,allow_nan=False))
