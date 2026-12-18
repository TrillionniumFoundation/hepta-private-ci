"""Pinned, public, offline first-action observations only."""
import os, sys, json, gzip, hashlib
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
PANEL=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'
if not PANEL.exists():PANEL=HERE.parent/'r13'
cases=PANEL/'wsp'/'cases.npz'
split=PANEL/'organic'/'split.json.gz'
assert hashlib.sha256(cases.read_bytes()).hexdigest()=='118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9'
assert hashlib.sha256(split.read_bytes()).hexdigest()=='f5b262b35052ff4433d4b75863e1a54d0d67acb1b6743a77ed305ece504d9283'
with np.load(cases) as f:
    flags=f['X']
    y,owner,source,fold,prefix=f['Z'].T
N=len(y)
X=np.column_stack([flags,np.ones(N)])
Y=np.eye(27)[y]
alias=np.unique(flags,axis=0,return_inverse=True)[1]
DOMAIN=['airline','retail']
domain=np.full(N,-1)
with gzip.open(split) as f:
    records=json.load(f)
for name,_,_,_,_,start,n,h in records:
    s=slice(start,start+n)
    assert (domain[s]==-1).all() and (fold[s]==h).all()
    domain[s]=DOMAIN.index(name)
assert np.bincount(domain).tolist()==[4358,11249]
assert not np.intersect1d(owner[domain==0],owner[domain==1]).size
for h in range(5):
    with np.load(split.parent/f'acct{h}.npz') as f:
        assert np.array_equal(flags[f['rows']],np.unpackbits(f['flags'],axis=1)[:,:61])


def folds():
    for f in range(20):
        s,k=divmod(f,5)
        te=np.flatnonzero((source==s)&(fold==k))
        tr=np.flatnonzero((source!=s)&(fold!=k)&~np.isin(prefix,prefix[te])&~np.isin(alias,alias[te]))
        for field in (source,owner,prefix,alias):
            assert not np.intersect1d(field[tr],field[te]).size
        yield f,[tr[domain[tr]==j] for j in (0,1)],[te[domain[te]==j] for j in (0,1)]
