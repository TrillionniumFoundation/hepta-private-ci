"""Independent path checks and sensitivity diagnostics for the renewal process."""
import numpy as np
from model import REST,DT,BIN,pair
from evaluation import binned,drive,score,target


def effective(a,h=DT):
    def F(u):
        v = np.clip(u-8.,0.,1.)
        return .5*(v-np.sin(np.pi*v)/np.pi)+np.maximum(0.,u-9.)
    return F(a+h)-F(a)


def branch(x,age,u,p,channels):
    dur = effective(age)
    tau,G,k,g,scale,base = p
    a,b = channels(REST)
    def F(z):
        c,l = channels(z)
        return REST-z-REST*G*u-k*(c-a)-g*(l-b)
    mid = x+.5*dur*F(x)/tau
    y = x+dur*F(mid)/tau
    intensity = base+scale*channels(mid)[1]**128
    return y,-np.expm1(-dur*intensity)


def unmerged(m,signal,p):
    # Keep every firing history separate and evaluate closed formulas, no table.
    # Use a short window so the number of distinct histories stays manageable.
    def exact(x):
        c,r,*_ = pair(m.h,m.q,np.maximum(x,0.))
        return c,r
    x = np.array([REST])
    w,age,count = np.ones(1),np.array([12.]),np.zeros(1)
    spikes,mean = [],[]
    for u in signal:
        mean.append(w@x)
        y,pr = branch(x,age,u,p,exact)
        fired = w*pr
        spikes.append(fired.sum())
        use = fired>0.
        n = int(use.sum())
        w = np.r_[w-fired,fired[use]]
        x = np.r_[y,np.full(n,REST)]
        age = np.r_[age+DT,np.zeros(n)]
        count = np.r_[count,count[use]+1]
    q = m.run(signal,p)
    var = w@(count*count)-(w@count)**2
    out = dict(steps=len(signal),histories=len(w),expected_count=w@count,
               max_spike_error=max(abs(q[:,0]-spikes)),max_state_error=max(abs(q[:,4]-mean)),
               variance_error=abs(q[-1,12]-var))
    assert max(out[k] for k in ('max_spike_error','max_state_error','variance_error'))<2.e-8
    return out


