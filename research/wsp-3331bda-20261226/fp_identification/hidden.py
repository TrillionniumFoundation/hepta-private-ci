"""Activation-only follow-up. The inference routines accept only the selected target scalars."""
from inverse import np, lift, quotient, LOW, HIGH, TOL
from scipy.linalg import qr
from scipy.optimize import least_squares
SIZE=np.array([128.,.05,.10,1.,.25,.25,.03])
HOLD=11*48+43
SEED=81397451


def secants(design,x):
    """Compute candidate selection and the initial inverse with the same simulated probes."""
    h=.0005
    cols=[]
    for j in range(7):
        delta=h*SIZE[j]
        plus=x.copy()
        minus=x.copy()
        plus[j]+=delta
        minus[j]-=delta
        cols.append(((design.predict(plus)-design.predict(minus))/(2*h)).ravel())
    return np.column_stack(cols)


def select(matrix):
    allowed=np.delete(np.arange(len(matrix)),HOLD)
    _,_,order=qr(matrix[allowed].T,pivoting=True,mode='economic')
    chosen=allowed[order[:7]]
    s=np.linalg.svd(matrix[chosen],compute_uv=False)
    if s[-1]<1e-10:
        raise ValueError('insufficient excitation')
    return chosen,float(s[-1])


def feasible(x):
    try:
        lift(x)
    except (ValueError,ArithmeticError):
        return False
    return True


def delta(jac,residual):
    return np.linalg.solve(jac,-residual)


def quasi(design,x0,chosen,readings,initial):
    """Broyden's first update with a backtracking trial and at most two restarts."""
    x=x0.copy()
    A=initial.copy()
    fx=design.predict(x).ravel()[chosen]-readings
    calls=1
    reset=0
    improvements=0
    for _ in range(64):
        if np.max(abs(fx))<1e-13:
            break
        updated=False
        try:
            step=delta(A,fx)
        except np.linalg.LinAlgError:
            step=None
        if step is not None:
            for power in range(8):
                d=step/(2**power)
                z=x+d*SIZE
                if not feasible(z):
                    continue
                fz=design.predict(z).ravel()[chosen]-readings
                calls+=1
                if fz@fz<fx@fx and d@d>0:
                    A+=np.outer(fz-fx-A@d,d)/(d@d)
                    x,fx=z,fz
                    improvements+=1
                    updated=True
                    break
        if not updated:
            if reset==2:
                break
            reset+=1
            A=secants(design,x)[chosen]
            calls+=14
    return x,dict(calls=calls,restarts=reset,steps=improvements)


def nonlinear(design,x0,chosen,readings):
    best=np.inf
    calls=0
    candidate=None
    for init in (x0,np.array([80.,.5,.5,1.,0.,0.,.09])):
        state=[None,None]
        def value(x):
            if state[0] is None or not np.array_equal(x,state[0]):
                h,_,dh,_=design.predict(x,True)
                state[:]=x.copy(),(h.ravel()[chosen]-readings,dh.reshape(-1,7)[chosen])
            return state[1]
        opt=least_squares(lambda x:value(x)[0],init,jac=lambda x:value(x)[1],bounds=(LOW,HIGH),
                          method='trf',x_scale=SIZE,max_nfev=64,ftol=1e-14,xtol=1e-14,gtol=1e-14)
        calls+=int(opt.nfev)
        if opt.cost<best and feasible(opt.x):
            best=opt.cost
            candidate=opt.x.copy()
    return candidate,dict(calls=calls)


def recover(design,draft,oracle):
    matrix=secants(design,draft)
    taps,smin=select(matrix)
    y=np.array([oracle(int(idx)) for idx in taps])
    if not np.isfinite(y).all() or np.any(abs(y)>1):
        raise ValueError('invalid hidden readings')
    A=matrix[taps]
    residual=design.predict(draft).ravel()[taps]-y
    linear=draft+SIZE*delta(A,residual)
    # All three solutions are frozen before asking for the held-out activation.
    options={'linear':(linear,dict(calls=1)),'broyden':quasi(design,draft,taps,y,A),
             'gradient2':nonlinear(design,draft,taps,y)}
    hold=oracle(HOLD)
    records={}
    for name,(x,event) in options.items():
        ok=x is not None and feasible(x)
        if ok:
            predicted=design.predict(x).ravel()
            fit=float(np.max(abs(predicted[taps]-y)))
            gap=float(abs(predicted[HOLD]-hold))
        else:
            fit=gap=None
        records[name]=dict(**event,feasible=ok,fit=fit,guard=gap,
                           accepted=bool(ok and max(fit,gap)<TOL))
    return dict(taps=taps.tolist(),smin=smin,methods=records),options


