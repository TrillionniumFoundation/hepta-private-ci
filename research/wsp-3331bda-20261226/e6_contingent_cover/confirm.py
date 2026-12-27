"""A fresh, locked two-coordinate challenge after closing the first five incidents."""
from pool import (np,F,json,HERE,record,sys,tag,clock,Counter,known,digest,
                  worlds,UNIT,serial,search,addition,CLEAN,encoded,Game,retime)
from screen import pins,job,two,signature,MODES
from ablate import remaining
from revisit import Limited,solve_limited,fit
from residual import update
from witness import verify_positive
from ordered import Ordered
from matrix import M
from mix import Union
from copy import deepcopy
from tariffs import guaranteed

SECOND=2012169553
N=64
FILES=('NEXT.md','ablate.py','revisit.py','residual.py','confirm.py','witness.py',
       'scalar.py','revisit.json','residual.json','decisions_edge.json','plans.json')
KEYS=('e6','search','edit_prior','edit','edit_next','bp_prior','bp','bp_next')

def envelope():
    assert digest(HERE/'frozen.json')==tag(pins())
    assert digest(HERE/'plans.json')=='e928b4a946a0a4ce2ad2319d6e023be2304d7628d29c2198309be35e59d8be05'
    return dict(prior=tag(pins()),seed=SECOND,n=N,source={k:digest(HERE/k) for k in FILES})

def new_panel():
    p=known()['old'][0]
    choices=[(key,i,x) for key in worlds.DOMAIN
               for i,x in enumerate(p[key] if type(p[key]) is list else [p[key]])]
    blocked=signature(two(p))
    for prior in known().values():
        blocked|=signature(prior)
    rng=np.random.default_rng(SECOND)
    rows=[]
    while len(rows)<N:
        q=deepcopy(p)
        for z in rng.choice(len(choices),size=2,replace=False):
            k,j,old=choices[z]
            values=[v for v in worlds.DOMAIN[k] if v!=old]
            v=values[int(rng.integers(len(values)))]
            if type(p[k]) is list:
                q[k][j]=v
            else:
                q[k]=v
        sig=signature([q]).pop()
        if sig not in blocked:
            blocked.add(sig)
            q['id']='cover-next-'+str(len(rows))
            rows.append(q)
    assert len(signature(rows))==N
    return rows

def accept(s,mode,x,goal,approved):
    hits=[j for j,d in enumerate(x) if d]
    assert len(hits)<=len(s.batch)
    for j in hits:
        assert j in approved
        if not fit(s.p,s.trees[j],mode)[0]:
            return None,dict(reason='readback')
    plan=s.pack(x)
    common=s.direct(x)
    ok,proof=Ordered(s).fixed(s.costs(x),goal,M)
    if not ok:
        return None,dict(reason='threshold')
    guaranteed_score=verify_positive(s,s.costs(x),M,proof,goal)
    return plan,dict(parts=len(hits),common=str(common),lower=str(guaranteed_score),proof=proof)

def recover(p,old,batch,goal,mode):
    g=Game(p,retime(p,old))
    if not all(a.path in g.fees for a in Union(p,batch).table):
        return None,dict(stage='external')
    s=Limited(p,old,batch)
    notes={}
    try:
        note,_=solve_limited(s,mode,goal)
    except (ValueError,RuntimeError,np.linalg.LinAlgError):
        return None,dict(stage='solver')
    notes['lp']=note
    ids=sorted({j for j,ok,label in note['calls'] if ok})
    assert len(note['calls'])<=len(batch)+24
    for k in ('lp','fixed','upper'):
        if k=='lp':
            if not note['ok']:
                continue
        else:
            note=update(s,ids,goal,len(batch),k)
            notes[k]=note
            if note['result']!='hit':
                continue
        x=[0]*s.n
        for j,q in note['weights']:
            x[j]=q
        plan,details=accept(s,mode,x,goal,ids)
        notes['confirm_'+k]=details
        if plan is not None:
            return plan,dict(stage=k,**notes)
    return None,dict(stage='refused',**notes)

def post():
    initial=json.loads((HERE/'revisit.json').read_text())
    cuts=json.loads((HERE/'residual.json').read_text())
    out=[]
    for i,p,old,batch,goal,count,external in remaining():
        s=Limited(p,old,batch)
        item=dict(i=i,goal=str(goal))
        for mode in MODES:
            r,=[r[mode] for r in initial if r['i']==i]
            allowed={j for j,ok,k in r['calls'] if ok}
            if r['ok']:
                a=r
                k='lp'
            else:
                d,=[q for q in cuts if q['i']==i]
                k=next(k for k in ('fixed','upper') if d[k]['result']=='hit')
                a=d[k]
            x=[0]*s.n
            for j,q in a['weights']:
                x[j]=q
            plan,receipt=accept(s,mode,x,goal,allowed)
            assert plan is not None
            item[mode]=dict(stage=k,receipt=receipt,plan=tag(serial(plan)))
        assert item['edit']['plan']==item['bp']['plan']
        out.append(item)
        print('post',i,k,len(plan),float(F(receipt['common'])-goal),flush=True)
    return out

