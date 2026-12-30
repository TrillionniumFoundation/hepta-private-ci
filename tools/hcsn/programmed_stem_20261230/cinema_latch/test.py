"""Freeze deterministic fault injection and exercise opening a new question versus repeating one."""
from pathlib import Path
from collections import Counter
from itertools import islice
import json,hashlib,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from contract import Latch,Bound
from scene import Vocab,Graph,Head,pack,load,tok,h
from acquire import raw
from questions import fetch
from replay import construct

def synthetic(folder,gate):
    rows=load(folder,'kb.txt')
    v=Vocab(rows)
    g=Graph(v,v.encode(rows))
    m=Head()
    def overlap(k):
        w=tok(v.labels[k])
        return any(a in g.movies for n in range(1,len(w)) for i in range(len(w)-n+1)
                   for a in v.by.get(w[i:i+n],()))
    pools={(x,y):[] for x in (False,True) for y in (0,1)}
    for k in g.movies:
        label=v.labels[k]
        if len(tok(label))<2 or not g.edge.get((k,4)):continue
        d=h(('hepta.bind.1/'+label).encode())
        pools[overlap(k),int(d[-1],16)%2].append((d,k))
    batch=[(x,y,k) for (x,y),vals in pools.items() for d,k in sorted(vals)[:1024]]
    lose={k for x,y,k in batch if y}
    keep=g.weights-{t for t in g.weights if t[0] in lose or t[2] in lose}
    new,info=g.revise(keep)
    assert new.id!=g.id and info['inverse']==g.id
    z={}
    seq=[]
    for overlap_flag,erase,k in batch:
        name=('shadow_' if overlap_flag else 'plain_')+('delete' if erase else 'keep')
        summary=z.setdefault(name,Counter())
        q='when was the movie '+v.labels[k]+' released'
        first,base=gate.read(g,m,q)
        plain,old=gate.read(new,m,q)
        curr,ans=gate.read(new,m,q,first) if first else (None,())
        restore,back=gate.read(g,m,q,first) if first else (None,())
        assert restore==first and base==back
        if curr:assert curr==first and curr==plain and ans==old
        original=g.lookup(k,(4,))
        wanted=new.lookup(k,(4,))
        assert not erase or not wanted
        start=first is not None and first.root==k and first.program==(4,)
        if start and erase:assert not ans
        summary.update(total=1,first=int(first is not None),start_ok=int(start),initial=int(base==original),
            direct_correct=int(old==wanted),pinned_correct=int(ans==wanted),fresh_nonempty=int(bool(old)),
            pinned_nonempty=int(bool(ans)),changed=int(old!=ans),corrected=int(old!=wanted and ans==wanted),
            lost=int(old==wanted and ans!=wanted),stale_if_start=int(start and erase and bool(ans)),
            initial_misbound=int(first is not None and not start),no_binding=int(not first),restored=int(restore==first))
        seq.append([overlap_flag,erase,k,base,old,ans,back])
    return dict(tally=z,batch=h(pack(batch)),stream=h(pack(seq)),info=info)
def replay(folder,stream,gate):
    reader=D.parent/'cinema'
    pin=json.loads((reader/'PREDICTIONS.json').read_bytes())
    with stream.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==pin['log']
    gs,info=construct(folder)
    assert info['parent']==pin['parent']
    head=Head()
    from scene import plain
    zs={}
    sql=json.loads((reader/'SQL.json').read_bytes())['detail']
    with stream.open('rb') as f:
        for index,qs in enumerate(fetch(folder)):
            for j,q in enumerate(qs):
                text=plain(q)
                row=json.loads(next(f))
                if index<3:continue
                a,b=row[0][0],row[index-2][0]
                z=zs.setdefault(str(index),Counter())
                prior,orig=gate.read(gs[0],head,text)
                fresh,ans=gate.read(gs[index-2],head,text)
                assert list(ans)==b[3] and list(orig)==a[3]
                pinned,response=gate.read(gs[index-2],head,text,prior) if prior else (None,())
                z.update(n=1,prior=int(prior is not None),fresh=int(fresh is not None),
                         fresh_nonempty=int(bool(ans)),bound=int(pinned is not None),
                         pinned_nonempty=int(bool(response)),changed=int(ans!=response))
                if prior:
                    assert not gate.confirm(prior,prior.vocab,text+'?',prior.root,prior.program)
                    assert not gate.confirm(prior,prior.vocab+'0',text,prior.root,prior.program)
                    assert not gate.confirm(prior,prior.vocab,text,prior.root,(99,))
                if index==5:
                    assert sql[j][0]==j and sql[j][6]==1
                    expected=row[3][1][3]
                    assert sql[j][4]==len(expected)
                    z.update(original_score=int(not response),reachable=int(list(response)==expected),
                             raw_reachable=int(list(ans)==expected))
    return zs
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    g=Latch()
    folder=Path(sys.argv[1])
    out=dict(synthetic=synthetic(folder,g),repeated=replay(folder,Path(sys.argv[2]),g),
             codes=len(g.cache),conditions=h((D/'WEIGHT.json').read_bytes()))
    print(json.dumps(out,sort_keys=True,indent=1))