def sample(m,signal,p,reference,n=8192,seed=9241):
    # This replay branches stochastically. It has no access to observed events.
    rng = np.random.default_rng(seed)
    def channels(x):
        return np.moveaxis(m.tab(np.maximum(0.,x)),-1,0)
    age,x = np.full(n,12.),np.full(n,REST)
    count = np.zeros(n,dtype=int)
    bins = np.zeros((len(signal)//round(BIN/DT),n),dtype=np.int8)
    for t,u in enumerate(signal):
        y,pr = branch(x,age,u,p,channels)
        yes = rng.random(n)<pr
        count += yes
        bins[t//round(BIN/DT)] += yes
        x = np.where(yes,REST,y)
        age = np.where(yes,0.,age+DT)
    assert np.max(bins)<=1
    eps = np.sqrt(np.log(2*len(bins)/.01)/(2*n))
    error = max(abs(bins.mean(1)-binned(reference[:,0])))
    assert error<=eps
    return dict(n=n,seed=seed,mean=count.mean(),variance=count.var(ddof=1),
                interval_025_975=np.quantile(count,[.025,.975]).tolist(),
                histogram=np.bincount(count).tolist(),max_bin_error=error,hoeffding_99=eps)


def slopes(m):
    a,b,c,d = m.tab.c
    dx = 1/1024
    # The derivative is quadratic in the local coordinate.
    with np.errstate(divide='ignore',invalid='ignore'):
        critical = np.where(a!=0.,np.clip(-b/(3*a),0.,dx),0.)
    candidates = np.concatenate((c,(3*a*dx+2*b)*dx+c,(3*a*critical+2*b)*critical+c))
    # Bound interpolated values by the cubic Bernstein coefficients.
    vals = np.concatenate((d,d+dx*c/3,d+2*dx*c/3+dx**2*b/3,
                           d+dx*c+dx**2*b+dx**3*a))
    lo,hi = candidates.min(0),candidates.max(0)
    assert lo[0]>=-1.e-10 and hi[0]<.8 and lo[1]>-1.61 and hi[1]<=1.e-10
    assert vals.min()>=-1.e-12 and vals.max()<=1.+1.e-12
    return dict(slope_low=lo.tolist(),slope_high=hi.tolist(),value_low=vals.min(0).tolist(),
                value_high=vals.max(0).tolist())


def gradients(m,signal,times,p):
    t = np.arange(len(signal))*.5
    du = .08*np.sin(.09*t)+.05*np.cos(.17*t)
    dp = np.array([.7,.13,.03,-.04,.07,.00001])
    full = m.run(signal,p,dtheta=dp,dcurrent=du)
    r = binned(full[:,0])
    y = target(times)
    cost = np.repeat((r-y)/(r*(1-r)),10)
    cost[1200:]=0. # first 600 ms only
    dtheta,di = m.backward(signal,p,full[:,0],cost)
    adjoint = dtheta@dp+di@du
    jvp = cost@full[:,1]
    def loss(e):
        z = m.run(signal+e*du,p+e*dp)[:,0]
        return score(y[:120],binned(z)[:120]).sum()
    h = 2.e-5
    fd = (loss(h)-loss(-h))/(2*h)
    assert abs(fd-adjoint)<2.e-5 and abs(adjoint-jvp)<1.e-9 and max(abs(di[1200:]))==0.
    # Independent directions for all model parameters.
    dirs = np.diag([1.,.25,.1,.1,.2,.0001])
    checks = []
    for v in dirs:
        def objective(z):
            return m.run(signal,p+z*v)[:,0]@cost
        error = abs((objective(h)-objective(-h))/(2*h)-v@dtheta)
        checks.append(error)
    assert max(checks)<1.e-5
    # One damped Fisher-scoring step for gain, on the prefix alone.
    d = binned(m.run(signal,p,dtheta=[0.,1.,0.,0.,0.,0.])[:,1])
    fisher = np.sum(d[:120]**2/(r[:120]*(1-r[:120])))
    fit = p.copy()
    fit[1] -= np.clip(dtheta[1]/(fisher+.01),-.1,.1)
    after = binned(m.run(signal,fit)[:,0])
    def summary(z):
        value = score(y,z)
        return [value[:120].sum(),value[120:].sum()]
    return dict(first_600ms=dict(jvp=jvp,vjp=adjoint,center_difference=fd,
                   max_absolute_adjoint_error=abs(jvp-adjoint),max_absolute_fd_error=abs(fd-adjoint),
                   parameter_gradient=dtheta.tolist(),max_parameter_error=max(checks),
                   max_trailing_input_gradient=max(abs(di[1200:]))),
                fisher_step=dict(initial_gain=p[1],final_gain=fit[1],information=fisher,
                   prefix_then_suffix_loss_before=summary(r),prefix_then_suffix_loss_after=summary(after),
                   suffix_expected=after[120:].sum(),suffix_observed=int(y[120:].sum()),
                   suffix_brier=np.mean((after[120:]-y[120:])**2)))


def perturb(m,signal,times,p):
    a = m.run(signal,p,dcurrent=signal)
    base = binned(a[:,0])
    d = binned(a[:,1])
    y = target(times)
    shift = []
    for change in [-.02,-.005,.005,.02]:
        prob = binned(m.run(signal*(1+change),p)[:,0])
        shift.append(dict(relative_change=change,expected_count=prob.sum(),nll_nats=score(y,prob).sum(),
                          max_delta=max(abs(prob-base)),mean_delta=np.mean(abs(prob-base)),
                          max_tangent_residual=max(abs(prob-base-change*d))))
    assert max(abs(a[:,2]-1))<1.e-12 and max(abs(a[:,3]))<1.e-10 and min(a[:,7])>=0.
    assert max(abs(np.cumsum(a[:,0])-a[:,11]))<1.e-10
    return dict(amp_derivative_count=a[:,1].sum(),max_absolute_cohort_tangent=a[:,6].max(),
                max_tv_tangent=a[:,5].max(),min_mass=a[:,7].min(),max_mass_error=max(abs(a[:,2]-1)),
                max_tangent_conservation_error=max(abs(a[:,3])),max_bin_sensitivity=max(abs(d)),
                shift=shift)


def resolution(m,raw,times,p):
    y = target(times)
    ref = m.run(np.repeat(raw,2),p,dt=.05)
    ref_bins = binned(ref[:,0],.05)
    values = []
    for dt in [.5,.2,.1,.05]:
        cur = m.run(drive(raw,dt),p,dt=dt) if dt>=.1 else ref
        prob = binned(cur[:,0],dt)
        values.append(dict(dt=dt,expected_count=prob.sum(),nll_nats=score(y,prob).sum(),
                      max_bin_difference_vs_finest=max(abs(prob-ref_bins)),
                      mean_bin_difference_vs_finest=np.mean(abs(prob-ref_bins)),
                      max_mass_error=max(abs(cur[:,2]-1))))
    return values
