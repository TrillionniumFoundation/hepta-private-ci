"""Direct sparse hypotheses on a sorted lexicon of public question terms."""
import sys,json,random,tempfile
from pathlib import Path
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'fact_time'),str(D)]
from forecast import Dictionary,expand,sha,pack,Basis,Weights,Filter,Blind,Native,Segment,Cell,temporal,put
from extract import vocab,key
NAMES='00c41a680e23ec0c58d562bbf9096ac28a2c4d0c4a4ab6491efd9b89730a7c4e'
def direct(q):
    names=vocab(q)
    assert len(names)==1792 and sha(pack(names))==NAMES
    base=list(expand())
    pos=set((key(x),r) for x,r,y in base)
    typed=[]
    for i in range(8):
        for line in (D/f'b{i:02}.txt').read_text().splitlines():
            r,y,indices=line.split('|')
            for n in map(int,indices.split()):
                assert 0<=n<len(names)
                typed.append((names[n],'P'+r,y))
    assert len(set(typed))==len(typed)==1652
    aux=[]
    for line in (D/'support.txt').read_text().splitlines():
        r,y,subjects=line.split('|')
        aux.extend((x,'P'+r,y) for x in subjects.split(';'))
    manual=sorted(set(t for t in typed+aux if (key(t[0]),t[1]) not in pos))
    prior=sorted(set(base))
    return prior,manual,names,dict(typed=len(typed),touched=len({x for x,r,y in typed}),
        typed_counts=Counter(r for x,r,y in typed),supplement=len(aux),filtered=len(typed)+len(aux)-len(manual))
def scrambled(rows):
    group=defaultdict(list)
    for x,r,y in rows:group[r].append((x,y))
    shuffled=[]
    for r,lst in sorted(group.items()):
        ys=[y for x,y in lst]
        random.Random(2047+int(r[1:])).shuffle(ys)
        shuffled.extend((x,r,y) for (x,_),y in zip(lst,ys,strict=True))
    assert Counter((x,r) for x,r,y in shuffled)==Counter((x,r) for x,r,y in rows)
    assert Counter((r,y) for x,r,y in shuffled)==Counter((r,y) for x,r,y in rows)
    return shuffled
def views(base,manual):
    yield 'lexicon',base
    yield 'direct',base+manual
    yield 'country',base+[t for t in manual if t[1]=='P27']
    yield 'other',base+[t for t in manual if t[1]!='P27']
    yield 'shuffled',base+scrambled(manual)
def run(deps,src,out):
    groups=[tuple(map(tuple,g)) for g in json.loads((src/'batch.json').read_bytes())]
    q=json.loads((src/'questions.json').read_bytes())
    ref=json.loads((D.parent/'fact_time'/'PROPOSALS.json').read_bytes())
    assert sha(pack(groups))==ref['requests'] and sha(pack(q))==ref['questions']
    out.mkdir(exist_ok=True)
    base,manual,names,stats=direct(q)
    full=base+manual
    basis=Basis(groups,prior=full)
    lex=basis.lex
    parent,_=lex.encode(base)
    patch,skip=lex.encode(manual)
    assert not parent.keys()&patch.keys() and skip==0
    with tempfile.TemporaryDirectory() as work:
        t=Path(work)
        op=Native(deps,t)
        k=temporal()
        seg=Segment(deps,t)
        assert seg.identity==json.loads((D.parent/'fact_world'/'NATIVE.json').read_bytes())['identity']
        root=Cell(parent,op)
        b=root.snapshot()
        stats.update(lex=lex.digest,vocabulary=len(lex.ids),names=NAMES,requests=ref['requests'],
            questions=ref['questions'],before=sha(b),program=sha(pack(manual)),extra=len(manual),
            added_rows=len(patch),ambiguous=sum(len(v)>1 for v in patch.values()),
            shuffle_matched=len(set(manual)&set(scrambled(manual))),parts={})
        # Fresh child per view. All share exactly the same candidate names and tokenization.
        for tag,prior in views(base,manual):
            child=root.fork()
            compiled,drop=lex.encode(prior)
            assert not drop
            ticket,c=child.patch(compiled)
            assert child.extract()==compiled and child.snapshot()==Cell(compiled,op).snapshot()
            assert all(child.weights[addr] is root.weights[addr] for addr in root.weights)
            cell=Weights(lex,groups,op,seg,prior=prior)
            model=Blind(lex,cell,k)
            basis.parent=compiled
            basis.witness.cache_clear()
            events=[]; trace=[]
            for query in q:
                p,d=model.respond(query)
                a=basis.encode(query,p,d)
                events.append(a)
                trace.append([p['agree'],d['winner'],p['flat'],p['field']])
            z=dict(rows=len(compiled),added=c,child=sha(child.snapshot()),world=cell.info(),
                    candidates=sum(v is not None for v in events))
            for name,items in [('events',events),('answers',trace)]:
                buf=pack(items)+b'\n'
                put(out/(tag+'_'+name+'.json'),buf)
                z[name]=sha(buf)
            child.undo(ticket)
            assert child.snapshot()==root.snapshot()==b
            stats['parts'][tag]=z
        stats.update(edge=op.calls['edge'],match=op.calls['match'],masks=seg.count,words=seg.words)
        put(out/'PROPOSALS.json',pack(stats)+b'\n')
        print(json.dumps(stats,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*[Path(s).resolve() for s in sys.argv[1:]])
