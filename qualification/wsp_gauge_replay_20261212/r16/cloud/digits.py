"""Public UCI optical digits. Third corpus with separately sampled splits."""
import os
os.environ.update(MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
import time,hashlib,gzip,json,traceback
from pathlib import Path
"""Single-model, parameter-only prior correction for a ReLU softmax MLP.

No access to examples, statistics of activations, sibling models or task labels.
A,b are hidden parameters, W,c are the output parameters, all in row order.
"""
import numpy as np


def _relative(v):
    return v / v.mean()


def _channels(A, b, W):
    # Remove inactive on [0,1]^d and input-independent channels. Constant
    # channels affect the intercept but never an input derivative.
    live = (b + np.maximum(0., A).sum(1) > 0.) & (np.linalg.norm(A, axis=1) > 0.)
    vectors = np.column_stack((A[live], b[live]))
    if not len(vectors):
        return None
    scales = np.linalg.norm(vectors, axis=1)
    unit = vectors / scales[:, None]
    # Collapse positive-ray clones before assigning a vote per channel.
    representative, idx = np.unique(unit.round(12), axis=0,
                                    return_index=True, return_inverse=True)[1:]
    combined = np.zeros((len(representative), len(W)), dtype=float)
    np.add.at(combined, idx.ravel(), W[:, live].T * scales[:, None])
    return unit[representative, :-1], combined.T


def geometry(A, b, W, c):
    """Return relative affine heights, relative positive mass and logit scale."""
    A, b, W, c = [np.asarray(x, dtype=float) for x in (A, b, W, c)]
    if (A.ndim != 2 or W.ndim != 2 or A.shape[0] != W.shape[1]
            or b.shape != (len(A),) or c.shape != (len(W),) or len(W) < 3):
        raise ValueError('invalid matrix shapes')
    if not all(np.isfinite(x).all() for x in (A, b, W, c)):
        raise ValueError('invalid parameters')
    channels = _channels(A, b, W - W.mean(axis=0))
    if channels is None:
        return None
    U, V = channels
    G = V @ U
    singular = np.linalg.svd(G, compute_uv=False)
    if np.sum(singular > singular[0] * 1.e-7) != len(W) - 1:
        return None
    heights = 1. / np.linalg.norm(np.linalg.pinv(G, rcond=1.e-7), axis=0)
    norm = np.linalg.norm(V, axis=0)
    active = norm > norm.max() * 1.e-10
    mass = np.maximum(0., V[:, active] / norm[active]).sum(1)
    if mass.min() <= 0.:
        return None
    return _relative(heights), _relative(mass), float(np.linalg.norm(G, axis=1).mean())


def plan(measurement, mixing=.30, gate=True):
    """A bias edit is the tuple (row, intercept increment). -1 means abstain."""
    if measurement is None:
        return -1, 0.
    height, mass, scale = measurement
    rank = height ** (1. - mixing) * mass ** mixing
    k, other = np.argsort(rank)[:2]
    gap = rank[k] / rank[other]
    if gate and (rank[k] >= .72 or gap >= .86):
        return -1, 0.
    signal = min(np.log(.80 / rank[k]), -np.log(gap))
    delta = scale * min(.46, .75 * max(.10, signal))
    return int(k), float(delta)


def edit(A, b, W, c):
    """Return a new bias vector. Never change source tensors in place."""
    row, delta = plan(geometry(A, b, W, c))
    out = np.array(c, dtype=float, copy=True)
    if row >= 0:
        out[row] += delta
    return out

def run():
 import torch as t
 import sklearn
 from sklearn.datasets import load_digits
 from sklearn.model_selection import train_test_split
 t.set_num_threads(1)
 x,y=load_digits(return_X_y=True); out.update(torch=t.__version__,sklearn=sklearn.__version__,data=hashlib.sha256(x.tobytes()+y.tobytes()).hexdigest())
 x=t.tensor(x/16,dtype=t.float32);y=t.tensor(y,dtype=t.long)
 def test(net,idx):
  with t.no_grad():
   s=net(x[idx]);ok=s.argmax(1)==y[idx]
   return [float(ok[y[idx]==k].float().mean())for k in range(10)]
 for i in range(6):
  a,te=train_test_split(np.arange(len(y)),test_size=.30,random_state=4518+i,stratify=y)
  tr,va=train_test_split(a,test_size=200,random_state=5113+i,stratify=y[a])
  gen=np.random.default_rng(9561+i)
  for k in [-1]+list(range(10)):
   for ratio in ([1.]if k==-1 else [.05,.2]):
    keep=np.ones(len(tr),bool)
    if k>=0:
     sel=np.where(y[tr].numpy()==k)[0];gen.shuffle(sel)
     keep[sel[max(1,int(len(sel)*ratio)):]]=False
    idx=tr[keep]; t.manual_seed(1181+i)
    net=t.nn.Sequential(t.nn.Linear(64,96),t.nn.ReLU(),t.nn.Linear(96,10))
    optim=t.optim.Adam(net.parameters(),lr=.015,weight_decay=.0001)
    for step in range(96):
     optim.zero_grad()
     t.nn.functional.cross_entropy(net(x[idx]),y[idx]).backward()
     optim.step()
    base=test(net,te)
    state=[p.detach().numpy().copy() for p in net.parameters()]
    pred,amount=plan(geometry(*state))
    bias=net[2].bias
    with t.no_grad():
     if pred>=0:bias[pred]+=amount
     direct=test(net,te)
     bias.copy_(t.tensor(state[-1]));assert test(net,te)==base
    net.requires_grad_(False);bias.requires_grad_(True)
    opt=t.optim.Adam([bias],lr=.05)
    for step in range(64):
     opt.zero_grad()
     t.nn.functional.cross_entropy(net(x[va]),y[va]).backward()
     opt.step()
    out['rows'].append(dict(split=i,k=k,ratio=ratio,pred=pred,amount=amount,base=base,edit=direct,bp=test(net,te)))
 out['stage']='complete'
out={'rows':[]}
try:run()
except Exception as ex:out['failure']=[type(ex).__name__,str(ex).splitlines()[0][:160]]
Path('r16.json.gz').write_bytes(gzip.compress(json.dumps(out,allow_nan=False).encode(),mtime=0))
