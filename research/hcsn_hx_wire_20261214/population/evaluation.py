"""Five blocked holdouts and a forward-in-time check. Simulators receive current only."""
from pathlib import Path
import sys
import numpy as np
from model import Queue,THETA,HERE,DT,BIN

sys.path.insert(0,str(HERE.parent/'ephys'))
from benchmark import data

NBIN = 200
NFOLD = 5
GROUP = NBIN//NFOLD


def drive(raw,dt=DT):
    k = round(10*dt)
    if abs(k/10-dt)>1.e-12:
        raise ValueError('Use an integer multiple of the 0.1 ms sample period')
    return raw.reshape(-1,k).mean(axis=1)


def target(times):
    y = np.bincount(times//round(10*BIN),minlength=NBIN)
    assert np.max(y)<=1
    return y


def binned(step,dt=DT):
    return step.reshape(*step.shape[:-1],-1,round(BIN/dt)).sum(axis=-1)


def score(y,p):
    if not (np.all(p>0.) and np.all(p<1.)):
        raise ArithmeticError('Expected Bernoulli probabilities strictly between zero and one')
    return -np.where(y,np.log(p),np.log1p(-p))


def grid(kind):
    choices = []
    for tau in [12.,18.,24.]:
        for gain in [2.,2.5,3.,3.5,4.]:
            p = THETA.copy()
            p[:2] = tau,gain
            if kind=='leak':
                p[2:4] = 0.
            choices.append(p)
    return np.array(choices)


def predictions(m,raw,params,dt=DT):
    u = drive(raw,dt)
    return np.stack([m.run(u,t,dt)[:,0] for t in params])


def select(y,p):
    losses = score(y,p).reshape(len(p),NFOLD,GROUP).sum(-1)
    leaveout = losses.sum(1,keepdims=True)-losses
    return leaveout.argmin(axis=0)


def held(choices,selected):
    return np.concatenate([v.reshape(NFOLD,-1)[k] for k,v in enumerate(choices[selected])])


def constant(y):
    counts = y.reshape(NFOLD,GROUP).sum(1)
    return np.repeat((counts.sum()-counts+.5)/(len(y)-GROUP+1.),GROUP)


def report(y,p,base):
    return dict(n_bins=len(y),observed=int(y.sum()),expected_count=p.sum(),
                nll_nats=score(y,p).sum(),brier=np.mean((p-y)**2),
                bits_per_spike=(score(y,base).sum()-score(y,p).sum())/(y.sum()*np.log(2.)),
                mean_probability_on_event_bins=p[y==1].mean(),mean_probability_elsewhere=p[y==0].mean())


def windows(ticks,step,dt=DT):
    # Representative grid times are right endpoints. Intersect each scoring
    # window with its held block to avoid mixing two different parameter fits.
    t = np.arange(1,len(step)+1)*round(10*dt)
    result = {}
    for width in [1,2,4]:
        match = []
        for spike in ticks:
            in_block = (t-1)//2000==spike//2000
            match.append(step[in_block&(t>=spike-10*width)&(t<spike+10*width)].sum())
        assert max(match)<=1+1.e-12
        hits = np.sum(match)
        result[str(width)] = dict(expected_hits=hits,ratio_of_means=2*hits/(len(ticks)+step.sum()),
                                  per_spike=match if width==4 else None)
    return result


def alignment_control(y,p,seed=20261214,n=1023):
    # Shift labels within each block. Re-select by training scores on each draw.
    rng = np.random.default_rng(seed)
    offsets = rng.integers(0,GROUP,size=(n,NFOLD))
    reference = score(y,constant(y)).sum()-score(y,held(p,select(y,p))).sum()
    scores = []
    for shift in offsets:
        z = np.concatenate([np.roll(u,v) for u,v in zip(y.reshape(NFOLD,GROUP),shift)])
        scores.append(score(z,constant(z)).sum()-score(z,held(p,select(z,p))).sum())
    return dict(draws=n,seed=seed,observed_improvement_nats=reference,
                shifted_quantiles=np.quantile(scores,[.05,.5,.95]).tolist(),
                n_shifted_at_least_as_high=int(np.sum(np.asarray(scores)>=reference)))


def evaluate(ticks,step,params):
    y = target(ticks)
    p = binned(step)
    base = constant(y)
    ids = select(y,p)
    joined = held(step,ids)
    pred = binned(joined)
    assert np.max(abs(pred-held(p,ids)))<1.e-14
    # Last 400 ms uses one fit from 0..600 ms, including neither test labels nor scores.
    cut = 3*GROUP
    idx = int(score(y[:cut],p[:,:cut]).sum(1).argmin())
    chron_base = np.full(len(y)-cut,(y[:cut].sum()+.5)/(cut+1))
    return dict(grid=params.tolist(),chosen=ids.tolist(),params=params[ids].tolist(),
                cv=report(y,pred,base),constant=report(y,base,base),
                folds=[report(y[a:a+GROUP],pred[a:a+GROUP],base[a:a+GROUP])
                       for a in range(0,len(y),GROUP)],
                held_probabilities=pred.tolist(),windows_ms=windows(ticks,joined),
                chronological=dict(index=idx,params=params[idx].tolist(),
                    test=report(y[cut:],p[idx,cut:],chron_base),
                    constant=report(y[cut:],chron_base,chron_base)),
                control=alignment_control(y,p)),ids
