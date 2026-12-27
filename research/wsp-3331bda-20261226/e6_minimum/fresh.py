"""Stress the frozen six positions on new, intentionally related public schedules."""
from core import *
from budget import propose
from task import context,codec
from rescue import secants,subset,joint_sqp
from search import discover,solve_hidden,tune
from upper import public_witness,discover_without_gradients
from schedule_scoring import aggregate,worldscores

SEED=491783011
N=160
METHODS=('old','direct','gradient','random','wide_direct','wide_gradient')
FILES=('CONFIRM.md','fresh.py','core.py','upper.py','search.py','certify_lower.py','bound.cpp',
       '../e6_multiread/reduced.py','../e6_multiread/rescue.py','../e6_multiread/misses.json')


def panels_new():
    ref,_,_=get()
    rng=np.random.default_rng(SEED)
    shifts=worlds.sample(SEED+1,N,'shifted')
    close=[]
    shifted=[]
    for j,s in enumerate(shifts):
        p=dict(ref,id=f'directed/{j}',read_price=rng.uniform(.007,.013,6).tolist(),
               repair_price=float(rng.uniform(.007,.013)),
               latency_price=float(rng.uniform(.004,.006)),
               failure_probability=float(rng.uniform(.22,.28)),
               reliability=(np.asarray(ref['reliability'])+rng.uniform(-.01,.01,6)).tolist())
        close.append(p)
        shifted.append(dict(p,id=f'shifted/{j}',prior_distance=s['prior_distance'],
             drive=p['drive'][:4]+s['drive'][4:],duration=p['duration'][:4]+s['duration'][4:]))
    return dict(near=close,late=shifted)


def sign_screen(p,t):
    states,_,_=check(p,t)
    A=np.stack([(2*int(r.q)-1)*inputs(p,states[r.path],BASE.predict(p,states[r.path])) for r in t])
    m=propose(A)
    assert max(abs(O[3]))+R<16
    v=[sum(k*F(A[j,i]) for j,k in m) for i in range(49)]
    den=sum(z*z for z in v)
    deficit=-sum(z*F(w) for z,w in zip(v,O[3],strict=True))-F(sum(k for j,k in m),2**26)
    if not den or deficit<=0:
        return None,m
    lower=deficit*deficit/den
    return lower,m


def signature(t):
    return tuple((r.path,r.q) for r in t)


def scores(panel,items,law):
    if not items:
        return {}
    rows=[worldscores(panel[j],law,batches) for j,batches in items]
    report={}
    prior,base,_=aggregate([r['e6'] for r in rows],None)
    for k in rows[0]:
        val,x,_=aggregate([r[k] for r in rows],None)
        report[k]=dict(J=val['J'],delta={h:v-prior[h] for h,v in val.items()},
                       mean_drop=int(np.sum(x[:,0]-base[:,0]<-1.e-11)))
    return report


def individual(p,new,base,slots,init,random):
    c=features(p,new)
    coords=[divmod(i,86) for i in slots]
    assert len(slots)==len(set(slots))==6
    direct,w,_=tune(c,slots,init)
    grad,r=sqp(c,coords)
    rnd,g=sqp(c,random)
    assert r.nfev<=2048 and g.nfev<=2048
    results={}
    results['old']=(base,{})
    results['direct']=(direct,{})
    results['gradient']=(grad,dict(calls=int(r.nfev),status=int(r.status)))
    results['random']=(rnd,dict(calls=int(g.nfev),status=int(g.status)))
    for method,key in [('wide_direct','direct'),('wide_gradient','gradient')]:
        current=results[key][0]
        if public_witness(p,new,current):
            results[method]=(current,dict(expanded=False))
        else:
            if method=='wide_direct':
                trial,r=secants(p,new,c,4324,subset([0,8,80]))
            else:
                trial,r=joint_sqp(p,new,c,(0,8,80))
            results[method]=(trial,dict(expanded=True,note=r))
    return results


def panel_report(panel,reference,base,slots,init):
    counts=Counter()
    stamp=[]
    chosen=[]
    tables=[]
    active=[]
    rng=np.random.default_rng(SEED+2)
    for j,p in enumerate(panel):
        random=[divmod(int(a),86) for a in rng.choice(4128,6,replace=False)]
        arms,_=plan(p)
        batch=arms['reduced']
        counts['all']+=1
        if len(batch)!=1:
            counts['mixed']+=1
            stamp.append([tag(p),'mixed'])
            continue
        t=batch[0][1]
        counts['deterministic']+=1
        if batch==arms['e6']:
            counts['identity']+=1
        same=signature(t)==signature(reference)
        counts['same_tree']+=int(same)
        lower,m=sign_screen(p,t)
        row=[p,serial(batch),str(lower),m]
        if lower is None or lower<=F(25,64):
            stamp.append(tag(row))
            continue
        assert batch!=arms['e6']
        counts['hard']+=1
        counts['changed_M']+=int(batch!=arms['one'])
        if same:
            counts['hard_same_tree']+=1
            active.append(j)
        entries=individual(p,t,base,slots,init,random)
        plans=dict(e6=arms['e6'],M=batch)
        rec=dict(index=j,lower=float(np.sqrt(float(lower))),same=same,
                 signature=tag(serial(batch)),multipliers=m)
        for k in METHODS:
            x,note=entries[k]
            proof=None if x is None else public_witness(p,t,x)
            if proof:
                counts[k]+=1
            counts[k+'_expanded']+=int(note.get('expanded',False))
            rec[k]=None if x is None else float(np.linalg.norm(x))
            if proof:
                rec[k+'_ok']=True
            row.extend([note,proof])
            plans[k]=batch if proof else arms['e6']
        stamp.append(tag(row))
        chosen.append(rec)
        tables.append((j,plans))
    return tables,dict(counts=dict(counts),seal=tag(stamp),cases=chosen,
                       first=active[0] if active else None)


def hash_all():
    return {f:digest(HERE/f) for f in FILES}


def main():
    inputs=hash_all()
    assert inputs==json.loads((HERE/'frozen.json').read_bytes())
    p,t,c=get()
    base,slots,init,info=discover_without_gradients(c)
    assert public_witness(p,t,base)
    panels=panels_new()
    identify=lambda row:tag([row[k] for k in sorted(worlds.DOMAIN)])
    reports={}
    tables={}
    for key,group in panels.items():
        assert len({identify(p)}|set(map(identify,group)))==N+1
        tables[key],reports[key]=panel_report(group,t,base,slots,init)
        print(key,reports[key]['counts'],file=sys.stderr,flush=True)
    seal=tag([inputs,reports])
    print('seal',seal,file=sys.stderr,flush=True)
    from experiment import E6 as archive,OWN
    other=context.load_independent(codec.decode(archive)['nominal_raw'],31)
    for k,group in panels.items():
        for label,law in [('learned',OWN),('independent',other)]:
            reports[k][label]=scores(group,tables[k],law)
    common=sum(identify(x)==identify(y) for x,y in zip(*panels.values(),strict=True))
    return dict(n=N,seed=SEED,source=inputs,seal=seal,common=common,results=reports)


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True,allow_nan=False))
