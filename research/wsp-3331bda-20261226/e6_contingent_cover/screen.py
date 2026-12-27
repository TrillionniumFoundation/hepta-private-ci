"""Pre-register, replay, commit actions, then separately integrate nominal and perturbed kernels."""
from pool import (np,F,sys,ROOT,HERE,REF,digest,known,memory,tag,worlds,orbit,
                   incidents,version,record,json,serial,clock,Counter,encoded,MODEL,
                   CLEAN,UNIT,addition)
from deploy import ARMS,MODES,job
from tariffs import guaranteed
from copy import deepcopy

N=512
SEED=2012169253
EDGE=2012169353
CHALLENGE=96
FILES=('PROTOCOL.md','selection.json','pool.py','mix.py','matrix.py','ordered.py',
        'cascade.py','rounds.py','deploy.py','screen.py')
PAID=ARMS[2:]

def pins():
    return dict(n=N,seed=SEED,challenge=CHALLENGE,edge=EDGE,
        prior=tag(memory()),version=tag(version()),files={k:digest(HERE/k) for k in FILES})

def signature(rows):
    return {tag({k:p[k] for k in worlds.DOMAIN}) for p in rows}

def two(p):
    choices=[(key,i,x) for key in worlds.DOMAIN
               for i,x in enumerate(p[key] if type(p[key]) is list else [p[key]])]
    rng=np.random.default_rng(EDGE)
    rows=[]
    used=set()
    while len(rows)<CHALLENGE:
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
        if sig not in used:
            used.add(sig)
            q['id']='inverse-two-'+str(len(rows))
            rows.append(q)
    return rows

def source(dev):
    selected=[(group,i,p) for group,i,p,*_ in incidents()]
    assert len(selected)==15
    out={'history':selected}
    if dev:
        return out
    obs=worlds.sample(SEED,N,'cover')
    edge=two(known()['old'][0])
    sig=signature(obs+edge)
    assert len(sig)==N+CHALLENGE
    for group,panel in known().items():
        assert not sig&signature(panel)
    for seed,n in [(123151,60),(2012168753,512),(2012168853,512),(2012168953,512),
                   (2012169053,512),(64903751821,2048),(773019152,2048)]:
        assert not sig&signature(worlds.sample(seed,n,'exclude'))
    out['edge']=[('near',i,p) for i,p in enumerate(edge)]
    for name,shift in [('iid',False),('stress',True)]:
        out[name]=[(name,i,next(orbit(p,shift))) for i,p in enumerate(obs)]
    return out

def formed(panel,label,mode):
    data=[]
    counts=Counter()
    brief=[]
    tic=clock()
    assert encoded(MODEL)==CLEAN
    parent=clock()-tic
    for k,(group,i,p) in enumerate(panel):
        t=job(i,p,'full' if group=='near' else 'quick')
        counts.update(t['counts'])
        data.append(t)
        if t['counts']['edit_lost'] or t['counts']['bp_lost']:
            note=dict(group=group,i=i,lo=t['lo'])
            for a in MODES:
                d=t['proof'][a]['decision']
                note[a]=dict(stage=d['stage'],n=len(t['plans'][a]),
                    same=t['plans'][a]==t['plans'][a+'_prior'],
                    shots=len(d.get('extra',[])),
                    accepted=sum(int(row['ok']) for row in d.get('extra',[])))
            brief.append(note)
        if (k+1)%64==0:
            print('planned',label,k+1,flush=True)
    tic=clock()
    assert encoded(MODEL)==CLEAN
    parent+=clock()-tic
    n=len(panel)
    file='cost_'+label+'.json'
    cols=('search',)+PAID
    cost=dict(cold=parent,columns=list(cols),times=[[row['costs'][c] for c in cols] for row in data])
    if mode=='verify':
        cost=json.loads((HERE/file).read_text())
    ref=record(file,cost,mode)
    assert cost['columns']==list(cols) and len(cost['times'])==n
    prices={}
    for j,k in enumerate(PAID,1):
        tt=[v[0]+v[j]+(cost['cold']+n-1)//n for v in cost['times']]
        a=guaranteed(tt,[F(q['lo'][k],UNIT) for q in data])
        a.update(total_s=sum(tt)/1.e9,search_s=sum(v[0] for v in cost['times'])/1.e9)
        prices[k]=a
    lower={a:sum(t['lo'][a] for t in data)/(UNIT*n) for a in ARMS}
    print(label,n,lower,'edit',counts['edit_recovered'],counts['edit_lost'],
          'bp',counts['bp_recovered'],counts['bp_lost'],flush=True)
    seal=dict(n=n,source=tag(panel),costs=ref,counts=counts,lower=lower,
           actions={a:tag([serial(t['plans'][a]) for t in data]) for a in ARMS},
           proof=tag([[t['proof'],t['lo'],t['counts']] for t in data]),
           decisions=record('decisions_'+label+'.json',brief,mode))
    return seal,data,prices

def score(panel,rows,law,flip):
    from schedule_scoring import aggregate,worldscores
    env=addition.Flip(law,flip)
    f=flip if flip==.05 else 0.
    results=[worldscores(dict(p,failure_probability=p['failure_probability']+f),env,t['plans'])
             for p,t in zip(panel,rows,strict=True)]
    out={}
    local={}
    counters={}
    for k in ARMS:
        data=[q[k] for q in results]
        m,values,_=aggregate(data,None)
        counters[k]=values
        local[k]=np.asarray([addition.local(x) for x in data])
        d=local[k]-local['e6']
        diff=m['J']-out['e6']['J'] if k!='e6' else 0.
        if flip!=1.:
            thresholds=np.asarray([t['lo'][k] for t in rows])/UNIT
            assert (d>=thresholds-1.e-10).all() and diff>=thresholds.mean()-1.e-10
        assert (values[:,(1,3,4)]<=counters['e6'][:,(1,3,4)]+1.e-10).all()
        out[k]=dict(**m,dJ=diff,worst=float(d.min()),losses=int((d< -1.e-10).sum()),
                    zero=int((abs(d)<=1.e-10).sum()))
        if k in MODES:
            b=local[k+'_prior']
            out[k].update(base_lost=int((local[k]<b-1.e-10).sum()),
                          base_won=int((local[k]>b+1.e-10).sum()))
    return out



def main(mode):
    assert mode in ('freeze','run','dev','verify')
    if mode=='freeze':
        print(record('frozen.json',pins(),mode))
        return
    env=record('frozen.json',pins(),'dev' if mode=='dev' else 'verify')
    panels=source(mode=='dev')
    tables={}
    plans={}
    bills={}
    for name,panel in panels.items():
        plans[name],tables[name],bills[name]=formed(panel,name,mode)
    token=record('plans.json',dict(frozen=env,panels=plans),mode)
    print('sealed',token,flush=True)
    from edits import OWN
    from experiment import E6 as archive
    laws=dict(learned=OWN,independent=addition.context.load_independent(addition.codec.decode(archive)['nominal_raw'],31))
    for name,panel in panels.items():
        results={}
        pp=[p for group,i,p in panel]
        for k,law in laws.items():
            results[k]={q:score(pp,tables[name],law,f) for q,f in
                        [('clean',0.),('wide',.05),('reverse',1.)]}
        print(name,record('score_'+name+'.json',dict(seal=token,price=bills[name],score=results),mode),
              results['learned']['clean']['edit']['dJ'],flush=True)

if __name__=='__main__':
    main(sys.argv[1])
