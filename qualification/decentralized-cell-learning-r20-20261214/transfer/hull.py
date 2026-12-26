"""Exact barycentric verification of reloaded fp32 embeddings, with numerical controls."""
from offset import *
from sympy.polys.matrices import DomainMatrix
from sympy import Matrix

def integer(x,scale):
    z=np.array([[int(v*scale) for v in row] for row in x],dtype=object)
    assert np.array_equal(z.astype(float)/float(scale),x)
    return z

def positive_check(keep,rows):
    # A common exact binary scale. Reconstruct all 15 stored rows
    # as strictly positive combinations using only integer arithmetic.
    scale=max(float(v).as_integer_ratio()[1] for v in np.vstack([keep,rows]).ravel())
    a,w=integer(keep,scale),integer(rows,scale)
    n=len(a)
    x=n*a-a.sum(0)
    d=n*w-a.sum(0)
    gram=x.T@x
    u,den=DomainMatrix.from_Matrix(Matrix(gram.tolist())).inv_den()
    den=int(den)
    assert den
    u=np.array(u.to_Matrix().tolist(),dtype=object)
    u=np.vectorize(int,otypes=[object])(u)
    if den<0:u,den=-u,-den
    assert (gram@u==np.eye(32,dtype=object)*den).all()
    num=den+n*((d@u)@x.T)
    denom=n*den
    assert (num.sum(1)==denom).all()
    assert (num@a==denom*w).all()
    assert (num>0).all()
    return dict(minimum=float(int(num.min())/denom),scale=int(scale),
                rank=32,checked=int(num.size),equalities=15*32+15)

def install(t,directions):
    keep=np.delete(t.embedding,ALL,0)
    mu=keep.mean(0)
    r=directions@np.linalg.pinv(keep-mu)
    alpha=.8/(len(keep)*np.max(abs(r)))
    rows=mu+alpha*np.vstack([directions,np.zeros(32)])
    pos=t.offset+t.table['transformer.wte.weight']['data_offsets'][0]+32*4*int(ALL[0])
    b=rows.astype('<f4').tobytes()
    raw=t.raw[:pos]+b+t.raw[pos+len(b):]
    return raw,alpha

def distribution(t,post):
    h=t.old()
    def soft(a):
        w=np.exp(a-a.max(1,keepdims=True))
        return w/w.sum(1,keepdims=True)
    delta=abs(soft(h@t.embedding.T)-soft(h@post.embedding.T))
    orig=t.embedding[ALL]
    changed=post.embedding[ALL]
    return dict(max_old_total_variation=float((delta.sum(1)/2).max()),
                write_l2=float(np.linalg.norm(changed-orig)),
                changed_scalars=int((changed!=orig).sum()))

def control(H,t,truth,alpha):
    # Every input of the binary cube, two evaluation orders. Keep
    # independent margin bounds on the exact affine map after storage.
    raw=t.embedding[ALL]
    rel=(raw[:-1]-raw[-1]).T/alpha
    residual=H@rel-truth
    bound=np.abs(np.stack([residual[-1]+np.minimum(0,residual[:-1]).sum(0),
                          residual[-1]+np.maximum(0,residual[:-1]).sum(0)])).max()
    totals=Counter()
    for start in range(0,1<<21,32768):
        x=np.arange(start,start+32768,dtype=np.int64)
        z=np.column_stack([((x[:,None]>>np.arange(21))&1),np.ones(len(x))]).astype('f')
        goal=z@truth.astype('f')>0
        h=z@H.astype('f')
        # Nominal readout, subtract two logits, or precompute differences.
        logits=h@raw.astype('f').T
        for label,out in [('absolute',logits[:,:-1]),('post',logits[:,:-1]-logits[:,[-1]]),
                          ('pre',h@(raw[:-1].astype('f')-raw[-1].astype('f')).T),
                          ('folded',z@(H@rel).astype('f'))]:
            mismatch=(out>0)!=goal
            totals[label+'_actions']+=int(mismatch.sum())
            totals[label+'_states']+=int(mismatch.any(1).sum())
    return dict(bound=float(bound),states=1<<21,comparisons=totals)

def bench(a):
    truth=np.array(json.loads((D.parent/'telecom/evidence/consensus.json').read_bytes())['full'])/2
    demo=np.vstack([np.zeros(21,int),np.eye(21,dtype=int)])
    out={}
    for arm in ('parent','candidate'):
        t=Tiny(a.root,arm)
        basis=axes(t.encode(demo))
        orthogonal=np.linalg.qr(basis.T,mode='reduced')[0]
        for method in ('basis','train205','white','random'):
            k=arm+'_'+method
            if method=='white':
                h=orthogonal.T
                direction=(orthogonal@truth).T
            else:
                raw=(a.path/(k+'.safetensors')).read_bytes()
                assert sha(raw)==json.loads((D/'results.json').read_bytes())['transfers'][k]['checkpoint_sha256']
                direction=Tiny(a.root,arm,raw).embedding[IDS]
                h=basis if method!='random' else axes(np.random.default_rng(301).normal(size=(22,32)))
            raw,alpha=install(t,direction)
            t2=Tiny(a.root,arm,raw)
            kept=np.delete(t.embedding,ALL,0)
            assert np.array_equal(kept,np.delete(t2.embedding,ALL,0))
            record=dict(alpha=float(alpha),sha256=sha(raw),
                exact=positive_check(kept,t2.embedding[ALL]),
                drift=old_tests(t,t2),distribution=distribution(t,t2))
            if method!='train205':
                record['cube']=control(h,t2,truth,alpha)
            if a.emit:
                a.emit.mkdir(parents=True,exist_ok=True)
                with (a.emit/(k+'.safetensors')).open('xb') as f:f.write(raw)
            print(k,record['exact']['minimum'],record.get('cube'),flush=True)
            out[k]=record
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('path',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--emit',type=Path)
    a=p.parse_args()
    a.out.write_text(json.dumps(bench(a),indent=2,sort_keys=True)+'\n')
