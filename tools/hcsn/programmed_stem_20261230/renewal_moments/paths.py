"""Exact waiting-time simulation of a proposed law. No model samples or labels."""
import json,sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pen_check import J,check,inputs,stem,D

TRIALS, BLOCKS = 65536,32


def timeline(weights):
    x,_,y,_ = inputs(weights)
    i = int(np.flatnonzero(y==3)[0])
    return i,.6*x[i,:,0]


def sample(rng,coeff,dt,K,n):
    """Integer jumps and exact scalar drift between them. Order B,A,F,R."""
    active = np.full(n,K,dtype='i8')
    fired = np.zeros(n,dtype='i8')
    recovered = np.zeros(n,dtype='i8')
    boundary = np.full(n,.375)
    trace = np.empty((n,len(dt),4))
    for j,((d,h),dur) in enumerate(zip(coeff,dt,strict=True)):
        left = np.full(n,dur,dtype='f8')
        i = np.flatnonzero(left>0)
        while len(i):
            rate = active[i]*h+(K-active[i])*.5
            wait = np.full(len(i),np.inf)
            pos = rate>0
            wait[pos] = rng.exponential(size=pos.sum())/rate[pos]
            stop = np.minimum(left[i],wait)
            target = d+h*active[i]/(4*K)
            boundary[i] += (target-boundary[i])*(-np.expm1(-.75*stop))
            jump = wait<left[i]
            idx = i[jump]
            left[idx] -= wait[jump]
            down = rng.random(len(idx))*rate[jump] < active[idx]*h
            active[idx] += np.where(down,-1,1)
            fired[idx] += down
            recovered[idx] += ~down
            i = idx
        check((active>=0).all() and (active<=K).all() and
              np.all(active+fired-recovered==K),'jump ledger')
        check(np.all((boundary>=0)&(boundary<=1)), 'boundary')
        trace[:,j] = np.stack([boundary,active/K,fired/K,recovered/K],1)
    return trace, int(fired.sum()), int(recovered.sum())


def batchstat(sample, target):
    """Reported SE from independent block-to-block variability, not a guarantee."""
    avg = sample.mean(0)
    se = sample.std(0,ddof=1)/np.sqrt(len(sample))
    err = avg-target
    check(np.all(se>0),'nondegenerate batch statistics')
    return dict(analytic=target.tolist(),mc=avg.tolist(),se=se.tolist(),
                max_abs=float(abs(err).max()),max_abs_over_se=float(abs(err/se).max()))


def trial(values,dt,K,seed):
    coeff = [J.rates(float(v)) for v in values]
    ops = [J.segment(d,h,float(t)) for (d,h),t in zip(coeff,dt,strict=True)]
    m,C = J.history(ops,K)
    mem = stem.ThetaMemory(backend='f64')
    H = J.theta_weights(dt,mem.rates,mem.weights)
    b_cov = C[1:,0,1:,0]
    final_theta_mean = H[-1]@m[1:,0]
    theta_cov = H @ b_cov @ H.T
    naive = (H[-1]**2) @ np.diag(b_cov)
    actual = theta_cov[-1,-1]
    rng = np.random.default_rng(seed)
    trace,down,up = sample(rng,coeff,dt,K,TRIALS)
    # Independent online theta memory, not the matrix map used in the derivation.
    for j,t in enumerate(dt):
        theta = mem.step(trace[:,j,0],float(t))
    merged = np.concatenate([trace[:,-1,:],theta[:,None]],1)
    target = np.r_[m[-1],final_theta_mean]
    cross = C[-1,:,1:,0]@H[-1]
    full = np.empty((5,5))
    full[:4,:4],full[:4,-1],full[-1,:4],full[-1,-1] = C[-1,:,-1,:],cross,cross,actual
    batches = merged.reshape(BLOCKS,-1,5)
    means = batchstat(batches.mean(1),target)
    cov = batchstat(np.stack([np.cov(b.T,ddof=1) for b in batches]),full)
    lag = batchstat(np.array([np.cov(b[:,0],b[:,1],ddof=1)[0,1] for b in
        trace[:,-2:,0].reshape(BLOCKS,-1,2)]),b_cov[-2,-1])
    # A noisy method-of-moments diagnostic, using the whole segment sequence.
    # Initial moments are fixed and have no variance in this experiment.
    W = full[:4,:4]*K
    observed = np.cov(merged[:,:4].T,ddof=1)
    inv = np.sum(observed*W)/np.sum(W*W)
    residual = np.linalg.norm(observed-inv*W)
    return dict(dt=dt.tolist(),K=K,seed=seed,paths=TRIALS,batches=BLOCKS,
        jumps=[down,up],moments=means,covariance=cov,lag_boundary=lag,
        theta_variance=float(actual),theta_diagonal_only=float(naive),
        theta_relative_loss=float(1-naive/actual),
        invK_estimate=float(inv),K_continuous_estimate=float(1/inv),
        excess_frobenius=float(residual),firing_fano=float(K*full[2,2]/target[2]))


def run(weights):
    i,x = timeline(weights)
    dt = np.full(8,2.)
    alt = np.array([0.,.02,.5,1.,2.,3.,.7,1.3])
    cases = [(K,dt) for K in (1,4,16)]+[(4,alt)]
    examples = []
    for j,(K,d) in enumerate(cases):
        row = trial(x,d,K,834102+j)
        print(j,'K',K,'max |err|/se',row['moments']['max_abs_over_se'],
              row['covariance']['max_abs_over_se'],'K fit',row['K_continuous_estimate'],
              'theta loss',row['theta_relative_loss'],flush=True)
        examples.append(row)
    return dict(law='assumed renewal process, not observations',prototype_index=i,
        polarity=1,channel=0,coordinates=['B','A','F','R','theta'],cases=examples)


if __name__ == '__main__':
    result = run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as out:
        json.dump(result,out,sort_keys=True,indent=1)
        out.write('\n')
