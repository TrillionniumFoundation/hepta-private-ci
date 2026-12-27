"""Label-free plans are sealed before any call to assessor()."""
from front import (F,np,tag,serial,clock,singleton,addition,hypotheses,auditor,Counter)
from choose import BUDGETS,choose,threshold,SCALE
from clean import Clean
from sharp import bound

AUDIT=('public','veto','both','point')
ARMS=('base','risk')+tuple(a+str(e) for e in BUDGETS for a in AUDIT)

def sealed(entry):
    info=dict(origin=entry['origin'],status=entry['status'],extra=entry.get('attempt'),
              base=str(entry['base']),goal=str(entry['goal']),
              proposal=tag(serial(entry['batch'])),incumbent=tag(serial(entry['prior'])))
    if entry['active']:
        info.update(choices=entry['blind'],options=tag(entry['candidates']),
                    verified_bp=tag(entry['bp']),ablation=entry['ablation'])
    return info

def inspect_one(entry,law):
    s=entry['s']
    tic=clock()
    H=[entry['public'],Clean(s,law,entry['j'])]
    options=entry['candidates']
    pairs=[[a.prices(z['x']) for a in H] for z in options]
    point=[max(a[0],b[0]) for a,b in pairs]
    shared=[max(a[1],b[1]) for a,b in pairs]
    decisions=dict(base=0,**entry['blind'])
    for t in BUDGETS:
        q=decisions['public'+str(t)]
        decisions['veto'+str(t)]=q if shared[q]<=F(t,100000) else 0
        decisions['both'+str(t)]=choose(options,shared,t)
        decisions['point'+str(t)]=choose(options,point,t)
    for key,j in decisions.items():
        if key not in ('base','risk') and not key.startswith('public'):
            e=int(key[5:]) if key.startswith('point') else int(key[4:])
            assert (point if key.startswith('point') else shared)[j]<=F(e,100000)
    entry['costs']['audit']=clock()-tic
    tic=clock()
    at=[j for j,z in enumerate(options) if z['grid']==SCALE]
    low=bound(s,H,entry['j'],entry['goal'])
    hit=min(point[j] for j in at)
    assert low<=hit
    entry['costs']['lower_bound']=clock()-tic
    proof=dict(support=s.n,complete=bool(s.flow.size()==s.n),
               lower=float(low),positive=low>0,achieved=float(hit),
               uniform=float(min(shared[j] for j in at)),
               hash=tag([str(low),str(hit)]))
    short=[dict(grid=z['grid'],portions=z['k'],writes=z['writes'],parts=z['parts'],
                  point=float(u),shared=float(v),public=float(a[1]),heldout=float(b[1]))
           for z,(a,b),u,v in zip(options,pairs,point,shared,strict=True)]
    entry['held_out_measure']=H[1]
    meta=dict(choices=decisions,dual=proof,menu=short,ablate=entry['ablation'],
              bp=[len(entry['bp']),sum(int(hit) for i,hit,k in entry['bp'])])
    return meta,H,point,shared

def assessor(rows):
    law=auditor()
    details={}
    totals={k:Counter() for k in ARMS}
    scores=[]
    panel=[]
    for name,p,entry in rows:
        panel.append(p)
        a=dict(e6=singleton(entry['old']))
        limits={}
        if entry['active']:
            meta,H,point,shared=inspect_one(entry,law)
            details[name]=meta
            print('proof',name,meta['dual']['lower'],meta['dual']['achieved'],flush=True)
        else:
            details[name]=dict(stage=entry['status'])
        for key in ARMS:
            totals[key]['worlds']+=1
            if entry['active']:
                choice=meta['choices'][key]
                q=entry['candidates'][choice]
                a[key]=entry['s'].pack(q['x'])
                limits[key]=threshold(entry['base'],entry['goal'],q['grid'])
                totals[key]['step']+=int(q['grid']>entry['candidates'][0]['grid'])
                totals[key]['target']+=int(q['grid']==SCALE)
                totals[key]['writes']+=q['writes']
                totals[key]['changed']+=int(bool(choice))
                totals[key]['point_loss']+=int(point[choice]>0)
                totals[key]['threshold_loss']+=int(shared[choice]>0)
                if key.startswith('public'):
                    e=F(int(key[6:]),100000)
                    totals[key]['outside_shared']+=int(shared[choice]>e)
                    totals[key]['outside_point']+=int(point[choice]>e)
            else:
                a[key]=entry['prior']
                limits[key]=entry['base']
                totals[key]['target']+=int(entry['base']>=entry['goal'])
        scores.append((a,limits))
    from schedule_scoring import aggregate,worldscores
    results={}
    for lawname,environment in [('learned',hypotheses()),('independent',law)]:
        worlds=[worldscores(p,environment,plans) for p,(plans,lim) in zip(panel,scores,strict=True)]
        group={}
        vals={}
        for key in ('e6',)+ARMS:
            table=[z[key] for z in worlds]
            metrics,raw,_=aggregate(table,None)
            local=np.array([addition.local(z) for z in table])
            vals[key]=local
            if key!='e6':
                floors=np.array([float(x[key]) for a,x in scores])
                assert (local-vals['e6']>=floors-1.e-10).all()
                assert metrics['J']-group['e6']['J']>=floors.mean()-1.e-10
                change=local-vals['base']
                incumbent=group['base']['J'] if key!='base' else metrics['J']
                metrics.update(change=metrics['J']-incumbent,worst=float(change.min()),
                               losses=int((change< -1.e-10).sum()),mean_floor=float(floors.mean()))
                if key.startswith(('both','veto')):
                    eps=int(key[4:])/1.e5
                    assert metrics['change']>=-eps-1.e-10 and change.min()>=-eps-1.e-10
                if key.startswith('point'):
                    assert change.min()>=-int(key[5:])/1.e5-1.e-10
                for i,(_,_,e) in enumerate(rows):
                    if not e['active']:
                        continue
                    h=e['public'] if lawname=='learned' else e['held_out_measure']
                    x=e['candidates'][details[rows[i][0]]['choices'][key]]['x']
                    assert abs(float(h.metrics(x)[0])-change[i])<1.e-10
            group[key]=metrics
        results[lawname]=group
    return dict(results=results,totals=totals),details
