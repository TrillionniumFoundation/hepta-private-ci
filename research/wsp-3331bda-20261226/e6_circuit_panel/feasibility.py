"""Evaluator-only alternate network search. No feasibility by linearization."""
from dual import *
from dense_solver import project


def roles(ref,obs):
    H=design(ref['network'],obs.x)
    slots=[]
    for k,(h,u)in enumerate(zip(H,effective(ref['network']),strict=True)):
        y,r=data(obs.y[k],obs.bits,k)
        gross=np.flatnonzero(abs(h@u-y)>r)
        assert len(gross)==1
        slots.append(int(gross[0]))
    return slots


class Target:
    def __init__(self,ref,obs,k,drop):
        keep=np.arange(51)!=drop
        h=design(ref['network'],[obs.x[k][keep]])[0]
        y,r=data(obs.y[k][keep],obs.bits,k)
        self.h=h
        self.x=lift(obs.x[k][keep])
        self.d=self.x[:,None,:]*(1-h[:,:48,None]**2)
        self.n=np.linalg.qr(h,mode='complete')[0][:,-1]
        self.aligned=np.linalg.pinv(h)
        self.weights=self.aligned@y
        self.issue=float(self.n@y)
        self.tol=float(abs(self.n)@r)
        self.direction=(self.n@np.transpose(self.d,(1,0,2)))*self.weights[:48,None]


def restore_rows(raw,obs,slots):
    H=design(raw['network'],obs.x)
    params=[]
    errors=[]
    for k,(a,drop)in enumerate(zip(H,slots,strict=True)):
        active=np.arange(len(a))!=drop
        h=a[active]
        y,r=data(obs.y[k][active],obs.bits,k)
        null=np.linalg.qr(h,mode='complete')[0][:,-1]
        err=float(null@y/(abs(null)@r))
        rhs=y-err*np.sign(null)*r
        fit=np.linalg.lstsq(h,rhs,rcond=None)[0]
        params.append(fit)
        errors.append(err)
    rebuilt=project(raw['network'],params)
    return reload_cfg(dict(raw,network=rebuilt)),errors


def optimum(ref,info,targets,direction,equal,cut):
    guard,x,y,theta,j,bits=info
    scale=2.**bits
    t=joined(ref['network'])
    moves=[];pot=[]
    for unit,k in enumerate(j):
        used=np.arange(len(x))!=k
        a=x[used]
        b=(y[used,unit]-a@t[unit])*scale
        U,s,V=np.linalg.svd(a,full_matrices=False)
        n=int(sum(s>cut))
        T=V[:n].T/s[:n]
        G=U[:,:n]
        impact=direction[unit]@T
        E=np.asarray([targets[r].direction[unit]@T for r in equal])
        E/=np.maximum(np.linalg.norm(E,axis=1,keepdims=True),1.e-15)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            lp=linprog(-impact/max(np.linalg.norm(impact),1.e-15),
                A_ub=np.vstack((G,-G)),b_ub=np.r_[1.499999+b,1.499999-b],
                A_eq=E,b_eq=np.zeros(len(E)),bounds=(None,None),
                method='highs-ds',options={'threads':1})
        assert lp.success
        moves.append(T@lp.x/scale)
        pot.append(float(impact@lp.x/scale))
    return np.stack(moves),sum(pot)


def check(ref,model,info,obs,panel,old=None):
    _,x,y,theta,j,bits=info
    validate_front(model,x,y,bits)
    w,b,v,d=arrays(model['network'])
    assert np.max(abs(joined(model['network'])))<=1.
    h=np.array([w@r[:85]+b for r in x])
    raw=np.rint(h*2.**bits)-y*2.**bits
    assert np.max(np.sum(abs(raw)>1,axis=0))<=1
    H=design(model['network'],obs.x)
    audited_truth(model['network'],H,obs)
    Q=effective(model['network'])
    z=np.einsum('kij,kj->ki',H,Q)
    z[0]=np.tanh(z[0]*.5)
    delta=np.rint(z*(1<<obs.bits))-obs.y
    assert np.max(np.sum(abs(delta)>1,axis=1))<=1
    # Check the actual masked sensor interface on the retained controls.
    if old is None:old=probes(SEEDS[0],52)
    plans=[]
    for k,rows in enumerate(old):
        allx=inputs(ref,[rows])[0]
        selected=[]
        for xi in obs.x[k]:
            hit=np.flatnonzero(np.all(allx==xi,axis=1))
            assert len(hit)==1
            selected.append(rows[int(hit[0])])
        plans.append(selected)
    true=measure(model,plans,obs.x)
    exact=np.rint(true*(1<<obs.bits))-obs.y
    assert np.array_equal(exact,delta)
    chosen=trace(panel,ref)
    H=design(model['network'],[chosen.x[:,:85]])[0]
    q=H[:,:48]@v.T+d
    b=np.tanh(.5*q[:,3])
    q=np.column_stack((b*0,q[:,:3],-b,b))
    flip=np.argmax(np.where(chosen.legal,q,-np.inf),axis=1)!=chosen.act
    changed=sorted(set(map(int,chosen.world[flip])))
    scores=evaluate(dict(healthy=ref,twin=model),panel)
    assert len(changed)==scores['twin']['plans']
    return dict(changed=changed,front=float(np.max(abs(joined(model['network'])-joined(ref['network'])))),
            head=float(np.max(abs(Q-effective(ref['network'])))),
            coarse=[np.flatnonzero(abs(row)>1).tolist()for row in delta],
            scores=scores,
            digest=sha256(canonical(model['network'])).hexdigest())


def main():
    cfg=make_parent(0)[0]
    q=all_designs(cfg)['early128']
    x=columns(cfg,q)[1]
    index=NAMES.index('abs_uni')
    ref=make_parent(index)[0]
    obs=output(ref,index,probes(SEEDS[0],52))
    front,info=old_front(ref,index,q,x)
    sensor=Projection(*info)
    masks=roles(ref,obs)
    block=plausible(output_frames(sensor,obs),obs)[2]
    y=data(obs.y[2],obs.bits,2)[0]
    omitted=[next(i for i in range(51)if np.array_equal(y[np.arange(51)!=i],f.y))for f in block]
    alternate=next(i for i in omitted if i!=masks[2])
    replacement=masks.copy()
    replacement[2]=alternate
    targets=[Target(ref,obs,k,j)for k,j in enumerate(replacement)]
    r=targets[2]
    print('before',masks,replacement,[(t.issue,t.tol)for t in targets],flush=True)
    direction=np.sign(r.issue)*r.direction
    t0=joined(ref['network'])
    for floor in (1.e-3,1.e-5,1.e-6):
        shift,capacity=optimum(ref,info,targets,direction,[0,1,3],floor)
        factor=min(.9999,abs(r.issue)/capacity)
        cfg=replace(ref,t0+shift*factor)
        alt,errors=restore_rows(cfg,obs,replacement)
        print(floor,capacity,factor,errors,abs(shift*factor).max(),flush=True)
        if max(map(abs,errors))<.9999:
            report=check(ref,alt,info,obs,worlds.sample(SECOND,96,'new-real-front'))
            report.update(source=masks,alternative=replacement,residual=errors,
                          floor=floor,capacity=capacity,issue=r.issue,factor=factor)
            write('divergent.json',report)
            write('alternate.json',{k:v for k,v in report.items()if k!='changed'})
            return


if __name__=='__main__':main()
