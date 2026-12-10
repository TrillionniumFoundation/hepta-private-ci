"""Compile equal-weight moment sharing into directed and partition routing tables."""
from budget import *
def partitions(items):
    if not items:
        yield ()
        return
    a,*tail=items
    for p in partitions(tail):
        yield (a,)+p
        for j,x in enumerate(p):
            yield p[:j]+(a+x,)+p[j+1:]
def canon(s):return ''.join(t for t in T if t in s)
def order(s):return tuple(T.index(t)for t in s)
def merges(p):
    for i,j in combinations(range(len(p)),2):
        yield tuple(sorted([x for k,x in enumerate(p)if k!=i and k!=j]+[canon(p[i]+p[j])],key=order))
def options(v):
    # v[(teacher subset,lambda)] contains only five aggregated dev means.
    def score(key,t):return float(v[key][T.index(t)])
    def best(s,targets):
        return max(((s,r)for r in GRID),key=lambda k:sum(score(k,t)for t in targets))
    def pc(p):
        using={t:best(s,s)for s in p for t in s}
        return [using[t]for t in T]
    def utility(q):return sum(score(k,t)for k,t in zip(q,T))/5
    out={'pooled':[best(T,T)]*5,'identity':pc(tuple(T)),
         'single':[max(v,key=lambda k:sum(v[k]))]*5}
    pp=list(partitions(T))
    assert len(set(pp))==len(pp)==52
    p=tuple(T)
    for n in reversed(range(1,6)):
        exact=max([pc(b)for b in pp if len(b)==n],key=utility)
        out[f'exact{n}']=exact
        out[f'greedy{n}']=pc(p)
        assert utility(exact)+1.e-12>=utility(pc(p))
        if n>1:p=max(merges(p),key=lambda q:utility(pc(q)))
    for n in range(5):
        out[f'directed{n}']=[max([k for k in v if t in k[0] and len(k[0])<=n+1],key=lambda k:score(k,t))for t in T]
    dropped={};full={}
    for t in T:
        rest=T.replace(t,'')
        dropped[t]=max((k for k in v if t not in k[0]),key=lambda k:sum(score(k,u)for u in rest))
        full[t]=best(rest,rest)
    out['external_choice']=[dropped[t]for t in T]
    out['external_full']=[full[t]for t in T]
    return out
def assemble(scores,selection):
    return {n:np.column_stack([scores[k][:,j]for j,k in enumerate(seq)])for n,seq in selection.items()}
def run():
    details={};evid=defaultdict(list);names=[];controls={}
    for dm,acts,rows in data():
        train={};info={};ycl=np.array([acts.index(r[5])for r in rows])
        X=design(rows);labels=np.eye(len(acts))[ycl]
        for t in [*T,T]:
            I=index(rows,'train',t)
            w=episode_weight([rows[i][2]for i in I])
            if len(t)==1:train[t]=mass(X[I],labels[I],w)
            info[t]=(X[I],labels[I],w)
        D=index(rows,'dev');E=index(rows,'test')
        p,dev=judge([rows[i][2] for i in D])
        q,test=judge([rows[i][2]for i in E]);names+=q
        A=X[D];B=X[E];v={}
        for s in NAMES:
            G,H=agg(train,s)
            for lam in GRID:
                W=direct(G,H,lam)
                v[s,lam]=dev((A@W).argmax(1)==ycl[D]).mean(axis=0)
        decisions=options(v)
        z=json.loads((ROOT/('selection_'+dm+'.json')).read_bytes())
        assert all(max(abs(v[s,lam].mean()-h)for lam,h in zip(GRID,z[s]['scores']))<1.e-10 for s in NAMES)
        params={};logs=[]
        for s,ts in info.items():
            candidates=[]
            for lam in (.3,3.,30.):
                a=perf_counter();W,og=empirical(*ts,lam,kind='logistic',niter=1400)
                dt=perf_counter()-a;assert og['converged'],og
                u=dev((A@W).argmax(1)==ycl[D]).mean(axis=0)
                val=u[T.index(s)]if len(s)==1 else u.mean()
                logs.append(dict(s=s,lam=lam,acc=val,optimizer=og,seconds=dt))
                candidates.append((val,('ce'+s,lam),W))
            _,k,W=max(candidates,key=lambda y:y[0])
            params[k]=W
        decisions['ce_identity']=[next(k for k in params if k[0]=='ce'+t)for t in T]
        decisions['ce_pooled']=[next(k for k in params if k[0]=='ce'+T)]*5
        controls[dm]=logs
        details[dm]=z0=dict(dev=[dict(source=s,ridge=lam,balanced=u.tolist())for (s,lam),u in v.items()],routes=decisions)
        write('graph_select_'+dm+'.json',z0)
        scores={};logits={}
        for k in sorted({k for c in decisions.values()for k in c}):
            s,lam=k
            W=params[k]if k in params else direct(*agg(train,s),lam)
            pred=B@W
            if len(s)==1:logits[s]=pred
            scores[k]=test(pred.argmax(1)==ycl[E])
        assembled=assemble(scores,decisions)
        assembled['external_vote']=np.column_stack([test(sum(logits[u]for u in T if u!=t).argmax(1)==ycl[E])[:,j]for j,t in enumerate(T)])
        assembled['reply']=test(ycl[E]==acts.index('reply'))
        for name,y in assembled.items():evid[name].append(y)
        print(dm,'solved',len(scores),'heads',flush=True)
    assert sha(''.join(names))==json.loads((ROOT/'powerset.json').read_text())['holdout_order_digest']
    M={k:np.concatenate(h)for k,h in evid.items()};out={};raw={}
    for k,Y in M.items():
        def paired0(ref):
            return paired(dict(zip(names,Y.mean(1))),dict(zip(names,M[ref].mean(1))))
        out[k]=dict(**collect(Y),vs_identity=paired0('identity'),vs_ce=paired0('ce_identity'),vs_external_full=paired0('external_full'))
        if k not in ('external_vote','reply'):
            routes=[d['routes'][k]for d in details.values()]
            out[k]['stored_heads']=[len(set(x))for x in routes]
            out[k]['incoming_arcs']=[sum(len(set(s.removeprefix('ce'))-{t})for t,(s,lam)in zip(T,x))for x in routes]
        raw[k]=Y.round(12).tolist()
    assert abs(out['pooled']['all']-.6627256731801102)<1.e-11
    print({k:round(z['all'],5)for k,z in out.items()},flush=True)
    write('graph_controls.json',controls)
    write('graph_panel.json',raw)
    write('graph.json',dict(plan=sha((HERE/'graph_plan.json').read_bytes()),summary=out))
if __name__=='__main__':run()
