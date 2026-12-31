"""Read back physical outputs, reconstruct commands and delay opening references to scoring."""
import sys,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'frames_transfer')]
from reader import Readout,DecimalRead,h
import domain as d
from verify import facts,control,arith,token_check
def predict(model,texts):
    cell=DecimalRead(model)
    parser=d.pf.old.Roles()
    cache={}
    result={}
    for source,items in texts.items():
        result[source]=[d.pf.execute(cell,cache,d.pf.f.shared(t,parser),model.decisions,'main') for t in items]
    return result
def judge(work):
    root=work/'confluence'
    p=Readout.open(root/'decoded.u8')
    ch=json.loads((D/'DESCENDANTS.json').read_bytes())['child']
    q=Readout((root/'child.u8').read_bytes(),ch)
    assert np.array_equal(p.previous,q.previous)
    paths,cert,views=d.inputs(work)
    groups=[predict(m,views) for m in [p,q]]
    prior=json.loads((D.parent/'frames_transfer/PRIMARY.json').read_bytes())['effects']
    effects={}
    for src in views:
        labels=d.reveal(src,paths[src])
        state=d.ag.state if src=='CO' else d.grade_new.state
        def classify(z):
            return np.array([{'Y':1,'X':-4,'-':0}[state(v[0],target)] for v,target in zip(z,labels,strict=True)])
        a,b=[v[src] for v in groups];before,after=map(classify,(a,b))
        w=h(d.pack(a));z=h(d.pack(b))
        assert w==cert[src]['arms']['main']['stream'] and d.score(after)==prior[src]['end']
        assert (after>=before).all()
        effects[src]=dict(parent=d.score(before),child=d.score(after),transitions=d.flows(before,after),
                          streams=[w,z],commands_changed=sum(u[2]!=v[2] for u,v in zip(a,b,strict=True)))
    other=json.loads((D/'CHECK.json').read_bytes())
    assert token_check(q)==other['language'] and arith(q)==other['numeric']
    assert control(q)=={**other['control'],'states':{int(k):v for k,v in other['control']['states'].items()}}
    updates={}
    for depth in range(4):
        n=0
        for alias in p.aliases:
            x=p.fact(alias,depth);y=q.fact(alias,depth)
            if x!=y:
                assert x is None and y['trace'][-2:]==[15,19]
                n+=1
        updates[depth]=n
    return dict(parent=p.digest,child=q.digest,effects=effects,facts=facts(q,1),
                new_fact_answers=updates,unchanged_controls=['control','language','numeric','previous'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(judge(Path(sys.argv[1])),sort_keys=True,indent=1))
