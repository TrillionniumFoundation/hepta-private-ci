"""CPU protocol for paired all-matrix direct training from image rows."""
import json
import time
from pathlib import Path
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from flow.kernel import forward, backward, write
import numpy as np


def digits(seed):
    pixels,cls = load_digits(return_X_y=True)
    x = pixels.reshape(-1,8,8)/8-.6
    train,test = train_test_split(np.arange(len(x)),test_size=.2,stratify=cls,random_state=seed)
    y = np.eye(10)[cls]-.1
    return x[train],y[train],x[test],y[test]


def run(seed,mode,gain):
    a,b,c,d = digits(seed)
    rng = np.random.default_rng(seed)
    t = time.perf_counter()
    init = write(a,b,mode,gain,'flat',seed,lam=.0003)
    cost = time.perf_counter()-t
    def score(w):
        p = forward(c,w,mode,gain,'flat')[0]
        return [int((p.argmax(1)==d.argmax(1)).sum()),round(float(np.mean(np.sum((p-d)**2,1))),7)]
    result = [score(init),round(cost,5)]
    for how in ['cold','warm']:
        w = [r.copy() for r in init] if how=='warm' else [
            rng.normal(0,scale/np.sqrt(len(r)),r.shape) for r,scale in zip(init,(.35,.65,.25))]
        m,v = [0.]*len(w),[0.]*len(w)
        rand = np.random.default_rng(seed+2000)
        elapsed = 0 if how=='cold' else cost
        for it in range(1,121):
            t = time.perf_counter()
            idx = rand.choice(len(a),128,replace=False)
            z,cache = forward(a[idx],w,mode,gain,'flat')
            grad,_ = backward(w,cache,(z-b[idx])/len(idx),'flat')
            for j in range(len(w)):
                m[j] = .9*m[j]+.1*grad[j]
                v[j] = .999*v[j]+.001*grad[j]**2
                w[j] -= (.003 if how=='cold' else .0003)*(m[j]/(1-.9**it))/(np.sqrt(v[j]/(1-.999**it))+1.e-8)
            elapsed += time.perf_counter()-t
            if it in (10,120):
                result.extend([score(w),round(elapsed,5)])
    return result


if __name__=='__main__':
    out = {'numpy':np.__version__,'columns':'direct, cold10, cold120, warm10, warm120. Each [n/360,mse],elapsed_s'}
    for seed in (13,29,47,71,101):
        for mode,gain in [('hx',1.5),('poly',1.5),('leak',0.)]:
            out[f'{mode}_{seed}'] = run(seed,mode,gain)
    Path('result.json').write_text(json.dumps(out,allow_nan=False))
