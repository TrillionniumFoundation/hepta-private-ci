"""Natural examples only. Equal-size pair heads over a common fitted basis."""
import numpy as np

from ..model import check
from .contrasts import PAIRS,REACH


BLOCKS = tuple(np.arange(i,320,8) for i in range(8))
COLUMNS = tuple((x[:8],*np.array_split(x[8:],3)) for x in BLOCKS)
P = 321+16*len(PAIRS)
CHUNK = 1024


def projection(data,rows):
    """Four local ridge regressions per endpoint, fit and centered on B."""
    check(np.all(data.half[data.ids[rows]]==1),"projections require B")
    # Linear maps are folded into local weights and offsets after fitting.
    w = np.zeros((8,40,4))
    offset = np.zeros((8,4))
    for i,cols in enumerate(COLUMNS):
        for j,active in enumerate(cols):
            x = np.ones((len(rows),len(active)+1))
            x[:,:-1] = data.x[np.ix_(rows,active)]
            theta = np.linalg.solve(x.T@x+4*np.eye(x.shape[1]),x.T@data.y[rows])
            value = x @ theta
            scale = value.std() or 1.
            w[i,active//8,j] = theta[:-1]/scale
            offset[i,j] = (theta[-1]-value.mean())/scale
    return w,offset


def design(x,basis):
    w,offset = basis
    local = x.reshape(-1,40,8).transpose(2,0,1).copy()
    u = local @ w+offset[:,None,:]
    out = np.empty((len(x),P))
    out[:,0] = 1.
    out[:,1:321] = x
    block = out[:,321:].reshape(len(x),len(PAIRS),4,4)
    for j,(a,b) in enumerate(PAIRS):
        block[:,j,:,:] = u[a,:,:,None]*u[b,:,None,:]
    return out


def masks(chosen):
    rng = np.random.default_rng(2412841)
    sample = rng.choice(len(REACH),12,replace=False)
    groups = dict(additive=np.zeros(len(PAIRS),dtype=bool),all=np.ones(len(PAIRS),dtype=bool))
    groups.update({k:REACH[j] for k,j in chosen.items()})
    groups.update({f"random_{i}":REACH[v] for i,v in enumerate(sample)})
    return groups,sample.tolist()


def fit(data,rows,chosen):
    basis = projection(data,rows)
    gram = np.eye(P)*4
    rhs = np.zeros(P)
    for j in range(0,len(rows),CHUNK):
        take = rows[j:j+CHUNK]
        x = design(data.x[take].astype(float),basis)
        gram += x.T@x
        rhs += x.T@data.y[take]
    weights = dict(local=basis[0],offset=basis[1])
    groups,ids = masks(chosen)
    log = {}
    for name,mask in groups.items():
        idx = np.flatnonzero(np.r_[np.ones(321,dtype=bool),np.repeat(mask,16)])
        h = gram[np.ix_(idx,idx)]
        target = rhs[idx]
        q = np.linalg.solve(h,target)
        residual = float(np.max(np.abs(h@q-target)))
        check(residual<1e-6,"linear solve")
        full = np.zeros(P)
        full[idx] = q
        weights[name] = full
        log[name] = dict(parameters=len(idx),pairs=int(mask.sum()),residual=residual)
    return weights,dict(heads=log,random_rings=ids)


def predict(x,models):
    names = sorted(set(models)-{"local","offset"})
    theta = np.column_stack([models[k] for k in names])
    basis = models["local"],models["offset"]
    scores = np.empty((len(x),len(names)))
    for j in range(0,len(x),CHUNK):
        design_rows = design(x[j:j+CHUNK].astype(float),basis)
        scores[j:j+len(design_rows)] = np.clip(design_rows @ theta,0.,1.)
    return {k:scores[:,i] for i,k in enumerate(names)}
