"""Prediction never consumes a graph from the question, the true old object, or any case ID."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import *
from native import sys,json,tempfile,Path
import random, hashlib
def make_output(path,b):
    if path.exists():assert path.read_bytes()==b
    else:
        with path.open('xb') as s:s.write(b)
def atlas():
    lex=Dictionary(list(manual()))
    rows,bad=lex.encode(manual())
    assert not bad
    out=dict(node_count=len(lex.ids),lexicon=lex.digest,axis=['subject','relation','value'],
             nodes=lex.labels,COO=flattened(rows).tolist(),conflicts=sum(len(v)>1 for v in rows.values()),
             sha=sha(flattened(rows).tobytes()))
    return pack(out)+b'\n'
def run(deps,edges,questions,output):
    # The only two interface inputs are a bag of updates and a separate stream of questions.
    edges=sorted(set(edges))
    base=list(manual())
    lex=Dictionary(base+edges)
    rows,skipped=lex.encode(base)
    updates,dropped=lex.encode(edges)
    assert not skipped
    rng=random.Random(42)
    t=edges.copy()
    rng.shuffle(t)
    assert lex.encode(t)==(updates,dropped)
    k=temporal()
    assert all(k[n]==json.loads((D/'NATIVE.json').read_bytes())['temporal'][n] for n in ('fast','theta','both'))
    assert (D/'PRIOR.json').read_bytes()==atlas()
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(deps,Path(tmp))
        parent=Cell(rows,op)
        before=parent.snapshot()
        daughter=parent.fork()
        ticket,affected=daughter.patch(updates)
        assert daughter.snapshot()==flattened({**rows,**updates}).tobytes()
        assert parent.snapshot()==before
        count_shared=sum(v is daughter.weights[key] for key,v in parent.weights.items())
        assert count_shared==sum(k not in updates or updates[k]==v for k,v in rows.items())
        pure=Cell(updates,op)
        graphs={'combined':daughter,'request':pure,'prior':parent}
        stats={name:dict(rows=len(c.weights),edges=len(c.snapshot())//12,conflicts=c.clashes,
                         digest=sha(c.snapshot())) for name,c in graphs.items()}
        read={name:Reader(lex,c,k) for name,c in graphs.items()}
        out=[]
        for i,q in enumerate(questions):
            pred={}
            for group,r in read.items():
                v,anchors,paths=r.query(q,MODES if group=='combined' else ('field',))
                for m,data in v.items():pred[m if group=='combined' else group]=data
                pred[group+'_support']=(anchors,paths)
            out.append(pred)
            if (i+1)%1000==0:print(i+1,len(questions),op.calls,flush=True)
        written=daughter.snapshot()
        daughter.undo(ticket)
        assert daughter.snapshot()==parent.snapshot()==before
        try:daughter.undo(ticket)
        except ValueError:pass
        else:raise AssertionError('ticket reused')
        rollback=dict(parent=sha(before),restored=sha(daughter.snapshot()),reused_rejected=True)
        ticket,_=daughter.patch(updates)
        assert daughter.snapshot()==written
        daughter.undo(ticket)
        trace=pack(out)+b'\n'
        report=dict(queries=len(questions),inputs=sha(pack(questions)),raw_unique=len(edges),
                    writes=sha(pack(edges)),predictions=sha(trace),new_fields=affected,
                    reused_rows=count_shared,skipped=dropped,lex_size=len(lex.ids),lex=lex.digest,
                    graphs=stats,rollback=rollback,mods=MODES,native=op.meta,calls=op.calls,theta_calls=k['calls'])
        output.mkdir(exist_ok=True)
        for name,c in [('prior',before),('request',pure.snapshot()),('combined',written)]:
            make_output(output/(name+'.u32'),c)
        make_output(output/'lexicon.json',pack(lex.labels))
        make_output(output/'stream.json',trace)
        make_output(output/'seal.json',pack(report)+b'\n')
        return report
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    deps=Path(sys.argv[1]).resolve()
    output=Path(sys.argv[2])
    if len(sys.argv)==3:
        make_output(D/'PRIOR.json',atlas())
        facts=[('Alpha Foo','P27','France'),('Beta Star','P641','basketball'),
               ('Delta Foo','P27','Italy'),('Delta Foo','P27','Canada')]
        prompts=['What is the capital of the country whose citizenship Alpha Foo holds?',
            'What is the capital of the country where the sport of Beta Star originated?',
            'What is the capital of the country whose citizenship Delta Foo holds?',
            'What is the capital of the country in which Milan is located?',
            'What is the currency of the country in which Munich is located?',
            'What is the capital of the country whose citizenship Unknown Anything holds?']
        print(json.dumps(run(deps,facts,prompts,output),sort_keys=True))
        first=json.loads((output/'stream.json').read_bytes())
        print([p.get('field') for p in first])
        assert [p['field'][0] if p['field'] else None for p in first]==['Paris','Washington D.C.',None,'Rome','euro',None]
    else:
        edits=sorted(set(map(tuple,json.loads(Path(sys.argv[3]).read_bytes()))))
        questions=json.loads(Path(sys.argv[4]).read_bytes())
        print(json.dumps(run(deps,edits,questions,output),sort_keys=True))
