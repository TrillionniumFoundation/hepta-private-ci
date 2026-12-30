"""Decode from archived rows, recompute full test predictions and execute the two modes."""
from write import *
from intent import device, GOALS, SETS, inject, compiler, run, panel as public_panel, encode, Suite
from lower import exhaustive
from core import read

def replay(root,tau,hepta):
    data=json.loads((D/'write.json').read_bytes())
    results=json.loads((D/'codes.json').read_bytes())['results']
    bank=[]
    for arm in ('parent','candidate'):
        t=Tiny(root,arm)
        p=data[arm+'_task']
        v=base64.b64decode(p['block'],validate=True)
        z=Tiny(root,arm,patch(t,v))
        assert sha(z.raw)==p['sha256']
        payload,head,err=extract(z)
        w=decode(payload)
        assert sha(w.astype('<i8').tobytes())==results['task']['sha']
        bank.append((payload,head,w))
    assert all(np.array_equal(l,r) for l,r in zip(*bank))
    world=Suite(tau)
    text,i,j,y=public_panel(world)
    test=np.flatnonzero(i>=74)
    inputs=np.stack([encode(text[k]) for k in test])
    fields=decide(inputs@w)
    report={}
    profile,src=build(head)
    with TemporaryDirectory() as folder:
        folder=Path(folder)
        fn,report['machine']=compiler(hepta,folder)(folder/'cap.so',src)
        report['cube']=exhaustive(fn,profile)
        assert not report['cube']['differences']
        reference=read('intent/evidence/table.json')
        for k,name in enumerate(('original','joint')):
            totals=np.zeros(5,dtype=np.int64)
            for a,b in zip(test,fields,strict=True):
                key=world.groups['test'][i[a]-74]
                init=inject(world,key,SETS[GOALS[y[a]][0]] if k else ())
                seq,n=device(init,GOALS[b],fn)
                ok=int(world.score(init,key))
                extra=len(set(seq)-set(run.reference(world,key)))
                row=[ok,int(ok and not extra),len(seq),extra,n]
                assert row==reference[i[a]-74][k][b]
                totals+=row
            r=dict(zip(('success','clean','writes','extra','reads'),map(int,totals)))
            assert r==results['task'][name]
            report[name]=r
    return report
if __name__=='__main__':
    print(json.dumps(replay(*sys.argv[1:]),sort_keys=True,indent=2))
