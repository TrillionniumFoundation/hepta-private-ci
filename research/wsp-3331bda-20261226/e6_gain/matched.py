"""Verify returned training weights, including failures, using the original Actor."""
from replay import *
from train import extract
def artifact(f,root,s):
    a=json.loads((s/'direct.json').read_bytes())
    b=json.loads((s/'gradient.json').read_bytes())
    assert a['digests']['linear']==b['input']
    assert sha(Path('train.py').read_bytes())==a['source']
    assert sha(Path('solve_bp.py').read_bytes())==b['source']
    assert sha(Path('TRANSFER.zh.md').read_bytes())==a['protocol']
    def read(k,v):
        with np.load(io.BytesIO(bind(s/(k+'.npz'),v)),allow_pickle=False) as data:return dict(data)
    table=read('linear',b['input'])
    assert all(np.array_equal(v,table[k]) for k,v in extract(f,root).items())
    models=dict(E6=f.parent,Q46=f.q,B17=f.b)
    co=copy.deepcopy(f.q)
    co['network']['w2'][3]=f.b['network']['w2'][3].copy()
    co['network']['b2'][3]=f.b['network']['b2'][3]
    assert sha(pack(co))==f.e.COMBO_CANONICAL
    models['sum']=co
    with np.load(root/'sol.npz',allow_pickle=False) as data:
        sparse=data['w']
    models['sparse']=propose(f,sparse,f.b)
    assert sha(pack(models['sparse']))=='c5692743cf2f4aec3ff06cb999ef8f83f3475c093760d17e5248d8e2cdfa398b'
    params={**read('direct',a['digests']['direct']),**read('gradient',b['payload'])}
    diagnostics={}
    A=table['A']
    r=table['rhs']
    assert len(params)==8 and set(params)==set(a['methods'])|set(b['methods'])
    for key,v in params.items():
        assert v.shape==(147,) and np.isfinite(v).all()
        left=key.endswith('50')
        assert left or key.endswith('147')
        if left:assert not np.any(np.delete(v,table['S']))
        c=propose(f,v,f.b)
        actual=np.array([[float(h-x) for h,x in zip(a,b,strict=True)]
                         for a,b in zip(head(c)[:3],f.W[:3],strict=True)]).ravel()
        miss=r-A@actual
        models[key]=c
        diagnostics[key]=dict(norm=float(np.linalg.norm(actual)),within=f.e.norm2(f.parent,c)<=1,
                max_violation=float(miss.max()),large_violations=int(sum(miss>1.e-9)),
                negative_real_gaps=int(sum(miss>2**-22)),half_norm_sq=float(.5*actual@actual),
                distance_direct=float(np.linalg.norm(actual-params['direct50' if left else 'direct147'])))
    return models,diagnostics
def main(base,root,s):
    f=Frozen(base)
    w=WorldBank(f)
    models,diagnostics=artifact(f,root,s)
    ans=run(w,models)
    assert ans['sparse']['differs_goal']==0
    groups={k:sha(pack(o)) for k,o in models.items()}
    output=dict(arms=ans,numerics=diagnostics,digests=groups,unique=len(set(groups.values())),
       inputs={k:sha((s/(k+'.json')).read_bytes()) for k in ('direct','gradient')},
       protocol=sha(Path('TRANSFER.zh.md').read_bytes()),code=sha(Path(__file__).read_bytes()),adopted=False)
    print(dump(s/'train.json',output))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
