"""Read-only adapter for the existing 288 training context matrices.
No answer files, held-out recordings, executable historical scripts or user inputs."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import sys,os,json
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np

Q=1<<32
INF=1<<57
VIEWS=('mixed','raw','renewal','theta')
PINS={
 'mixed.npz':'529f71c520eac9e34b4d1e8536f4c67a0a10f26cf19dd4388e756f9e58d919a8',
 'raw.npz':'a769fbe793b3ba5382f85569f70ee9b30dce17cb66f9d98edb37ef271c80a9e4',
 'renewal.npz':'a0e67a4cb2b3bd82105dc0170f046dbe48b405f9169f67a694034a4899be0618',
 'theta.npz':'b0176e5635f3b9fbaee1b4d0001f42c2d3dda3b6013b468e5faf501b66cbbbb2',
 'kb.txt':'9b4d3b3066266075ad1577b4beed68e6e112e76e1a29ed2cb00a2896d2b792af',
 'film_routes.txt':'4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2',
 'vanilla_train_templates.txt':'41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642',
 'train_questions.jsonl':'618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0',
 'kb_entity_dict.txt':'9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'}
REL=dict(zip(('starred_actors','directed_by','written_by','has_genre','release_year',
             'in_language','has_tags','has_imdb_rating','has_imdb_votes'),'ADWGYLTRV',strict=True))


def check(ok,why):
    if not ok:raise ValueError(why)


def pinned(p):
    check(sha256(p.read_bytes()).hexdigest()==PINS[p.name],'wrong input '+p.name)
    return p


def load(book,utter,rules,dictionary):
    book,utter,rules,dictionary=map(Path,(book,utter,rules,dictionary))
    forms=pinned(book/'vanilla_train_templates.txt').read_text().splitlines()
    paths=[]
    for r in pinned(rules).read_text().splitlines():
        i,*items=r.split();check(int(i)==len(paths),'order')
        paths.extend(items)
    lookup={t:i for i,t in enumerate(forms)}
    check(len(lookup)==len(paths)==521 and len(set(paths))==49,'vocabulary')
    names={}
    for row in pinned(dictionary).read_text().splitlines():
        i,s=row.split('\t')
        check(int(i)==len(names),'index')
        names[s]=int(i)
    check(len(names)==43234,'entity names')
    domains=[set() for i in names]
    graph=[{} for i in names]
    for line in pinned(book/'kb.txt').read_text().splitlines():
        a,p,b=line.split('|')
        i,j,d=names[a],names[b],REL[p]
        for l,r,h in ((i,j,d),(j,i,d.lower())):
            domains[l].add(h)
            graph[l].setdefault(h,set()).add(r)
    target=[];topic=[];role=[]
    for line in pinned(utter).read_text().splitlines():
        t=json.loads(line);i,j=t.index('['),t.rindex(']')
        x=names[t[i+1:j]];k=lookup[t[:i]+'[]'+t[j+1:]]
        topic.append(x);target.append(k);role.append(paths[k])
        check(paths[k][0] in domains[x],'domain')
    check(len(role)==288 and len(set(target))==211 and len(set(topic))==287,'training')
    return np.asarray(topic),np.asarray(target),np.asarray(role),domains,graph


def respond(graph,x,p):
    reach={x}
    for h in p:
        reach={y for z in reach for y in graph[z].get(h,())};reach.discard(x)
    return frozenset(reach)


def bind(evidence,view):
    check(view in VIEWS,'view')
    with np.load(pinned(Path(evidence)/(view+'.npz')),allow_pickle=False) as z:
        cand={name:z[name] for name in ('score','lengths','ids','start','end')}
        ctx=z['context']
    check(ctx.shape==(288,16,288) and ctx.dtype==np.float32,'training evidence')
    return cand,ctx


def reduce(cand,ctx,domains,roles):
    """Reduce 16 typed entity candidates per training record to one value per prototype.
    The choice of a prototype does not alter the best entity for that prototype."""
    ids=cand['ids']
    heads=sorted({p[0] for p in roles})
    codes=np.array([heads.index(p[0]) for p in roles])
    valid=np.array([[h in domains[x] for h in heads] for x in ids.ravel()],
                dtype=bool).reshape(*ids.shape,len(heads))[:,:,codes]
    C=cand['score']+np.float32(1)/np.sqrt(cand['lengths'])
    F=C[:,:,None]+np.float32(.5)*ctx
    check(F.dtype==np.float32 and np.isfinite(F).all() and F.min()>=2**-9 and F.max()<100,'fixed scale')
    R=np.where(valid,F,np.float32(1e4))
    u=R.argmin(axis=1)
    row=np.arange(len(C))[:,None];col=np.arange(len(roles))[None,:]
    A=np.rint(R[row,u,col].astype('f8')*Q).astype('i8')
    check(np.array_equal(A.astype('f8')/Q,R[row,u,col]),'exact Q32')
    A[A==int(1e4*Q)]=INF
    entities=ids[row,u]
    # Native ties within one candidate use context distance before prototype index.
    key=ctx[row,u,col]
    seq=np.lexsort((np.broadcast_to(col,key.shape),key,u,A),axis=1)
    rank=np.empty_like(seq);rank[row,seq]=col
    return A,rank,entities


def nearest(cand,ctx,domains,roles,permit):
    """Frozen select under a different list of legal prototypes per query."""
    entity_cost=cand['score']+np.float32(1)/np.sqrt(cand['lengths'])
    heads=sorted({p[0] for p in roles})
    support=np.asarray([[h in row for h in heads] for row in domains])
    ok=support[cand['ids']][:,:,[heads.index(p[0]) for p in roles]]
    legal=np.where(ok&permit[:,None,:],ctx,np.float32(1e4))
    proto=legal.argmin(axis=2)
    cell=legal.min(axis=2)
    joint=entity_cost+np.float32(.5)*cell
    slot=np.argsort(np.where(cell<1e4,joint,np.inf),kind='stable')[:,0]
    i=np.arange(len(slot))
    check(np.all(cell[i,slot]<1e4),'no permitted candidate')
    return proto[i,slot],cand['ids'][i,slot]


def grouped(values,folds=5):
    index={x:i%folds for i,x in enumerate(sorted(set(values)))}
    return np.array([index[x] for x in values])


def decide(A,rank,bias=None):
    """Tie in shifted cost goes to the stronger unshifted ranking."""
    if bias is not None:
        check(np.max(np.abs(bias))<INF//16,'bias bound')
        costs=np.where(A<INF,A-bias,INF)
    else:costs=A
    cost=costs.min(axis=1,keepdims=True)
    check(np.all(cost<INF),'empty bank')
    key=np.where(costs==cost,A,INF).min(axis=1,keepdims=True)
    return np.where((costs==cost)&(A==key),rank,INF).argmin(axis=1)


def preview(book,utter,rules,dictionary,evidence):
    sub,tmp,roles,domains,graph=load(book,utter,rules,dictionary)
    check(all(respond(graph,x,p) for x,p in zip(sub,roles)),'nonempty train')
    results={}
    for v in VIEWS:
        cand,ctx=bind(evidence,v)
        A,tie,entities=reduce(cand,ctx,domains,roles)
        i=np.arange(len(A))
        runs={}
        for split,g in [('self',None),('loo',i),('entity',sub),('template',tmp),
                        ('template5',grouped(tmp)),('entity5',grouped(sub))]:
            permitted=(g[:,None]!=g[None,:]) if g is not None else np.ones(A.shape,bool)
            p,x=nearest(cand,ctx,domains,roles,permitted)
            native=decide(np.where(permitted,A,INF),tie)
            check(np.array_equal(native,p) and np.array_equal(x,entities[i,native]),'reference equivalence')
            ok=x==sub;good=roles[p]==roles
            runs[split]=[int(ok.sum()),int(good.sum()),int((ok&good).sum())]
        results[v]=dict(coverage=int(np.any(cand['ids']==sub[:,None],axis=1).sum()),
            original=runs,effective_eligible=int((A<INF).sum()))
    return dict(training_only=True,canonical_forms=521,represented_forms=211,
                unknown_audio_columns=310,questions=288,subjects=287,views=results)


if __name__=='__main__':
    print(json.dumps(preview(*sys.argv[1:]),indent=2,sort_keys=True))
