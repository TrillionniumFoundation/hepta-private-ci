"""Local, independent fee panel. Seal decisions before reading the audit law."""
from front import (F,sys,OUT,clock,record,read,tag,digest,fit,Ordered,verify_positive,verify_negative,
                   known,serial,singleton,hypotheses,auditor,CTX,M,addition,retime,Game,Union)
from panels import versions,challenge,new_panel,signature,two,target
from scope import setup,unpack
from tight import optimize,prep,prices,adverse
from clean import Clean
from compress import compress
from schedule_scoring import aggregate,worldscores
from copy import deepcopy

EPS=F(1,10000)

def lock():
    assert versions()==read('lock.json')
    return dict(v1=digest(OUT/'lock.json'),files={k:digest(OUT/k) for k in
              ('PILOT.md','pilot.py','branch.py','scope.py','tight.py','refine.py','compress.py')})

def challenge2():
    base=two(known()['old'][0])
    older=list(known().values())+[base,new_panel(),[p for _,p in challenge()]]
    panel=[]
    for n in (244,245,246,247,249,250,251,252):
        p=deepcopy(base[92])
        p['id']='pilot'+str(n)
        p['read_price']=[x*n/256 for x in p['read_price']]
        p['latency_price']*=n/256
        p['repair_price']*=n/256
        CTX.validate_public(p)
        panel.append((str(n),p))
    sig=signature([p for k,p in panel])
    assert len(sig)==8
    for old in older:
        assert not signature(old)&sig
    return panel

def propose(name,p):
    old,batch,g,t=target(name,p)
    info=dict(goal=str(g),initial=tag(serial(batch)),cap=len(batch))
    from front import run
    stages,c,logs=run(p,old,batch,g,'edit')
    B,b,ns=stages[-1]
    info.update(incumbent=tag(serial(B)),floor=str(b),arms={})
    reserved=dict(old=old,prior=B)
    if b>=g:
        info['status']='done'
        return info,reserved
    fees=Game(p,retime(p,old)).fees
    if len(B)!=1 or not all(row.path in fees for row in Union(p,batch).table):
        info['status']='outside'
        return info,reserved
    s,ready,j,b=setup(name,p,old,batch,g)
    assert B[0][1]==s.trees[j]
    ok,ev=Ordered(s).fixed(s.A[:,:,:,j],g)
    if ok:
        verify_positive(s,s.A[:,:,:,j],1,ev,g)
        info['status']='confirmed'
        return info,reserved
    high=verify_negative(s,j,ev,g)
    info.update(progress=str(g-high),size=s.n,complete=bool(s.n==s.flow.size()),status='open')
    H=Clean(s,hypotheses(),j)
    init=[prep(*prices(s,c),g) for c in adverse(s,j,g)]
    reserved.update(s=s,ready=ready,j=j,g=g,H=H,init=init,choices={})
    decisions={}
    for arm,ids in [('cached',ready),('new',set(range(s.n)))]:
        trial=optimize(s,ids,ready,[H],j,g,init,'shared')
        data=dict(cert=tag(trial),seen=trial['stats'],eligible=False)
        info['arms'][arm]=data
        if not trial['witness']:
            continue
        x=unpack(s,trial)
        z,data['simplify']=compress(s,x,ready)
        score=H.prices(z)[1]
        assert score==F(trial['envelope'][1]) and H.prices(z)==H.prices(x)
        ok,ev=Ordered(s).fixed(s.costs(z),g,M)
        assert ok
        verify_positive(s,s.costs(z),M,ev,g)
        live=[i for i,v in enumerate(z) if v]
        assert len(live)<=len(batch)
        changes=len(set(live)-ready)
        trained={}
        for mode in ('edit','bp'):
            trained[mode]=[(i,fit(p,s.trees[i],mode) if s.trees[i]!=old else (True,'parent'))
                           for i in live]
        valid=all(a[0] for i,a in trained['edit'])
        bp=all(a[0] for i,a in trained['bp'])
        if arm=='cached':
            assert changes==0
        eligible=valid and changes<=3 and score<=EPS
        data.update(eligible=eligible,public=str(score),writes=changes,plan=[[i,z[i]] for i in live],
                    trained=trained,bp=bp,certificate=tag(ev))
        reserved['choices'][arm]=z
    for arm in ('cached','new'):
        options=['cached'] if arm=='cached' else ['cached','new']
        decisions[arm]=next((k for k in options if info['arms'][k]['eligible']),'base')
    for arm in ('cached','new'):
        u=decisions[arm]
        options=['cached'] if arm=='cached' else ['cached','new']
        decisions[arm+'_hard']=next((k for k in options if info['arms'][k]['eligible']
                                  and F(info['arms'][k]['public'])==0),'base')
        decisions[arm+'_bp']=u if u!='base' and info['arms'][u]['bp'] else 'base'
    info['decisions']=decisions
    return info,reserved

