"""Use the HIA tile writer on five new generations of accepted unlabeled keys."""
from pathlib import Path
from hashlib import sha256
import numpy as np
import sys,json,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_confidence import assert_bank,exact_domain,assignment,load,Min,roles,CACHE,N,MODES,raw,views
from film_ear import mm,Cinema,read,check,file,dump
from film_span_guard import apply_extra,geometry,local_min
from film_guard598 import pick,weight,OMIT,INF
from film_fifth_context import open_bank,extra_costs,Context
from tile78_native import Editor
from theta20_native import Native
PIN='97309e52af3f784467b8bb0013c39b14b04b8739f29d3bf159b563a9a857ebe1'
K=375
def parent(op,q,bits,links,bank,loo,key='spanlocal'):
    E,D=geometry(q,'raw'if key=='spanraw'else'mixed',assignment(),loo)
    apply_extra(D,q['ids'],bank[key]['extra'])
    W=weight(bits,np.zeros(N,dtype='<i8'),np.ones(N,dtype=bool))
    old=pick(op,E,D,links,W,True,True)
    best,idx=op.score(D,links,W)
    vacant=(best>=OMIT).all(1)
    check(old['fallback']==int(vacant.sum()),'fallback')
    return E,old,best,idx,vacant
def combine(op,ctx,tags,links,prior,n):
    E,old,base,idx,vacant=prior
    check(0<=n<=K and ctx.shape==links.shape+(K,),'bank')
    costs=np.zeros(links.shape+(N,),dtype='<i8')
    costs[:,:,:K]=ctx
    w=np.zeros((N,2),dtype='<u8')
    w[:n,0]=tags[:n]
    new,address=op.score(costs,links,w)
    take=(new<base)&~vacant[:,None]
    score=np.minimum(new,base)
    role=np.where(take,N+address,idx)
    r=np.argsort(np.where(score>=OMIT,INF,E+score),axis=1,kind='stable')
    r[vacant]=old['rank'][vacant]
    i=np.arange(len(r))
    j=r[:,0]
    return dict(who=j,role=np.where(vacant,old['role'],role[i,j]),rank=r,
                cost=np.where(vacant,old['cost'],(E+score)[i,j]),fallback=int(vacant.sum()))
def digest(p):
    return sha256(b''.join(p[k].astype('<i8').tobytes()for k in ('cost','rank','who','role'))).hexdigest()
def fit(folder,proj,dictionary,cache,keys,theta,ctx,tile,out):
    tic=time.monotonic()
    names,labels,_,_,allowed,tag=roles(folder,proj,dictionary)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    bank=assert_bank(HERE/'weights'/'film_span_local.json',graph,tag)
    q=load(cache,CACHE)
    op=Min(ctx)
    bits,links=exact_domain(graph,labels,names,q['ids'],allowed)
    prior=parent(op,q,bits,links,bank,True)
    E,p,*_=prior
    check(not p['fallback'],'historical support')
    native=Native(theta)
    source=views(native,raw(folder))
    memory,tags=open_bank(keys,PIN,labels)
    check(len(tags)==K,'admitted')
    F=extra_costs(Context(),source,q,memory)
    baseline=combine(op,F,tags,links,prior,0)
    check(digest(baseline)==digest(p),'identity')
    no_guard=combine(op,F,tags,links,prior,K)
    editor=Editor(tile)
    history=np.arange(N)
    trace=[]
    writes=[]
    prev=p
    # Every generation independently protects the same immutable training panel.
    # There is no label, correctness bit or answer-set membership in this calculation.
    for a in range(0,K,75):
        b=a+75
        ds=np.concatenate((np.zeros((N,16,N),dtype='<i8'),F[:,:,a:b]),axis=2)
        packed=np.r_[np.zeros(N,dtype='<i8'),tags[a:b]]
        args=(E,ds,q['ids'],links,packed,N,N+75,p,history)
        new=editor.edit(*args)
        check(new==local_min(*args),'minimality')
        delta=[[i,j-N+a,v]for i,j,v in new]
        writes+=delta
        apply_extra(F,q['ids'],delta)
        result=combine(op,F,tags,links,prior,b)
        check(all(np.array_equal(p[k],result[k])for k in ('who','role','cost')),'protected')
        undo=combine(op,F,tags,links,prior,a)
        check(digest(undo)==digest(prev),'restore')
        trace.append(dict(cols=b,paid=len(new),replayed=N,rollback=N,order=digest(result)))
        prev=result
    check(graph.bank.fingerprint()==graph.start,'graph')
    lock=dict(keys=PIN,table=tag,graph=graph.start,train=CACHE,patches=sorted(writes),
              program_mask=tags.tolist(),stages=[75,150,225,300,375])
    return dict(program=file(Path(__file__)),keys=PIN,weights=dump(out,lock),trace=trace,
            before=digest(p),without_guard_new=int((no_guard['role']>=N).sum()),
            protected=N,edits=len(writes),changed_ranking=int((p['rank']!=prev['rank']).any(axis=1).sum()),
            theta_calls=native.invocations,edit_rows=editor.rows,read_rows=op.rows,elapsed=time.monotonic()-tic)
if __name__=='__main__':print(json.dumps(fit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