def study(panel):
    tic=clock()
    assert encoded(MODEL)==CLEAN
    overhead=clock()-tic
    result=[]
    events=[]
    totals=Counter()
    for i,p in enumerate(panel):
        row=job(i,p,'full')
        for m in MODES:
            nxt=m+'_next'
            row['plans'][nxt]=row['plans'][m]
            row['lo'][nxt]=row['lo'][m]
            row['costs'][nxt]=row['costs'][m]
            decision=row['proof'][m]['decision']['stage']
            if decision=='prior':
                continue
            totals[m+'_prior_loss']+=1
            if decision not in ('domain','failed'):
                totals[m+'_first_recovered']+=1
                events.append(dict(i=i,arm=m,stage=decision,at='first'))
                continue
            start=clock()
            old,batch,goal=search(p,'full')
            assert batch==row['plans']['search']
            added,notes=recover(p,old,batch,goal,m)
            if added is not None:
                row['plans'][nxt]=added
                row['lo'][nxt]=int(goal*UNIT//1)
                totals[m+'_second_recovered']+=1
            row['costs'][nxt]+=clock()-start
            assert row['lo'][nxt]>=row['lo'][m]
            row['proof'][nxt]=notes
            n=len(notes.get('lp',{}).get('calls',[]))
            totals[m+'_second_attempts']+=n
            events.append(dict(i=i,arm=m,stage=notes['stage'],at='second',attempts=n,
                 old=len(batch),parts=len(row['plans'][nxt]),ok=added is not None))
        totals['zero']+=row['counts']['zero']
        totals['different']+=int(row['plans']['edit_next']!=row['plans']['bp_next'])
        result.append(row)
        if (i+1)%8==0:
            print('next',i+1,flush=True)
    start=clock()
    assert encoded(MODEL)==CLEAN
    overhead+=clock()-start
    return result,events,totals,overhead

def score(panel,data,law,damage):
    from schedule_scoring import aggregate,worldscores
    env=addition.Flip(law,damage)
    f=damage if damage==.05 else 0.
    cards=[worldscores(dict(p,failure_probability=p['failure_probability']+f),env,t['plans'])
           for p,t in zip(panel,data,strict=True)]
    out={}
    local={}
    values={}
    for k in KEYS:
        table=[h[k] for h in cards]
        m,values[k],_=aggregate(table,None)
        local[k]=np.array([addition.local(t) for t in table])
        d=local[k]-local['e6']
        change=m['J']-out['e6']['J'] if k!='e6' else 0.
        if damage!=1.:
            floors=np.array([r['lo'][k] for r in data])/UNIT
            assert (d>=floors-1.e-10).all() and change>=floors.mean()-1.e-10
        assert (values[k][:,(1,3,4)]<=values['e6'][:,(1,3,4)]+1.e-10).all()
        out[k]=dict(**m,delta=change,losses=int((d< -1.e-10).sum()),worst=float(d.min()))
        if k.endswith('_next'):
            inc=local[k]-local[k[:-5]]
            out[k].update(lost=int((inc< -1.e-10).sum()),won=int((inc>1.e-10).sum()))
    return out

def main(mode):
    assert mode in ('freeze','post','run','verify')
    if mode=='post':
        print(record('post.json',post(),'verify' if (HERE/'post.json').exists() else 'run'))
        return
    if mode=='freeze':
        print(record('next_frozen.json',envelope(),mode))
        return
    key=record('next_frozen.json',envelope(),'verify')
    panel=new_panel()
    data,events,counts,cold=study(panel)
    cols=['search']+list(KEYS[2:])
    costs=dict(cold=cold,columns=cols,ns=[[v['costs'][k] for k in cols] for v in data])
    if mode=='verify':
        costs=json.loads((HERE/'next_cpu.json').read_text())
    assert costs['columns']==cols and len(costs['ns'])==N
    bills={}
    for j,k in enumerate(KEYS[2:],1):
        paid=[v[0]+v[j]+(costs['cold']+N-1)//N for v in costs['ns']]
        a=guaranteed(paid,[F(t['lo'][k],UNIT) for t in data])
        a.update(total_s=sum(paid)/1.e9,search_s=sum(v[0] for v in costs['ns'])/1.e9)
        bills[k]=a
    lock=dict(frozen=key,source=tag(panel),counts=counts,events=events,
              cpu=record('next_cpu.json',costs,mode),
              actions={k:tag([serial(t['plans'][k]) for t in data]) for k in KEYS},
              lower={k:sum(t['lo'][k] for t in data)/(N*UNIT) for k in KEYS},
              proofs=tag([[t['proof'],t['counts'],t['lo']] for t in data]))
    id=record('next_plans.json',lock,mode)
    print('locked',id,counts,lock['lower'],flush=True)
    from edits import OWN
    from experiment import E6 as archive
    laws=dict(learned=OWN,independent=addition.context.load_independent(addition.codec.decode(archive)['nominal_raw'],31))
    result={name:{k:score(panel,data,law,q) for k,q in
            [('clean',0.),('wide',.05),('reverse',1.)]} for name,law in laws.items()}
    print(record('next_score.json',dict(plans=id,score=result,prices=bills),mode))

if __name__=='__main__':
    main(sys.argv[1])