ARMS=('e6','base','cached','new','cached_hard','new_hard','cached_bp','new_bp','veto')

def audit(runs):
    law=auditor()
    cases={}
    plans=[]
    for name,p,info,store in runs:
        allplans={key:store['prior'] for key in ARMS}
        allplans['e6']=singleton(store['old'])
        state=info['status']
        summary=dict(state=state,strict=False,writes=0)
        if state=='open':
            s,j=store['s'],store['j']
            h=Clean(s,law,j)
            ready=store['ready']
            lower=optimize(s,ready,ready,[store['H'],h],j,store['g'],store['init'],'shared')
            z=F(lower['envelope'][0])
            summary.update(strict=z>EPS,lower=str(z),cert=tag(lower),held={})
            for arm,x in store['choices'].items():
                summary['held'][arm]=str(h.prices(x)[1])
            for arm,decision in info['decisions'].items():
                if decision!='base':
                    x=store['choices'][decision]
                    allplans[arm]=s.pack(x)
                    if arm=='new':
                        summary['writes']=info['arms'][decision]['writes']
                        summary['held_ok']=h.prices(x)[1]<=EPS
                        if summary['held_ok']:
                            allplans['veto']=allplans[arm]
            summary['separates']=bool(summary['strict'] and summary.get('held_ok'))
        cases[name]=summary
        plans.append((p,allplans))
    reports={}
    for label,env in (('learned',hypotheses()),('independent',law)):
        tables=[worldscores(p,env,plan) for p,plan in plans]
        result={}
        local={}
        for arm in ARMS:
            vals=[table[arm] for table in tables]
            J=aggregate(vals,None)[0]['J']
            local[arm]=[addition.local(v) for v in vals]
            result[arm]=dict(J=J)
            if arm=='e6':
                continue
            changes=[a-b for a,b in zip(local[arm],local['base'],strict=True)]
            result[arm].update(delta=J-result['base']['J'],worst=min(changes),
                          falls=int(sum(d< -1.e-10 for d in changes)))
            for val,orig,(_,_,info,store) in zip(local[arm],local['e6'],runs,strict=True):
                if info['status']=='open':
                    assert val>=orig+float(F(info['floor']))-1.e-10
            if arm=='veto':
                assert result[arm]['delta']>=-float(EPS)-1.e-10 and min(changes)>=-float(EPS)-1.e-10
        reports[label]=result
    return dict(details=cases,reports=reports)

if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='freeze':
        print(record('pilot_lock.json',lock(),mode))
        sys.exit()
    assert mode in ('run','verify','dev')
    if mode!='dev':
        record('pilot_lock.json',lock(),'verify')
    panel=challenge2() if mode!='dev' else [('dev',dict(challenge())['92-0'])]
    t=clock()
    plans=[]
    decisions={}
    for name,p in panel:
        row,internal=propose(name,p)
        plans.append((name,p,row,internal))
        decisions[name]=row
        print(name,row['status'],row.get('size'),row.get('decisions'),flush=True)
    a=record('pilot_plans.json',dict(law=tag(lock()),panel=tag(panel),policy=decisions),mode)
    print('sealed',a,flush=True)
    t1=clock()
    results=audit(plans)
    t2=clock()
    print(results['details'],flush=True)
    time=dict(search=(t1-t)/1e9,audit=(t2-t1)/1e9)
    if mode=='verify':
        time=read('pilot_time.json')
    results.update(plans=a,time=record('pilot_time.json',time,mode))
    print(time,record('pilot_results.json',results,mode))
