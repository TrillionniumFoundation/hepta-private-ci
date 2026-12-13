"""Independent reachability, analytical control residuals, randomized cases, and gauge."""
from .probe import (np, Cell, Oracle, cyclic, ACT, GAIN, CENTER, DT, EPS,
                    Uncertain, HERE, Path, save)
from .quadratic import plan, search, BOUND
from .single import fan
from .calibrate import recover, X


def reverse_layers(w):
    # Floyd-Warshall on the transposed adjacency convention, independent from search().
    n=len(w)
    d=np.where(w!=0,1,n+1)
    np.fill_diagonal(d,0)
    for i in range(n):
        d=np.minimum(d,d[:,i,None]+d[None,i,:])
    return [np.flatnonzero(d[0]==r) for r in range(n) if np.any(d[0]==r)]


def check_random():
    c=Cell()
    worst=0.;err=0.;queries=0;checked=0;rejected=0
    rng=np.random.default_rng(1515)
    for i in range(30):
        n=4+i%5
        w=rng.uniform(.17,.31,(n,n))*rng.choice([-1,1],(n,n))*(rng.random((n,n))<.25)
        if i%3==0:
            w[:-1,-1]=0.
        if i%3==1:
            w[np.arange(n-1),np.arange(1,n)]=.31
        layers=reverse_layers(w)
        reachable=np.sort(np.concatenate(layers))
        try:
            search(n,Oracle(w,c).noisy(0.,i),c)
        except Uncertain:
            rejected+=1
        a,mask,m,_,d=search(n,Oracle(w,c).noisy(0.,i),c,scale_factor=.25)
        np.testing.assert_equal(np.flatnonzero(mask),reachable)
        assert d==len(layers)-1 and m==n+(n+1)*(len(reachable)-1)
        queries+=m
        worst=max(worst,float(np.max(abs(a[mask]-w[mask]))))
        # Check the nonlinear composition independently, with exact prefix rows and
        # arbitrary unseen rows acting on all reachable and unreachable cells.
        known=np.zeros_like(w)
        for j in range(1,len(layers)):
            ids=layers[j-1]
            known[ids]=w[ids]
            l=plan(known,layers[:j+1],BOUND,.25)
            u=l.controls(known,c,False)
            y=(c.terminal(w,u)-c.base)/c.slope
            gap=l.decode(y,False)-l.response(np.expm1(l.amplitude)*w[layers[j]].T)
            err=max(err,float(np.max(abs(gap))))
            checked+=1
    assert err<1.e-11 and worst<1.e-7
    return queries,worst,err,checked,rejected


def gauge():
    c=Cell()
    a,r,ax,rx=c.model.channels(CENTER)
    df=1-DT*(1+.25*a/(1+a)+GAIN*rx)
    dh=DT*EPS*GAIN*rx
    def sequence(w):
        eye=np.eye(3)
        M=np.block([[df*eye+w,DT*eye],[dh*eye,(1-DT*EPS)*eye]])
        x=np.eye(6)[:,2]
        out=[]
        for _ in range(24):
            out.append(x[0])
            x=M@x
        return np.array(out)
    p=sequence(fan([.7],[-.4]))
    q=sequence(fan([-.35],[.8]))
    np.testing.assert_allclose(p,q,rtol=1.e-13,atol=1.e-13)
    return float(np.max(abs(p-q)))


def joint():
    w=cyclic()
    n=len(w)
    first=np.zeros((2,1,n))
    first[1,0,0]=ACT
    second=np.zeros((2,2,n))
    second[:,0,0]=X[:2]
    rows=[]
    for k in (.00001,.001):
        true=Cell(k)
        for eps in (0.,1.e-8,1.e-5):
            trials=1 if eps==0 else 16
            correct=0
            queries=[];errors=[]
            for seed in range(843,843+trials):
                rng=np.random.default_rng(seed)
                def read(u):
                    return 1.4*true.terminal(w,u)-7.+rng.uniform(-eps,eps,len(u))
                fitted,_,m,c,_=recover(np.r_[read(first),read(second)])
                def sense(u):
                    z=(read(u)-m)/c
                    return z,None,None
                try:
                    guess,seen,count,stats,d=search(n,sense,Cell(fitted))
                except Uncertain:
                    if eps==0:
                        raise
                    continue
                correct+=int(seen.all() and np.array_equal(np.sign(w),np.sign(guess)))
                errors.append(float(np.max(abs(guess-w))))
                queries.append(count+4)
                if eps==0:
                    assert correct and max(errors)<1.e-7 and count+4==75
            rows.append(dict(kappa=k,raw_noise=eps,trials=trials,returned=len(errors),
                             exact_signed_graph=correct,readings_max=max(queries,default=''),
                             worst_error=max(errors,default='')))
    return rows


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    out=p.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    probes,worst,err,count,rejected=check_random()
    save(out/'checks.csv',[dict(graphs=30,rejected_scale1=rejected,scale=.25,readings=probes,max_weight_error=worst,
                                frontiers=count,max_forward_error=err,gauge_error=gauge())])
    save(out/'joint.csv',joint())
    print('checks passed')
