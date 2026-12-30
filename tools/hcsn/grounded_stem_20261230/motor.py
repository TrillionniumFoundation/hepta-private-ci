"""Self-calibration experiment. All device transforms here are synthetic."""
from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT_W = np.asarray(json.loads((HERE/'weights.json').read_text())['motor'], float)
ROOT_W.flags.writeable = False
PROBES = np.array([[36,80],[124,80],[36,180],[124,180],
                   [28,135],[135,135],[80,74],[80,190],[80,130],[50,114],[95,170],[111,110]])
GRID = np.array([(x,y) for x in range(10,151,14) for y in range(60,201,14)])
FAMILIES = ('coupled','uncoupled','offset','clean')
CANDIDATES = ('identity','translation','affine','frozen','random','selected')


def features(xy):
    x, y = ((np.asarray(xy)-[80,130])/[64,64]).T
    return np.stack([np.ones_like(x), x, y, x*y, x*x, y*y],axis=-1)


def block(xy):
    return np.kron(np.eye(2), features(xy))


def device(family, seed):
    """An observer-owned emulator, inaccessible to solve and evolve."""
    r = np.random.default_rng(seed)
    if family == 'coupled':
        a,b,c = r.uniform(-1,1,3)
        # Horizontal and vertical screen coordinates share a latent distortion.
        w = np.array([[12*a,5*b,-4*c,5*a,6*b,2*c],
                      [10*b,3*c,5*a,-4*b,3*a,-6*c]])
    elif family == 'uncoupled':
        w = r.uniform(-1,1,(2,6))*[12,5,5,5,6,6]
    elif family == 'offset':
        w = r.uniform(-12,12,(2,1))*[1,0,0,0,0,0]
    elif family == 'clean':
        w = np.zeros((2,6))
    else:
        raise ValueError(family)
    return lambda command: np.rint(command+features(command) @ w.T).astype(int)


def table(plant):
    return np.c_[PROBES,plant(PROBES)]


def design(rows):
    u,y = np.split(np.asarray(rows,dtype=float),2,axis=1)
    if u.shape[1] != 2 or not np.isfinite(rows).all():
        raise ValueError('invalid observation')
    return u,y,block(y),(u-y).T.ravel()


def solve(rows, prior):
    """Minimum scaled displacement with ridge for integer readback noise."""
    u,y,x,r = design(rows)
    if not np.any(r):
        return np.zeros((2,6))
    if np.linalg.matrix_rank(np.c_[np.ones(len(y)),y])<3:
        raise ValueError('collinear probes')
    if prior is None:
        return np.linalg.lstsq(features(y)[:,:3],u-y,rcond=None)[0].T @ np.eye(3,6)
    if prior.shape != (12,12) or not np.allclose(prior,prior.T) or np.linalg.eigvalsh(prior).min()<=0:
        raise ValueError('need positive definite prior')
    gram = x @ prior @ x.T + .125*np.eye(len(r))
    return (prior @ x.T @ np.linalg.solve(gram,r)).reshape(2,6)


def evolve(prior, stream):
    """Learn only the second moment of inverse fields estimated from feedback."""
    estimated=[]
    for rows in stream:
        u,y,x,r = design(rows)
        if np.linalg.matrix_rank(x)<12:
            raise ValueError('insufficient calibration points')
        estimated.append(np.linalg.lstsq(x,r,rcond=None)[0])
    m = np.stack(estimated)
    return .25*prior+.75*(m.T @ m / len(m) + .05*np.eye(12))


def writes(rows, p, seed):
    sel = solve(rows,p)
    rng=np.random.default_rng(seed+998)
    d = rng.normal(size=(2,6))
    d *= np.linalg.norm(sel)/np.linalg.norm(d)
    shift = np.zeros_like(sel)
    shift[:,0] = (rows[:,:2]-rows[:,2:]).mean(0)
    return {'identity':np.zeros_like(sel),'translation':shift,'affine':solve(rows,None),
            'frozen':solve(rows,25*np.eye(12)),'random':d,'selected':sel}


def command(goal, delta):
    goal=np.asarray(goal)
    return np.rint(np.c_[goal,np.ones(len(goal))] @ ROOT_W.T + features(goal) @ delta.T).astype(int)


def fit_select():
    priors=[25*np.eye(12)]
    for t in range(3):
        stream=[table(device('coupled',1000+8*t+i)) for i in range(8)]
        priors.append(evolve(priors[-1],stream))
    # Evaluate held-out correspondence residuals at measured landings, not task returns.
    errors=[]
    for p in priors:
        losses=[]
        for i in range(8):
            rows=table(device('coupled',2000+i))
            w=solve(rows[:4],p)
            losses.extend(np.sum((command(rows[4:,2:],w)-rows[4:,:2])**2,axis=1).tolist())
        errors.append(float(np.mean(losses)))
    return priors, errors, int(np.argmin(errors))


def exchange(priors,index):
    outcomes={}
    for j,family in enumerate(FAMILIES):
        losses={}
        for i in range(64):
            seed=3000+100*j+i
            plant=device(family,seed)
            samples=table(plant)[:4]
            variants=writes(samples,priors[index],seed)
            variants.update({f'g{g}':solve(samples,p) for g,p in enumerate(priors)})
            for k,w in variants.items():
                err=plant(command(GRID,w))-GRID
                losses.setdefault(k,[]).append((err**2).sum(1))
        losses={k:np.array(v) for k,v in losses.items()}
        out={}
        for k,v in losses.items():
            dif=losses['selected'].sum(1)-v.sum(1)
            out[k]=dict(mse=float(v.mean()),p95_px=float(np.quantile(np.sqrt(v),.95)),
                        max_px=float(np.sqrt(v.max())),selected_better=int((dif<0).sum()),
                        tied=int((dif==0).sum()),selected_worse=int((dif>0).sum()),
                        per_device_sse=v.sum(1).tolist())
        outcomes[family]=out
    return outcomes


if __name__=='__main__':
    priors,errors,idx=fit_select()
    out=dict(dev_inverse_mse=errors,chosen_generation=idx,
             priors=[p.tolist() for p in priors],exchange=exchange(priors,idx))
    print(json.dumps(out,sort_keys=True,separators=(',',':')))
