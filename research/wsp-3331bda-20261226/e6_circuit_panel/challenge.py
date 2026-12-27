from feasibility import *


def fit_optimal(model,obs,drops,x,orient=1):
    H=design(model['network'],obs.x)
    point=design(model['network'],[[x[:85]]])[0,0]
    weights=[];issues=[];contribution=[]
    for k,(h,drop)in enumerate(zip(H,drops,strict=True)):
        active=np.arange(len(h))!=drop
        a=h[active]
        y,r=data(obs.y[k][active],obs.bits,k)
        r*=.9999
        n=np.linalg.qr(a,mode='complete')[0][:,-1]
        sign=orient*[0.,-2.,1.,0.][k]
        costs=sign*(point@np.linalg.pinv(a))*r
        issues.append(float((n@y)/(abs(n)@r)))
        if sign and abs(issues[-1])<=1.:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',OptimizeWarning)
                lp=linprog(-costs*1.e7,A_eq=(n*r*1.e7)[None,:],b_eq=[-n@y*1.e7],
                           bounds=(-1.,1.),method='highs-ds',options={'threads':1})
            assert lp.success
            u=lp.x
        else:u=-np.sign(n)*issues[-1]
        contribution.append(float(costs@u))
        weights.append(np.linalg.lstsq(a,y+u*r,rcond=None)[0])
    margin=float(point@(2*weights[1]-weights[2]))
    candidate=reload_cfg(dict(model,network=project(model['network'],weights)))
    return candidate,margin,issues,contribution


def tilt(cfg,obs,info,t,idx=310):
    masks=roles(cfg,obs)
    tg=[Target(cfg,obs,k,j)for k,j in enumerate(masks)]
    xy=t.x[idx];hh=design(cfg['network'],[[xy[:85]]])[0,0]
    v=effective(cfg['network'])
    d=np.outer(1-hh[:-1]**2,xy)
    dr=np.zeros((48,86))
    for k,f in ((1,-2),(2,1)):
        c=tg[k];la=hh@c.aligned
        dr+=f*(d-la@np.transpose(c.d,(1,0,2)))*v[k,:48,None]
    return tg,dr,masks


def main():
    i=NAMES.index('anchor_occ')
    cfg=make_parent(i)[0]
    q=all_designs(cfg)['early128'];x=columns(cfg,q)[1]
    front,info=old_front(cfg,i,q,x)
    obs=output(cfg,i,probes(SEEDS[0],52))
    panel=worlds.sample(SECOND,96,'new-real-front')
    t=trace(panel,head(front,obs))
    tg,dr,masks=tilt(cfg,obs,info,t)
    original=joined(cfg['network'])
    # Development checks at 1e-3, 1e-5 and 1e-6 exposed a feasible move.
    import copy
    system=copy.deepcopy(tg)
    for target in system:target.direction*=0
    delta,capacity=optimum(cfg,info,system,dr,range(4),1.e-6)
    model=replace(cfg,original+.9999*delta)
    alt,gap,miss,impact=fit_optimal(model,obs,masks,t.x[310])
    assert max(map(abs,miss))<1 and gap<0
    h=design(cfg['network'],[[t.x[310,:85]]])[0,0]
    u=effective(cfg['network'])
    report=check(cfg,alt,info,obs,panel)
    write('border.json',dict(**report,source=masks,capacity=capacity,
       state=310,world=int(t.world[310]),relative=miss,contribution=impact,
       before=float(h@(2*u[1]-u[2])),after=gap))


if __name__=='__main__':main()
