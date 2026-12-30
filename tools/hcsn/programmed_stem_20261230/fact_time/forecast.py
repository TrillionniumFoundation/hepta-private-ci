"""No original, alias, reference chain, question IDs, group assignments or per-query writes."""
from pathlib import Path
import sys,json,tempfile,itertools
from collections import Counter
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'fact_decision'),str(D.parent/'fact_world')]
from features import Basis
from worlds import Native,Segment,Weights,Blind,Filter,Dictionary,manual,pack,sha,put,temporal
from scope import supplements,Cell
def expand():
    yield from manual()
    yield from supplements()
    for filename in ['places.txt','relations.txt']:
        for row in (D/filename).read_text().splitlines():
            if not row:continue
            r,x,entries=(['17'] if filename=='places.txt' else [])+row.split('|')
            assert r.isdecimal() and x
            for s in entries.split(';'):
                assert s and s.strip()==s
                yield s,'P'+r,x
def serve(groups,queries,prior,k,op,seg):
    basis=Basis(groups,prior=prior)
    lex=basis.lex
    edges=sorted({e for g in groups for e in g})
    cell=Weights(lex,groups,op,seg,prior=prior)
    model=Blind(lex,cell,k)
    parent=Cell(basis.parent,op)
    snapshot=parent.snapshot()
    parent_reader=Filter(lex,parent,k)
    author=parent.fork()
    requests,skip=lex.encode(edges)
    receipt,changed=author.patch(requests)
    pooled=Filter(lex,author,k)
    policy=[]
    shadow=[]
    for q in queries:
        p,d=model.respond(q)
        a=basis.encode(q,p,d)
        record=dict(bound=p['agree'],field=p['field'],flat=p['flat'],
            prior=parent_reader.read(q)[0]['agree'],merged=pooled.read(q)[0]['agree'],
            path=d['winner'])
        policy.append(a)
        shadow.append(record)
    meta=dict(prior_triples=len(prior),unique=len(set(prior)),parent=sha(snapshot),
        prior_rows=len(basis.parent),parent_conflicts=parent.clashes,lex=lex.digest,entities=len(lex.ids),
        dropped=skip,writes=len(requests),changed=changed,pool=sha(author.snapshot()),
        pool_conflicts=author.clashes,world=cell.info(),nonempty=sum(a is not None for a in policy))
    author.undo(receipt)
    assert snapshot==author.snapshot()==parent.snapshot()
    return policy,shadow,meta
def run(deps,src,dst):
    groups=[tuple(map(tuple,g)) for g in json.loads((src/'batch.json').read_bytes())]
    queries=json.loads((src/'questions.json').read_bytes())
    assert groups and queries and all(isinstance(q,str) for q in queries)
    dst.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        op=Native(deps,Path(t))
        seg=Segment(deps,Path(t))
        assert seg.identity==json.loads((D.parent/'fact_world'/'NATIVE.json').read_bytes())['identity']
        k=temporal()
        report=dict(questions=sha(pack(queries)),requests=sha(pack(groups)),count=len(queries),parts={})
        for tag,prior in [('empty',[]),('basic',list(manual())),('wide',list(expand()))]:
            x,y,z=serve(groups,queries,prior,k,op,seg)
            for name,data in [('events',x),('answers',y)]:
                b=pack(data)+b'\n'
                z[name]=sha(b)
                put(dst/(tag+'_'+name+'.json'),b)
            report['parts'][tag]=z
        report.update(native=op.calls,seg=seg.count,words=seg.words)
        print(pack(report).decode())
        put(dst/'PROPOSALS.json',pack(report)+b'\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*[Path(z).resolve() for z in sys.argv[1:]])
