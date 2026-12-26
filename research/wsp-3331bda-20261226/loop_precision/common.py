"""Additional shared scale 36. Permit small residual mass with a certified gate margin."""
from execution import (Runner,roundto,DEFAULT,GOALS,I,R,C,SCALE,OFFSETS,SYMBOLS,Path,sys,
                       digest,HERE,np,json,csv_rows,score_store,inspect,base,patch,
                       verify,source,w_hash,MODES,Counter)
from certificate import closure,symbolic,local

PIN='de2e06c384f6c0d843e0dbe20f7d49615407ff230e1a8913fc11f3ffb8476396'
assert digest((HERE/'COMMON.md').read_bytes())==PIN


class Shared(Runner):
    def __init__(self,root,name):
        self.name=name
        self.spec=spec=MODES[name]
        self.dtype=d=spec.dtype
        w=self.w=patch(base(root),spec)
        gamma=512 if d=='bf16' else 64
        w['L0.Wq']*=np.float32(36/gamma)
        assert np.array_equal(w['L0.Wq'],roundto(w['L0.Wq'],d))
        self.init=roundto(w['emb.row'][R]+w['emb.col'][C],d)
        h=self.init+w['emb.char'][0]
        q=roundto(h@w['L0.Wq'],d)
        k=roundto(h@w['L0.Wk'],d)
        self.attention=[]
        counts=Counter()
        largest=tail=0.
        margins=[]
        for j,goal in enumerate(GOALS):
            bounds=slice(8*j,8*j+8)
            raw=q[:,bounds]@k[:,bounds].T
            largest=max(largest,float(np.max(abs(raw))))
            logits=score_store(raw,spec.score,d)
            a,info=inspect(logits,goal,d)
            self.attention.append(a)
            margins.append(info['min_margin'])
            counts.update(info['counts'])
            dense=a.toarray()
            assert np.all(dense[I,goal]==1)
            dense[I,goal]=0
            assert np.all(dense>=0)
            tail=max(tail,float(dense.sum(1,dtype=np.float64).max()))
        # Add headroom for 900 FP32 additions and tiny subnormals. Next float
        # provides an outward endpoint when converting from binary64.
        upper=np.nextafter(np.float32(tail*1.0001+1.e-30),np.float32(np.inf))
        bound=float(roundto(np.array([upper]),d)[0])
        self.report=dict(counts=dict(counts),min_margin=min(margins),raw_abs=largest,
                         non_target_mass=tail,rounded_zero_bound=bound,
                         weights=w_hash(w))
        self.valid=not counts['invalid']


def prove(network):
    closure(network.w)
    w=network.w['L0.W1']
    b=network.w['L0.b1']
    # Wall versus a phase and the four arrow bits are each mutually exclusive.
    assert not w[[0,1,2,3,5,6]].any()
    total=(abs(w[[4,7,8,9]]).max(0)+abs(w[10:14]).max(0)
           +abs(w[14])+abs(w[15:]).sum(0)+abs(b))
    impacted=(w[15:]!=0).any(0)&(b!=0)
    cells=(w[15:]!=0).any(0)&(b==0)
    assert set(np.flatnonzero(cells))==set(range(46,86))
    assert np.count_nonzero(w[:,cells],axis=0).max()==1
    assert np.max(abs(w[:,cells]))==1 and not w[:15,cells].any()
    assert np.all((abs(b[impacted])%1)==.5)
    coefficient=float(abs(w[15:,impacted]).sum(0).max())
    ops=int(np.max(np.count_nonzero(w[:,impacted],axis=0)))+1
    assert total.max()<31 and coefficient==8 and ops<=9
    report=network.report
    bound=report['rounded_zero_bound']
    half_gap=2.**(-13 if network.dtype=='fp16' else -10)
    error=bound*coefficient+ops*2.**-20
    assert error<half_gap
    assert report['raw_abs']<=65504
    counts=report['counts']
    assert counts['unique']==3600 and counts['pos_inf']==counts['neg_inf']==0
    return dict(half_gap=half_gap,preactivation_error=error,local_checks=local(network),
                operation_bound=ops,absolute_sum_bound=float(total.max()))


def run(root):
    modes=('b_gauge','b_gauge_raw','h_gauge','h_gauge_raw')
    models={name:Shared(root,name) for name in modes}
    result={name:dict(report=m.report,proof=prove(m)) for name,m in models.items()}
    # Inactive table slots above 30 can differ after low-precision rounding.
    def active(m):
        return {k:(v[:30] if k in ('emb.row','emb.col') else v) for k,v in m.w.items()}
    active_hash={w_hash(active(m)) for m in models.values()}
    assert len(active_hash)==1
    samples=csv_rows(root,'train')[36:40]
    generic,_=source(root)
    for k,m in models.items():
        loops=[]
        exact=0
        for q,label in samples:
            a,t,status=m.solve(q,symbolic)
            assert status=='ok' and all(verify(q,a,30)[0]) and all(generic.maze_check(q,a,30))
            exact+=int(a==label)
            loops.append(t)
        result[k]['exact']=exact
        result[k]['loops']=loops
    return dict(modes=result,shared_scale=36,active_model_sha256=active_hash.pop(),
                indices=list(range(36,40)),protocol=PIN,
                sources={k:digest((HERE/k).read_bytes()) for k in
                         ('execution.py','certificate.py','common.py')})


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else DEFAULT),
                     sort_keys=True,indent=2,allow_nan=False))
