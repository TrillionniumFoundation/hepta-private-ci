"""Transport exactly the same scalar changes to each trial; no training at destination."""
from front import (F,np,OUT,sys,serial,singleton,digest,tag,read,record,clock,MODEL,
                 run,Limited,Ordered,verify_positive,verify_negative,hypotheses,auditor,M,
                 Union,retime,Game,CTX,known)
from panels import challenge,target,two,signature,new_panel
from pilot import EPS,challenge2,lock
from scope import unpack
from tight import optimize,adverse,prep,prices
from clean import Clean
from guard import verify,payload,unpack as instantiate,sha256,bind
from inverse import propose,present
from sparse import Graph,HEAD,D,W
from copy import deepcopy
from schedule_scoring import aggregate,worldscores
from front import addition

def pin():
    assert lock()==read('pilot_lock.json')
    return {k:digest(OUT/k) for k in ('pilot_lock.json','pilot_results.json','scope.json',
                                      'transfer.py','endpoints.py','TRANSFER.md')}

def fresh():
    rows=[]
    base=two(known()['old'][0])
    for j in (489,491,493,495,497,499,501,503):
        p=deepcopy(base[92])
        p['id']='transport'+str(j)
        p['read_price']=[x*j/512 for x in p['read_price']]
        p['latency_price']*=j/512
        p['repair_price']*=j/512
        CTX.validate_public(p)
        rows.append((str(j),p))
    sig=signature([p for name,p in rows])
    previous=[p for name,p in challenge()+challenge2()]
    assert len(sig)==8 and all(not sig&signature(u) for u in list(known().values())+
                                [base,new_panel(),previous])
    return rows

def source(robust=False,meter=None):
    from endpoints import combine
    boundaries=dict(challenge2())
    p=dict(challenge())['92-0']
    old,batch,goal,t=target('92-0',p)
    s=Limited(p,old,batch)
    row=read('scope.json')['92-0_all']['verified']
    bank={}
    receipt={}
    for mode in ('edit','bp'):
        start=clock()
        models=[]
        receipt[mode]=[]
        for (i,v),(j,(ok,stage)) in zip(row['plan'],row[mode],strict=True):
            assert i==j and ok and stage in ('base','local')
            tree=s.trees[i]
            note={}
            if robust:
                d,note=combine(p,tree,mode,[boundaries['244'],boundaries['252']])
                assert d is not None
            elif stage=='base':
                x,_=propose(p,tree,'direct' if mode=='edit' else 'first')
                d=np.r_[np.zeros(D),x.ravel()]
            else:
                g=Graph(p,tree)
                d=(g.local(False) if mode=='edit' else g.train(HEAD))[0]
            ok,details=verify(p,tree,d)
            assert ok and details['first']==0
            packet=payload(p,tree,d)
            body=packet[len(bind(p,tree)):]
            actor,head,meta=instantiate(p,tree,packet,sha256(packet).digest())
            assert actor.network['w1'].shape==(48,85) and meta['n']<=196
            models.append((tree,d,actor,v,body))
            receipt[mode].append(dict(tree=i,weight=v,body=sha256(body).hexdigest(),info=details,solve=note))
        assert sum(v for tr,d,act,v,body in models)==M
        bank[mode]=models
        if meter is not None:
            meter[mode]=(clock()-start)/1e9
    return bank,receipt

def bind_target(p,bank):
    actual=None
    results={}
    frozen=None
    for mode,actors in bank.items():
        trees=[]
        report=[]
        for t,d,actor,v,src in actors:
            target_tree=present(p,actor)
            packet=payload(p,target_tree,d)
            assert packet[len(bind(p,target_tree)):]==src
            ok,why=verify(p,target_tree,d)
            report.append(dict(ok=ok,same=tuple((r.path,r.q) for r in target_tree)==
                       tuple((r.path,r.q) for r in t),info=why))
            trees.append((v,target_tree))
        if actual is None:
            actual=trees
        results[mode]=report
        if actual!=trees:
            frozen=False
        if not all(entry['ok'] and entry['same'] for entry in report):
            frozen=False
    if frozen is False:
        return None,results
    return actual,results

