"""Replay a fixed stream of texts under all four sets of factual coordinates."""
import sys,json,hashlib
from itertools import chain
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from scene import Graph,Vocab,Head,plain,load,h,pack,seal
from head import code
WORLDS=['parent','swapped','renamed','deleted']
def construct(folder):
    raw=[load(folder,'kb'+('' if i==0 else '_'+w)+'.txt') for i,w in enumerate(WORLDS)]
    v=Vocab(list(chain.from_iterable(raw)))
    g=Graph(v,v.encode(raw[0]))
    graphs=[g]
    meta={'vocab':v.id,'entities':len(v.labels)-1,'parent':g.id,'coords':len(g.weights),'edits':{}}
    for label,rows in zip(WORLDS[1:],raw[1:]):
        target=v.encode(rows)
        new,info=g.revise(target)
        assert new.weights==target and info['inverse']==g.id
        assert all(new.edge[k] is t for k,t in g.edge.items() if new.edge.get(k)==t)
        meta['edits'][label]=info
        graphs.append(new)
    return graphs,meta
def rotate(plan):
    return tuple({1:2,2:3,3:1,11:12,12:13,13:11,4:5,5:6,6:7,7:8,8:9,9:4,17:11}[r] for r in plan)
def infer(g,q,model,marked):
    # Plain mode receives a text with all benchmark entity markers already stripped.
    root,event=g.observe(q,marked)
    p,reset=model.predict(event)
    direct=code(*event) if event else ()
    assert p==direct
    return [root,event,p,*[g.lookup(root,a) for a in (p,reset,rotate(p),p[:1])]]
def run(folder,questions,store):
    qs=json.loads(questions.read_bytes())
    assert type(qs)==list and all(type(q)==str and '\t' not in q for q in qs)
    gs,info=construct(folder)
    m=Head()
    log=hashlib.sha256()
    n=0
    with store.open('xb') as f:
        for q in qs:
            raw=plain(q)
            row=[[infer(g,raw,m,False),infer(g,q,m,True)] for g in gs]
            b=pack(row)+b'\n'
            f.write(b)
            log.update(b)
            n+=1
            if n%5000==0:print(n,file=sys.stderr,flush=True)
    info.update(input=h(pack(qs)),weights=h(m.w.tobytes()),count=n,events=len(m.cache),log=log.hexdigest())
    print(json.dumps(info,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(Path,sys.argv[1:]))
