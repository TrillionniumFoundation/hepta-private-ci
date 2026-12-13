"""Compare active derivatives to the reference and to independent branch revaluations."""
import sys
from tempfile import TemporaryDirectory
import json
import numpy as np
from bench import Native,sweeps,cases,header,HERE
from recourse import bits,product_prob,derivative,second_table


def direct(tab,h,policy):
    # Keep the native decisions fixed and integrate all histories, including zero-mass paths.
    e,m,l,p,q=tab
    s=np.array(policy['S'])
    b=bits(h)
    taken=(np.array(policy['T'])[:,None]>>s)&1
    loc=np.where(taken)[1].reshape(len(b),4)
    t=s[loc]
    g=np.take_along_axis(b,loc,axis=1)
    a=np.array(policy['actions']).reshape(len(b),16,1)//np.array([512,64,8,1])%8
    tail=l[t[:,None,:],g[:,None,:],bits(4),a].sum(2)
    v=(tail*product_prob(q[t,g])).sum(1)+(m[s,b]*(1-taken)).sum(1)
    return float(e.sum()-e[s].sum()+product_prob(p[s])@v)


def assess(native,name,tab,prices,h,cap):
    e,m,l,p,q=tab
    text=header(tab,prices,h,cap)
    plan=native.call('SOLVE '+text)[0]
    native_grad=native.call('GRAD '+text)[0]
    assert plan['finished'] and native_grad['finished']
    assert plan['S']==native_grad['S'] and plan['value']==native_grad['value']
    g=[np.array(v) for v in native_grad['gradient']]
    value=direct(tab,h,plan)
    assert abs(plan['value']-value)<1.e-10
    ref=derivative(*tab,dict(S=np.array(plan['S']),value=value,T_table=second_table(m,l,q,cap)),cap)
    errs=[float(np.abs(a-b).max()) for a,b in zip(g,ref,strict=True)]
    assert max(errs)<1e-10
    assert abs(sum(a.sum() for a in g[:3])-len(e))<1e-10
    assert abs(sum((a*b).sum() for a,b in zip(g[:3],tab[:3],strict=True))-value)<1e-10
    rng=np.random.default_rng(34566)
    delta=1.e-6
    finite=0.
    optimal=0.
    settled=[]
    first_switches=[]
    gap=[]
    for _ in range(6):
        d=[rng.uniform(-1,1,v.shape) for v in tab]
        for i in (3,4):
            d[i]*=np.minimum(tab[i],1-tab[i])
        plus,minus=[tuple(x+sign*delta*u for x,u in zip(tab,d,strict=True)) for sign in (1,-1)]
        expected=sum((u*v).sum() for u,v in zip(d,g,strict=True))
        slope=(direct(plus,h,plan)-direct(minus,h,plan))/(2*delta)
        finite=max(finite,float(abs(slope-expected)))
        # Reoptimisation can change an active mask for a finite step. Keep the
        # original discrepancy, then separately test derivatives on stable branches.
        for scale in (1.,.125,.015625,.001953125):
            step=delta*scale
            adjusted=[tuple(x+sign*step*u for x,u in zip(tab,d,strict=True)) for sign in (1,-1)]
            candidates=[native.call('SOLVE '+header(t,prices,h,cap))[0] for t in adjusted]
            values=[v['value'] for v in candidates]
            moved=any(v[k]!=plan[k] for k in ('S','T','actions') for v in candidates)
            err=float(abs((values[0]-values[1])/(2*step)-expected))
            if scale==1:
                optimal=max(optimal,err)
                first_switches.append(int(moved))
                # A minimizer's active function gives a two-sided upper envelope.
                gap.extend(float(direct(t,h,plan)-v) for t,v in zip(adjusted,values,strict=True))
            if not moved:
                assert err<1e-8+4e-14/step
                settled.append([step,err])
                break
    assert finite<1e-7 and min(gap)>-1e-10
    if name=='ties':
        assert not settled and sum(first_switches)==6
    edge=[]
    for k in (3,4):
        for idx in zip(*np.where((tab[k]==0)|(tab[k]==1)),strict=True):
            moved=[x.copy() for x in tab]
            step=delta if tab[k][idx]==0 else -delta
            moved[k][idx]+=step
            edge.append(float(abs((direct(moved,h,plan)-value)/step-g[k][idx])))
    assert max(edge,default=0)<1e-7
    return dict(coordinates=sum(v.size for v in g),errors=errs,active_finite=finite,
                reoptimized_finite=optimal,switched_at_first=sum(first_switches),
                min_active_slack=min(gap),max_active_slack=max(gap),stable_directions=len(settled),
                stable_max=max((v[1] for v in settled),default=None),
                min_stable_step=min((v[0] for v in settled),default=None),
                boundary=len(edge),one_sided_max=max(edge,default=0),gradient_ns=native_grad['grad_ns'])


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    with TemporaryDirectory() as root:
        engine=Native(root)
        try:
            rng=np.random.default_rng(51279)
            sweeps(rng,engine)
            results={name:assess(engine,name,*params) for name,*params in cases(rng)
                     if name in ('frozen','stress','ties','sweep6','capacity4','capacity1220','round_left','round_right')}
        finally:
            engine.close()
    if '--emit' in sys.argv:
        print(json.dumps(results,indent=1,allow_nan=False))
    else:
        saved=json.loads((HERE/'gradient.json').read_text())
        assert set(results)==set(saved)
        assert all(v['coordinates']==saved[k]['coordinates'] for k,v in results.items())
        print('rank_native / active, boundary and reoptimized derivatives passed',len(results))