def design(name,p,bank):
    old,batch,goal,time=target(name,p)
    stages,c,logs=run(p,old,batch,goal,'edit')
    B,base,ns=stages[-1]
    plans=dict(e6=singleton(old),base=B,constant=B,public=B,hard=B)
    lifted,report=bind_target(p,bank)
    info=dict(old=tag(serial(B)),floor=str(base),target=str(goal),cap=len(batch),measure=report)
    store=dict(plans=plans)
    if base>=goal:
        info['status']='done'
        return info,store
    if not lifted:
        info['status']='transfer-failed'
        return info,store
    candidate=list(dict.fromkeys([t for v,t in lifted]+[t for w,t in B]))
    world=Game(p,retime(p,old))
    if len(B)!=1 or any(r.path not in world.fees for tree in candidate for r in tree):
        info['status']='outside'
        return info,store
    # Include all current original proposal trees, preserving the exact old support bound.
    collection=list(dict.fromkeys([t for w,t in batch]+candidate))
    all_trees=tuple((F(1,len(collection)),t) for t in collection)
    if not all(r.path in world.fees for r in Union(p,all_trees).table):
        info['status']='outside'
        return info,store
    s=Limited(p,old,all_trees)
    j=s.idx[B[0][1]]
    test=Ordered(s)
    ok,ev=test.fixed(s.A[:,:,:,j],goal)
    if ok:
        verify_positive(s,s.A[:,:,:,j],1,ev,goal)
        info['status']='confirmed'
        return info,store
    hi=verify_negative(s,j,ev,goal)
    ready={s.idx[t] for t in candidate}
    paid={e['tree'] for e in logs['entries'] if e['original'] and e['rows'][-1]['ok']}
    cached={s.idx[t] for w,t in batch if t==old or tag(serial(singleton(t))) in paid}
    assert j in cached
    H=Clean(s,hypotheses(),j)
    init=[prep(*prices(s,c),goal) for c in adverse(s,j,goal)]
    info.update(status='open',advance=str(goal-hi),allowed=len(ready),cache=len(cached),
                subset=all(t in [a for w,a in batch] for v,t in lifted))
    store.update(s=s,j=j,cached=cached,goal=goal,init=init,H=H,choices={})
    x=[0]*s.n
    for v,t in lifted:
        x[s.idx[t]]+=v
    def certify(z,arm):
        ok,ev=test.fixed(s.costs(z),goal,M)
        cost=H.prices(z)[1]
        hits=[i for i,d in enumerate(z) if d]
        assert set(hits)<=ready
        data=dict(cost=str(cost),ok=bool(ok),writes=len(set(hits)-cached),
                  weights=[[i,z[i]] for i in hits],pass_cap=len(hits)<=len(batch))
        data['permit']=bool(ok and cost<=EPS and data['pass_cap'])
        if ok:
            verify_positive(s,s.costs(z),M,ev,goal)
            data['proof']=tag(ev)
        if data['permit']:
            plans[arm]=s.pack(z)
            store['choices'][arm]=z
        return data
    constant=certify(x,'constant')
    info['constant']=constant
    options=[x] if constant['permit'] else []
    trial=optimize(s,ready,ready,[H],j,goal,init,'shared')
    info['trial']=tag(trial)
    if trial['witness']:
        y=unpack(s,trial)
        if sum(int(a>0) for a in y)<=len(batch) and H.prices(y)[1]<=EPS:
            options.append(y)
    if options:
        z=min(options,key=lambda q:H.prices(q)[1])
        info['public']=certify(z,'public')
        if not H.prices(z)[1]:
            info['hard']=certify(z,'hard')
    return info,store

def audit(rows):
    h2=auditor()
    details={}
    summary={}
    costs=[]
    sets=[]
    for name,p,info,e in rows:
        plans=e['plans']
        plans['veto']=plans['base']
        d=dict(state=info['status'],strict=False)
        if info['status']=='open':
            s=e['s']
            j=e['j']
            h=Clean(s,h2,j)
            trial=optimize(s,e['cached'],e['cached'],[e['H'],h],j,e['goal'],e['init'],'shared')
            lo=F(trial['envelope'][0])
            d.update(strict=lo>EPS,lower=str(lo),proof=tag(trial))
            for arm,x in e['choices'].items():
                price=h.prices(x)[1]
                d[arm]=dict(S=str(price),diff=float(h.metrics(x)[0]),passes=price<=EPS)
                if arm=='public' and price<=EPS:
                    plans['veto']=plans['public']
                    d['certified_advantage']=bool(d['strict'])
        details[name]=d
        sets.append((p,plans))
    for label,law in [('learned',hypotheses()),('independent',h2)]:
        group=[worldscores(p,law,plans) for p,plans in sets]
        scores={}
        values={}
        for arm in sets[0][1]:
            data=[table[arm] for table in group]
            J=aggregate(data,None)[0]['J']
            values[arm]=[addition.local(v) for v in data]
            r=dict(J=J)
            if arm!='e6':
                delta=[a-b for a,b in zip(values[arm],values['base'],strict=True)]
                r.update(change=J-scores['base']['J'] if arm!='base' else 0.,worst=min(delta),losses=sum(int(u< -1e-10) for u in delta))
                if arm=='veto':
                    assert r['change']>=-float(EPS)-1e-10 and min(delta)>=-float(EPS)-1e-10
            scores[arm]=r
        summary[label]=scores
    return dict(details=details,results=summary)

if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='freeze':
        print(record('transport_lock.json',pin(),mode))
        print(record('transport_source.json',source(True)[1],mode))
        sys.exit()
    assert mode in ('dev','run','verify')
    if mode!='dev':
        record('transport_lock.json',pin(),'verify')
    t=clock()
    base,plain=source()
    meter={}
    bank,weights=source(True,meter)
    if mode!='dev':
        record('transport_source.json',weights,'verify')
    panel=challenge2() if mode=='dev' else fresh()
    t1=clock()
    cases=[]
    book=dict(original=plain,models=weights,panel=tag(panel),methods=tag(pin()),decisions={})
    for name,p in panel:
        info,e=design(name,p,bank)
        previous,details=bind_target(p,base)
        info.update(original_ok=bool(previous),original=details)
        print(name,info['status'],info.get('constant',{}).get('permit'),info.get('public',{}).get('writes'),flush=True)
        book['decisions'][name]=info
        cases.append((name,p,info,e))
    frozen=record('transport_plans.json',book,mode)
    print(frozen,flush=True)
    t2=clock()
    result=audit(cases)
    durations=dict(solver_meter=meter,source=(t1-t)/1e9,target=(t2-t1)/1e9,analysis=(clock()-t2)/1e9)
    if mode=='verify':
        durations=read('transport_time.json')
    result.update(timing=record('transport_time.json',durations,mode),plans=frozen)
    print(durations,flush=True)
    for key,d in result['details'].items():
        print(key,d['strict'],d.get('certified_advantage'),flush=True)
    print(record('transport_results.json',result,mode))