def execute():
    # Only in the harness are originals or ground-truth tables accessible.
    from bench import (DRAFT,g,BASE,prompts,roots,rebuild,hidden,table_error,stats,
                       meta,sha256,peak,digest,HERE,activation)
    assert digest(HERE/'HIDDEN.md')=='a843ba8377be8012b96f68ab8d6dd2f40dc104ff1c872036089f926b623432ad'
    rng=np.random.default_rng(SEED)
    cases=prompts()
    design=roots(cases,BASE['network'])
    def random_target():
        b,sd,gain,drift,l,h,r,w=rng.uniform([.94,.45,-.42,-.1,-.2,-.2,.5,.075],
                                            [1.06,.7,.42,.1,.2,.2,1.75,.115])
        k=256*(sd/b)**2
        return rebuild(BASE,[k,.5+8*drift/(b*k),.5+8*(gain+drift)/(b*k),r,l,h,w],b)
    targets=[BASE]+[random_target() for _ in range(16)]
    groups={'small':[],'far':[]}
    for target in targets:
        truth=quotient(target['core']['raw'])
        while True:
            small=truth+SIZE*rng.uniform(-.02,.02,7)
            if feasible(small):
                break
        for label,draft in [('small',small),('far',DRAFT)]:
            reads=[]
            def oracle(index):
                assert index not in reads
                reads.append(index)
                return hidden(target,cases,divmod(index,48))
            row,options=recover(design,draft,oracle)
            assert reads==row['taps']+[HOLD]
            row['baseline']=table_error(draft,target)
            for name,(x,_) in options.items():
                r=row['methods'][name]
                error=table_error(x,target) if r['feasible'] else None
                r.update(error=error,restored=bool(error is not None and error<TOL))
            groups[label].append(row)
    metrics={}
    for label,rows in groups.items():
        arms={}
        for name in rows[0]['methods']:
            a=[r['methods'][name] for r in rows[1:]]
            feasible_rows=[r for r in a if r['feasible']]
            arms[name]=dict(n=len(a),feasible=len(feasible_rows),calls=stats([x['calls'] for x in a]),
                            fit_passed=sum(r['fit']<TOL for r in feasible_rows),
                            accepted=sum(r['accepted'] for r in a),
                            false_accept=sum(r['accepted'] and not r['restored'] for r in a),
                            false_reject=sum(r['restored'] and not r['accepted'] for r in a),
                            restored=sum(r['restored'] for r in a),
                            max_error_stats=stats([r['error'] for r in feasible_rows]) if feasible_rows else None)
        metrics[label]=dict(real=rows[0],synthetic=arms,
                            smin=stats([r['smin'] for r in rows[1:]]),
                            draft=stats([r['baseline'] for r in rows[1:]]))
    z=quotient(BASE['core']['raw'])
    z[2]+=.01
    altered=rebuild(BASE,z)
    def observe(model):
        a=g.CTX.deploy['NumpyPolicy'](model)
        return np.stack([activation(a,p,g.CTX.initial(p)) for p in cases])
    difference=observe(BASE)-observe(altered)
    witness=dict(zero_drive=peak(difference[:3]),mixed=peak(difference[9:]),table=table_error(z,BASE))
    assert witness['zero_drive']<TOL and witness['mixed']>TOL
    return dict(**meta('HIDDEN.md','hidden.py'),seed=SEED,hold=HOLD,
                rows_digest=sha256(g.codec.canonical(groups)).hexdigest(),
                witness=witness,metrics=metrics)


if __name__=='__main__':
    import json
    print(json.dumps(execute(),indent=2,sort_keys=True,allow_nan=False))
