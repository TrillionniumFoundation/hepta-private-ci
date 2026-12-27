"""Blind strategy selection within a verified, static E6 portfolio."""
from front import (F,np,Ordered,verify_positive,M,clock,tag,serial,round_prob,
                   run,retime,Game,Union,Limited,accept,fit,update,hypotheses)
from deploy import shortcut
from confirm import recover
from revisit import column
from clean import Clean

SCALE=32
BUDGETS=(0,1,10,100,1000)

def threshold(base,goal,k):
    return base+(goal-base)*k/SCALE

def best_grid(s,x,base,goal):
    """0 means no certified new progress. -1 means not even the earlier floor."""
    feat=s.costs(x)
    t=Ordered(s)
    candidates={}
    def feasible(k):
        if k not in candidates:
            candidates[k]=t.fixed(feat,threshold(base,goal,k),M)
        return candidates[k][0]
    if not feasible(0):
        return -1,{}
    lo,hi=0,SCALE+1
    while hi-lo>1:
        mid=(lo+hi)//2
        if feasible(mid):
            lo=mid
        else:
            hi=mid
    ev=candidates[lo][1]
    verify_positive(s,feat,M,ev,threshold(base,goal,lo))
    audit=dict(lower=ev)
    if hi<=SCALE:
        assert not feasible(hi)
        next_ev=candidates[hi][1]
        assert F(next_ev['upper'])<threshold(base,goal,hi)
        audit['counter']=next_ev
    return lo,audit

def indices(s,plan):
    a=[0]*s.n
    for w,t in plan:
        assert (M*w).denominator==1
        a[s.idx[t]]+=int(M*w)
    assert sum(a)==M and min(a)>=0
    return a

def blend(x,y,k):
    nom=[(8-k)*a+k*b for a,b in zip(x,y,strict=True)]
    terms=[v//8 for v in nom]
    ids=sorted(range(len(x)),key=lambda i:-(nom[i]%8))
    for j in ids[:M-sum(terms)]:
        terms[j]+=1
    assert sum(terms)==M
    return terms

def grid(s,prior,plan,b,goal):
    x=indices(s,prior)
    y=indices(s,plan)
    seen=set()
    candidates=[]
    for k in range(9):
        z=blend(x,y,k)
        if tuple(z) in seen or sum(a>0 for a in z)>len(s.batch):
            continue
        seen.add(tuple(z))
        level,test=best_grid(s,z,b,goal)
        if level>=0:
            candidates.append(dict(x=z,k=k,grid=level,proof=tag(test),parts=sum(a>0 for a in z)))
    assert candidates and candidates[0]['k']==0
    return candidates

def choose(options,loss,budget=None):
    permitted=range(len(options))
    if budget is not None:
        permitted=[i for i in permitted if loss[i]<=F(budget,100000)]
    assert 0 in permitted
    return max(permitted,key=lambda j:(options[j]['grid'],-options[j]['writes'],-loss[j],-options[j]['parts'],-j))

def variants(s,ids,goal,n,offer=None):
    if not ids:
        return dict(lp=False,fixed=False,upper=False)
    out={}
    try:
        x,_=column(s,ids,goal,n)
    except (RuntimeError,ValueError):
        return dict(lp=False,fixed=False,upper=False,numerical=True)
    out['lp']=x is not None
    if offer is not None and x is not None:
        offer.append(('lp',s.pack(x)))
    for branch in ('fixed','upper'):
        ev=update(s,sorted(ids),goal,n,branch)
        ok=ev['result']=='hit'
        if ok:
            z=[0]*s.n
            for j,v in ev['weights']:
                z[j]=v
            assert sum(v>0 for v in z)<=n
            verify_positive(s,s.costs(z),M,Ordered(s).fixed(s.costs(z),goal,M)[1],goal)
            if offer is not None:
                offer.append((branch,s.pack(z)))
        out[branch]=ok
    return out

def plan_public(p,old,batch,goal,initial):
    previous,counts,logs=run(p,old,batch,goal,'edit')
    prior,base,paid=previous[-1]
    entry=dict(base=base,goal=goal,prior=prior,old=old,batch=batch,active=False,
              costs=dict(search=initial,prior=paid),origin=tag(logs))
    if base>=goal:
        entry['status']='retained'
        return entry
    tic=clock()
    passed={e['tree'] for e in logs['entries'] if e['original'] and e['rows'][-1]['ok']}
    from front import singleton
    valid=[t for w,t in batch if t==old or tag(serial(singleton(t))) in passed]
    first,stage=shortcut(p,old,batch,goal,'edit',valid,prior)
    entry['costs']['first']=clock()-tic
    info={}
    if first is None:
        tic=clock()
        first,info=recover(p,old,batch,goal,'edit')
        entry['costs']['second']=clock()-tic
    entry['status']='not recovered' if first is None else info.get('stage','first_'+stage['stage'])
    entry['attempt']=tag([stage,info])
    if first is None:
        return entry
    tic=clock()
    s=Limited(p,old,batch)
    assert len(prior)==1
    j=s.idx[prior[0][1]]
    original={s.idx[t] for w,t in batch}
    selected={s.idx[t] for w,t in first}
    groups=grid(s,prior,first,base,goal)
    assert groups[-1]['grid']==SCALE
    cached={s.idx[t] for t in valid}
    assert j in cached
    entry['costs']['grid']=clock()-tic
    tic=clock()
    offers=[]
    reusable=variants(s,cached,goal,len(batch),offers)
    entry['costs']['cached']=clock()-tic
    tic=clock()
    seen={tuple(z['x']) for z in groups}
    for tag0,proposal in offers:
        if indices(s,proposal) not in [z['x'] for z in groups]:
            for z in grid(s,prior,proposal,base,goal):
                k=tuple(z['x'])
                if k not in seen:
                    seen.add(k)
                    groups.append(z)
    for z in groups:
        z['writes']=sum(1 for i,v in enumerate(z['x']) if v and i not in cached)
    h=Clean(s,hypotheses(),j)
    paid_loss=[h.prices(z['x'])[1] for z in groups]
    blind={'risk':choose(groups,[F(0)]*len(groups))}
    for tolerance in BUDGETS:
        blind['public'+str(tolerance)]=choose(groups,paid_loss,tolerance)
    entry['costs']['grid']+=clock()-tic
    tic=clock()
    bp=[]
    for u in sorted(selected):
        if s.trees[u]==old:
            bp.append([u,True,'parent'])
        else:
            accepted,level=fit(p,s.trees[u],'bp')
            bp.append([u,accepted,level])
    entry['costs']['bp_check']=clock()-tic
    ablation=dict(cached=reusable)
    if info.get('lp'):
        tic=clock()
        ids={i for i,ok,label in info['lp']['calls'] if ok}
        assert selected<=ids
        ablation['original_only']=variants(s,ids&original,goal,len(batch))
        ablation['all']=variants(s,ids,goal,len(batch))
        ablation['extra_attempted']=len(info['lp']['calls'])-len(batch)
        ablation['extra_active']=len(selected-original)
        entry['costs']['ablate']=clock()-tic
    entry.update(active=True,s=s,j=j,public=h,blind=blind,candidates=groups,
                 bp=bp,ablation=ablation)
    return entry
