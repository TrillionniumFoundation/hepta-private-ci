"""After the freeze. Check actual LP-only hits and perturbed rollout, without reselecting."""
from front import (F,np,read,tag,record,sys,clock,addition,hypotheses,auditor,
                 singleton,run,serial,M,Ordered,verify_positive,verify_negative)
from panels import versions,challenge,target
from evaluate import sealed
from choose import plan_public,threshold
from cascade import solve
from schedule_scoring import worldscores,aggregate

ARMS=('base','risk','both0','public10','veto10','both10','both100','both1000')

def raw(s,ids,goal):
    lower,x,note=solve(s,ids)
    count=sum(int(v>0) for v in x)
    assert all(j in ids for j,d in enumerate(x) if d)
    ok,cert=Ordered(s).fixed(s.costs(x),goal,M)
    if ok:
        verify_positive(s,s.costs(x),M,cert,goal)
    else:
        assert F(cert['upper'])<goal
    return dict(common=bool(lower>=goal),hit=bool(ok and count<=len(s.batch)),parts=count)

def verify_choices():
    assert versions()==read('lock.json')
    snapshots=read('choices_new.json')
    panel=challenge()
    assert tag(panel)==snapshots['ids']
    runs=[]
    pure={}
    for (name,p),(code,locked) in zip(panel,snapshots['decisions'],strict=True):
        assert name==code
        old,batch,goal,t=target(name,p)
        e=plan_public(p,old,batch,goal,t)
        assert tag(sealed(e))==tag(locked)
        s=e['s']
        prior,counts,logs=run(p,old,batch,goal,'edit')
        assert tag(logs)==e['origin']
        passed={r['tree'] for r in logs['entries'] if r['original'] and r['rows'][-1]['ok']}
        ids={s.idx[a] for w,a in batch if a==old or tag(serial(singleton(a))) in passed}
        pure[name]=raw(s,ids,goal)
        assert not pure[name]['hit'] or e['ablation']['cached']['lp']
        runs.append((name,p,e))
        print(name,pure[name],flush=True)
    return runs,pure

def stress(runs):
    options={}
    for j in range(3):
        book=read('menu_new_'+str(j)+'.json')
        assert tag(book)==read('scores_new.json')['frontier'][j]
        options.update(book)
    cases=[]
    for name,p,e in runs:
        plans={'e6':singleton(e['old'])}
        floors={}
        for key in ARMS:
            idx=options[name]['choices'][key]
            z=e['candidates'][idx]
            floors[key]=float(threshold(e['base'],e['goal'],z['grid']))
            plans[key]=e['s'].pack(z['x'])
        cases.append((p,plans,floors))
    out={}
    for tag_l,law in [('learned',hypotheses()),('independent',auditor())]:
        out[tag_l]={}
        for mode,x,f in (('none',0.,0.),('both05',.05,.05),('invert',1.,0.)):
            ev=addition.Flip(law,x)
            tables=[worldscores(dict(p,failure_probability=p['failure_probability']+f),ev,plans)
                    for p,plans,_ in cases]
            J={}
            local={}
            rows={}
            for k in ('e6',)+ARMS:
                data=[table[k] for table in tables]
                J[k]=aggregate(data,None)[0]['J']
                local[k]=np.array([addition.local(row) for row in data])
                if mode=='none':
                    assert J[k]==read('scores_new.json')['results'][tag_l][k]['J']
                if k=='e6':
                    continue
                values=local[k]-local['e6']
                floor=np.array([d[k] for p,plans,d in cases])
                if mode!='invert':
                    assert min(values-floor)>=-1.e-10
                delta=local[k]-local['base']
                rows[k]=dict(J=J[k],base=J[k]-J['base'],gain=J[k]-J['e6'],
                            min_world=float(min(values)),worst=float(min(delta)),
                            falls=int(sum(delta< -1.e-10)),missed=int(sum(values-floor< -1.e-10)))
            out[tag_l][mode]=rows
            print(tag_l,mode,rows['risk'],flush=True)
    return out

if __name__=='__main__':
    t=clock()
    runs,plain=verify_choices()
    t1=clock()
    result=stress(runs)
    print('CPU s',(t1-t)/1e9,(clock()-t1)/1e9)
    print(record('stress.json',dict(lp=plain,conditions=result),sys.argv[1]))
