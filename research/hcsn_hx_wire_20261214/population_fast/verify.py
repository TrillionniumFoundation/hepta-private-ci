"""Untruncated controls, robust Bellman checks, VJP tests and single-thread timing."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import json,platform,sys,time,subprocess
import numpy as np
import scipy
from fast import Reduced,select_horizon
from checks import slopes
from evaluation import data,drive,grid,binned,score,target,held,select


def maximum(x):
    return float(np.max(abs(x)))


def relative(a,b):
    return np.linalg.norm(a-b)/max(np.linalg.norm(b),1.e-15)


def contain(box,values):
    # Only a test allowance for roundoff. The intervals saved to JSON are unpadded.
    assert np.all(box[:,0]<=values+1.e-8) and np.all(box[:,1]>=values-1.e-8)


def bce(y,spike):
    prob = binned(spike)
    return score(y,prob).sum(),np.repeat((prob-y)/(prob*(1.-prob)),10)


def sweep(m,u,p,y):
    n = len(u)
    ref = m.run(u,p,dcurrent=u)
    full = ref[:,0]
    cost = np.ones(n)
    loss,dc = bce(y,full)
    gtrue,itrue = m.backward(u,p,full,dc)
    truth = np.array([full.sum(),ref[:,1].sum()])
    results = []
    for K in [20,40,80,120,160,240,320,n]:
        a = m.solve(u,p,K,dcurrent=u,certificate=True)
        upper = a.bounds(cost)
        contain(upper,truth)
        actual = np.array([a.spike.sum(),a.tangent.sum()])
        fit,w = bce(y,a.spike)
        g,gi = a.reverse(w)
        dual = abs(w@a.tangent-gi@u)
        assert dual<1.e-8
        tv = a.out[-1,13]
        bin_error = maximum(binned(a.spike)-binned(full))
        assert bin_error<=tv+1.e-11
        assert maximum(a.out[:,2]-1)<1.e-10 and maximum(a.out[:,3])<1.e-8
        results.append(dict(K=K,age_ms=K*.5,count=actual[0],count_error=abs(actual[0]-truth[0]),
                    amplitude_direction=actual[1],amplitude_direction_error=abs(actual[1]-truth[1]),
                    bounds=upper.tolist(),radius=np.max(abs(upper-actual[:,None]),axis=1).tolist(),
                    path_tv_bound=tv,max_bin_error=bin_error,max_step_error=maximum(a.spike-full),
                    max_margin_mean_error=maximum(a.out[:,4]-ref[:,4]),bce=fit,bce_error=abs(fit-loss),
                    relative_parameter_gradient_error=relative(g,gtrue),
                    relative_input_gradient_error=relative(gi,itrue),duality_error=dual,
                    max_tail_diameter=np.max(a.out[:,14]),min_tail_mass=np.min(a.out[:,5]),
                    max_mass_error=maximum(a.out[:,2]-1),max_mass_tangent_error=maximum(a.out[:,3])))
    assert results[-1]['max_bin_error']<1.e-12
    return dict(reference=dict(count=truth[0],amplitude_direction=truth[1],bce=loss,
                                bce_parameter_gradient=gtrue.tolist()),rows=results)


def test_vjp(m,u):
    # Interior parameters allow two-sided perturbations of all six coordinates.
    theta = np.array([11.9,1.95,.77,.27,.95,8.e-5])
    rng = np.random.default_rng(20261214)
    du = rng.standard_normal(len(u))*.07
    direction = np.array([-.72,.23,.07,-.05,.15,2.e-5])
    cost = rng.normal(size=len(u))
    h = 2.e-5
    ref = m.run(u,theta,dtheta=direction,dcurrent=du)
    truth = np.array([ref[:,0]@cost,ref[:,1]@cost])
    rows = []
    for K in (40,120,240,320):
        a = m.solve(u,theta,K,dtheta=direction,dcurrent=du,certificate=True)
        g,gi = a.reverse(cost)
        fwd = a.tangent@cost
        reverse = g@direction+gi@du
        def objective(e):
            return m.solve(u+e*du,theta+e*direction,K).spike@cost
        fd = (objective(h)-objective(-h))/(2*h)
        box = a.bounds(cost)
        contain(box,truth)
        assert abs(fwd-reverse)<1.e-8 and abs(fd-reverse)<2.e-5
        rows.append(dict(K=K,forward=fwd,reverse=reverse,finite_difference=fd,
                         duality_error=abs(fwd-reverse),fd_error=abs(fd-reverse),bounds=box.tolist()))
    return dict(seed=20261214,reference=truth.tolist(),results=rows)


def policy(m,u,p):
    result = {}
    for name,tau in [('main',12.),('longer',24.)]:
        theta = p.copy()
        theta[0] = tau
        ref = m.run(u,theta,dcurrent=u)
        truth = ref[:,:2].sum(0)
        solution,record = select_horizon(m,u,theta,np.ones(len(u)),dcurrent=u)
        for row in record:
            contain(np.array(row['enclosure']),truth)
        result[name] = dict(reference=truth.tolist(),tau=tau,records=record)
    return result


def held_scores(m,u,y):
    params = grid('hx')
    exact = binned(np.stack([m.run(u,p)[:,0] for p in params]))
    rows = []
    for K in (80,160,240):
        predicted = binned(np.stack([m.solve(u,p,K).spike for p in params]))
        choices = select(y,predicted)
        joined = held(predicted,choices)
        rows.append(dict(K=K,selected=choices.tolist(),bce=score(y,joined).sum(),
                         max_all_configs_bin_error=maximum(predicted-exact),
                         max_all_configs_count_error=maximum((predicted-exact).sum(1))))
    return dict(reference_indices=select(y,exact).tolist(),rows=rows)


def timed(fn):
    wall = time.perf_counter_ns()
    cpu = time.process_time_ns()
    value = fn()
    return value,np.array([(time.process_time_ns()-cpu)/1.e6,(time.perf_counter_ns()-wall)/1.e6])


def timings(m,u,p,repeats=3):
    # Compiled together, no subprocess startup and no JIT in any reported timing.
    x0 = u[:300]
    for K in (120,300):
        s = m.solve(x0,p,K,certificate=True,dcurrent=x0)
        s.reverse(np.ones_like(x0))
        s.bounds(np.ones_like(x0))
    result=[]
    for N in (1000,2000,4000):
        v = np.resize(u,N)
        cost = np.ones(N)
        names = ['reference','full','K120','K240','K240_checked']
        runs = {n:[] for n in names}
        for i in range(repeats):
            for label in np.roll(names,i*2):
                if label=='reference':
                    a,tf = timed(lambda:m.run(v,p))
                    _,tb = timed(lambda:m.backward(v,p,a[:,0],cost))
                    tc = np.zeros(2)
                else:
                    K = N if label=='full' else 120 if label=='K120' else 240
                    guarded = label=='K240_checked'
                    a,tf = timed(lambda:m.solve(v,p,K,dcurrent=v if guarded else None,certificate=guarded))
                    _,tb = timed(lambda:a.reverse(cost))
                    if guarded:
                        _,tc = timed(lambda:a.bounds(cost))
                    else:
                        tc = np.zeros(2)
                runs[label].append(np.stack([tf,tb,tc]))
        times = {}
        for name,reps in runs.items():
            samples = np.asarray(reps)
            total = samples.sum(1)
            times[name] = dict(median_cpu_parts_ms=np.median(samples[:,:,0],axis=0).tolist(),
                       median_wall_parts_ms=np.median(samples[:,:,1],axis=0).tolist(),
                       total_cpu_ms=total[:,0].tolist(),total_wall_ms=total[:,1].tolist(),
                       median_cpu_ms=np.median(total[:,0]),median_wall_ms=np.median(total[:,1]))
        for name,z in times.items():
            z['speedup_vs_full_cpu'] = times['full']['median_cpu_ms']/z['median_cpu_ms']
            z['speedup_vs_full_wall'] = times['full']['median_wall_ms']/z['median_wall_ms']
        result.append(dict(N=N,repeats=repeats,methods=times))
    return result


def main(folder=None):
    raw,times = data(folder)
    m = Reduced()
    u = drive(raw)
    p = grid('hx')[0]
    y = target(times)
    a = m.tab.c
    curvature = np.max(abs(np.stack([2*a[1],2*a[1]+6*a[0]/1024])),axis=(0,1))
    assert np.all(curvature<[4.,12.])
    return dict(versions=dict(python=platform.python_version(),numpy=np.__version__,
                         scipy=scipy.__version__,compiler=subprocess.check_output(['g++','-dumpfullversion'],text=True).strip()),
                theta=p.tolist(),dt=.5,slopes=slopes(m),curvature=curvature.tolist(),
                sweep=sweep(m,u,p,y),adjoint=test_vjp(m,u),adaptive=policy(m,u,p),
                held=held_scores(m,u,y),timings=timings(m,u,p))


if __name__=='__main__':
    print(json.dumps(main(*sys.argv[1:]),indent=2,allow_nan=False,default=lambda v:v.item()))
