"""Additional check with the original residual layer and full position tensors."""
from unittest.mock import patch
from snapshot import HERE, up, VERIFIED, np, sources, json, sha256
from parity import SEED, MAX, BASE, MODEL, operator


def raw_layer(label, dtype, center, power, matrix):
    p={k:v.astype(dtype) for k,v in BASE.items()}
    if center:
        p['emb.pos'][:,4] -= 2048
        p['emb.pos'][:,5] = p['emb.pos'][:,4]**2
    if power:
        p['L0.Wq'][0,:]=(-128,-64)
        p['L0.Wq'][4,0]=128
    changed=sum(int(np.count_nonzero(p[k]!=BASE[k].astype(dtype))) for k in p)
    L={k:p['L0.'+k] for k in ('Wq','Wk','Wv','Wo','W1','b1','W2','b2')}
    L['heads']=MODEL['cfg']['layers'][0]
    A,report=operator(MAX,dtype,center,power)
    # Recompute all query and key words from the edited arrays. Only
    # attention scores are cached. V and the entire MLP are re-evaluated.
    expected=p['emb.pos']+p['emb.tok'][0]
    fixed_q=expected@L['Wq']
    fixed_k=expected@L['Wk']
    for j in range(0,len(fixed_q),128):
        z=np.arange(j,min(j+128,len(fixed_q)))
        score=(fixed_q[z]@fixed_k.T)/dtype(2**.5)
        score[np.arange(len(fixed_k))[None,:]>z[:,None]]=-np.inf
        assert np.array_equal(up.softmax(score),A[z,:].toarray())
    def cached(q,k,v,causal):
        assert causal and np.array_equal(q,fixed_q) and np.array_equal(k,fixed_k)
        return A@v
    decoded=[]
    with patch.object(up,'attend',cached):
        for bits in matrix.T:
            h=p['emb.pos']+p['emb.tok'][np.r_[2,bits]]
            for _ in range(MAX):
                h=up.layer(L,h,None,causal=True)
            assert h.dtype==dtype
            decoded.append(int((h[-1]@p['out.W']+p['out.b']).argmax()))
    return dict(changed=changed,decoded=decoded,correct=sum(
            int(x==np.bitwise_xor.reduce(bits)) for x,bits in zip(decoded,matrix.T)),
                operator=report)


def trial():
    old=json.loads((HERE/'parity.json').read_bytes())
    rng=np.random.default_rng(SEED)
    for n in sorted(map(int,old['medium'])):
        rng.integers(0,2,n,dtype='u1')
    bits=np.zeros((MAX,8),dtype='u1')
    bits[:,1]=1
    bits[1::2,2]=1
    bits[0,3]=bits[-1,4]=1
    for j in (5,6,7):
        bits[:,j]=rng.integers(0,2,MAX,dtype='u1')
    assert sha256(bits.tobytes()).hexdigest()==old['long_digest']
    out={}
    for label,dt,c,s in [('f64',np.float64,False,False),('f32',np.float32,False,False),
                         ('both',np.float32,True,True)]:
        r=raw_layer(label,dt,c,s,bits)
        r['compressed_disagree']=sum(a!=b for a,b in zip(r['decoded'],old['long'][label]['decoded']))
        out[label]=r
    return dict(source=sources('parity.py','parity.json','witness.py'),verified=VERIFIED,
                adapted_attention=True,result=out)


if __name__=='__main__':
    print(json.dumps(trial(),sort_keys=True,indent=2,allow_nan=False))
