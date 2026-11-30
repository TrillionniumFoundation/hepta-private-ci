"""Identify a regenerative switched boundary population using only terminal responses."""
import itertools
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'silence'))
from model import DEFAULT, Observer, ScalarCell, initial, kernels

ALPHABET = range(3)
WORDS = [w for n in range(8) for w in itertools.product(ALPHABET, repeat=n)]
INDEX = {w:i for i,w in enumerate(WORDS)}
BASIS = WORDS[:40]
EMPTY = INDEX[()]
P = np.array([[INDEX[p+s] for s in BASIS] for p in BASIS])
SHIFT = np.array([[[INDEX[p+(a,)+s] for s in BASIS] for p in BASIS] for a in ALPHABET])

def clock():
    return time.perf_counter()

def train_states(matrices, start, derivatives=None):
    states = [start[None,:]]
    exposed = derivatives is not None
    if exposed:
        sensitivities = [np.zeros((1, len(start), derivatives.shape[1]))]
    for _ in range(7):
        layer = states[-1]
        if exposed:
            fixed = np.einsum('ndk,ade->naek', sensitivities[-1], matrices, optimize=True)
            dynamic = np.einsum('nd,akde->naek', layer, derivatives, optimize=True)
            sensitivities.append((fixed+dynamic).reshape(-1,len(start),derivatives.shape[1]))
        states.append(np.einsum('nd,ade->nae',layer,matrices,optimize=True).reshape(-1,len(start)))
    return np.vstack(states), np.concatenate(sensitivities) if exposed else None

def rollout(words, start, matrices, ends):
    state = np.tile(start,(len(words),1))
    for step in words.T:
        state = np.einsum('ni,nij->nj',state,matrices[step],optimize=True)
    return state @ ends

def hankel_fit(observations, dev):
    num_outputs = observations.shape[1]
    table = observations[P].reshape(len(BASIS),-1)
    left, singular, right = np.linalg.svd(table,full_matrices=False)
    candidates = []
    for rank in range(1,14):
        top = np.sqrt(singular[:rank])
        rows = left[:,:rank]*top
        cols = top[:,None]*right[:rank]
        il = left[:,:rank].T/top[:,None]
        ir = right[:rank].T/top
        learned = np.stack([il @ observations[shift].reshape(len(BASIS),-1) @ ir for shift in SHIFT])
        first = rows[0]
        ends = cols[:,:num_outputs]
        scores = np.concatenate([rollout(w,first,learned,ends)[:,0]-target[:,0] for w,target in dev])
        loss = np.mean(scores**2)
        candidates.append((loss,first,learned,ends))
    which = int(np.argmin([x[0] for x in candidates]))
    return candidates[which][1:], which+1, singular, [float(np.sqrt(x[0])) for x in candidates]

def physical_fit(obs, geom, start, known_reads):
    last = None
    def both(theta):
        nonlocal last
        if last is None or not np.array_equal(last[0],theta):
            full, grad = kernels(geom,theta)
            states,sens = train_states(full[:,:13,:13],start,grad[:,:,:13,:13])
            residual = states@known_reads - obs
            jac = np.einsum('nsk,sz->nzk',sens,known_reads,optimize=True)
            last = (theta.copy(),residual.ravel(),jac.reshape(-1,3))
        return last[1:]
    res = least_squares(lambda th:both(th)[0], [.0,-.35,.28],jac=lambda th:both(th)[1],
                        bounds=([-.4,-1.4,.250],[.4,.1,.359]),max_nfev=60,ftol=2e-12,xtol=2e-12,gtol=2e-12)
    learned = kernels(geom, res.x)[0][:,:13,:13]
    return (start,learned,known_reads),res.x,res.nfev

def summary(predictions, test):
    result = {}
    for pred,(words,target) in zip(predictions,test):
        result[str(words.shape[1])] = dict(hit_rmse=float(np.sqrt(np.mean((pred[:,0]-target[:,0])**2))),
            channel_rmse=np.sqrt(np.mean((pred-target[:,:pred.shape[1]])**2,axis=0)).tolist(),
            hit_min=float(pred[:,0].min()),hit_max=float(pred[:,0].max()),
            outside_hit_range=int(np.sum((pred[:,0]<0)|(pred[:,0]>1))))
    return result

def control(observations,test):
    keys = [w[-3:] for w in WORDS if len(w)>=5]
    values = observations[len(WORDS)-len(keys):]
    lookup = {k:np.mean(values[[j for j,x in enumerate(keys) if x==k]],axis=0) for k in set(keys)}
    return summary([np.stack([lookup[tuple(w[-3:])] for w in words]) for words,_ in test],test)

def main():
    setup = clock()
    geom = Observer()
    cell = ScalarCell()
    full,_ = kernels(geom,DEFAULT)
    matrices = full[:,:13,:13]
    start = initial(geom)[:13]
    reads = np.zeros((13,3))
    reads[0,0] = 1.
    for k,x in enumerate(geom.x):
        reads[k+1,1] = cell.price.equity(x)/50
        reads[k+1,2] = cell.price.boundary*np.exp(-cell.price.gamma*x)/cell.price.gamma/50
    assert np.max(abs(matrices.sum(axis=2)-1))<1e-12
    states,_ = train_states(matrices,start)
    exact = states@reads
    setup_seconds=clock()-setup
    rng=np.random.default_rng(112935)
    def held(lengths,num):
        rows=[]
        for n in lengths:
            words=rng.integers(0,3,(num,n))
            rows.append((words,rollout(words,start,matrices,reads)))
        return rows
    dev=held([8,12,24],180)
    test=held([16,32,64],400)
    assert all(not (set(map(tuple,w1))&set(map(tuple,w2))) for w1,_ in dev for w2,_ in test)
    results=[]
    for cells in (None,256,4096):
        for seed in ([0] if cells is None else [17,41,73]):
            t=clock()
            if cells is None:
                obs=exact.copy()
            else:
                sample_rng=np.random.default_rng(seed)
                counts=sample_rng.multinomial(cells,np.maximum(states,0)/states.sum(axis=1)[:,None])
                obs=counts@reads/cells
            sample_seconds=clock()-t
            for channels in (1,3):
                observed=obs[:,:channels]
                t=clock()
                model,rank,singular,loss=hankel_fit(observed,dev)
                fit_seconds=clock()-t
                direct=summary([rollout(w,*model) for w,_ in test],test)
                t=clock()
                physical,estimate,nfev=physical_fit(observed,geom,start,reads[:,:channels])
                physical_seconds=clock()-t
                diff=summary([rollout(w,*physical) for w,_ in test],test)
                results.append(dict(cells=cells,seed=seed,outputs=channels,rank=rank,
                    singular=singular.tolist(),dev_rank_rmse=loss,spectral=direct,physical=diff,
                    last_three=control(observed,test),physical_theta=estimate.tolist(),nfev=nfev,
                    seconds=dict(sampling=sample_seconds,spectral_plus_rank_selection=fit_seconds,
                                 physical_fit=physical_seconds)))
    record=dict(training_unique_sequences=len(WORDS),teacher_theta=DEFAULT.tolist(),
                teacher_setup_and_exact_observations_seconds=setup_seconds,
                basis=len(BASIS),results=results)
    (HERE/'results.json').write_text(json.dumps(record,indent=2)+'\n')
    for entry in results:
        print(entry['cells'],entry['seed'],entry['outputs'],entry['rank'],[f"{entry[m]['64']['hit_rmse']:.7g}" for m in ('spectral','physical','last_three')],entry['physical_theta'])
if __name__=='__main__':
    main()
