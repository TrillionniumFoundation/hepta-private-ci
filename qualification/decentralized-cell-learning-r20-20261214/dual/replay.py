"""Reconstruct from a single archived 15-row payload; no fitting or training labels."""
from core import *
from packed import UNIT,decide
from intent import device, GOALS, SETS, inject, compiler, run
from deploy import build
from lower import exhaustive
import base64

def restore(root,arm,payload):
    t=Tiny(root,arm)
    raw=base64.b64decode(payload['changed_rows'],validate=True)
    assert len(raw)==15*32*4
    start=t.offset+t.table['transformer.wte.weight']['data_offsets'][0]+32*4*int(ALL[0])
    updated=t.raw[:start]+raw+t.raw[start+len(raw):]
    assert sha(updated)==payload['sha256']
    model=Tiny(root,arm,updated)
    assert model.check()==41760
    assert np.array_equal(np.delete(t.embedding,ALL,0),np.delete(model.embedding,ALL,0))
    updated=model.embedding[ALL]
    assert positive_check(np.delete(t.embedding,ALL,0),updated)==payload['proof']
    a=axes(model.encode(np.vstack([np.zeros(21,int),np.eye(21,dtype=int)])))
    q=np.linalg.qr(a.T,mode='complete')[0]
    rel=(updated[:-1]-updated[-1]).T/payload['alpha']
    op=np.rint(2*q[:,:22].T@rel).astype(np.int64)
    recovered=np.rint(q[:,22:].T@rel*UNIT/payload['factor']).astype(np.int64)
    assert not recovered[:,-2:].any()
    words=np.vstack([recovered[:,3*i:3*i+3] for i in range(4)])
    _,source=build(op)
    assert sha(source)==payload['device_program']
    return op,words,source

def replay(root,tau,hepta,name='packed'):
    archive=json.loads((D/(name+'.json')).read_bytes())
    cols=archive['columns']
    paths=[]
    for arm in ('parent','candidate'):
        op,words,source=restore(root,arm,archive['trials'][arm+'_model'])
        paths.append((op,words,source))
    assert all(np.array_equal(v,w) for v,w in zip(*paths))
    result={'rows_sha256':sha(words.astype('<i8').tobytes()),'device_sha256':sha(op.astype('<i8').tobytes())}
    s=Suite(tau)
    text,i,j,labels=panel(s)
    selected=np.flatnonzero(i>=74)
    q=np.stack([encode(text[index]) for index in selected])
    pred=decide(q[:,cols]@words)
    table=read('intent/evidence/table.json')
    with tempfile.TemporaryDirectory() as name:
        folder=Path(name)
        fn,result['machine']=compiler(hepta,folder)(folder/'two.so',source)
        profile,_=build(op)
        result['cube']=exhaustive(fn,profile)
        assert not result['cube']['differences']
        for k,name in enumerate(('original','joint')):
            stats=Counter()
            for v,index in zip(pred,selected):
                key=s.groups['test'][i[index]-74]
                goal=GOALS[labels[index]]
                w=inject(s,key,SETS[goal[0]] if k else ())
                seq,reads=device(w,GOALS[v],fn)
                ok=int(s.score(w,key))
                extra=len(set(seq)-set(run.reference(s,key)))
                row=[ok,int(ok and not extra),len(seq),extra,reads]
                assert row==table[i[index]-74][k][v]
                stats.update(dict(zip(('success','clean','writes','extra','reads'),row)))
            assert stats==archive['controls']['selected40'][name]
            result[name]=stats
    return result

if __name__=='__main__':
    print(json.dumps(replay(*sys.argv[1:]),sort_keys=True,indent=2))
