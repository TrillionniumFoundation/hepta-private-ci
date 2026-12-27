"""Independent count from the existing integer CPU ledger. No fitting or selection."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from margin_review import ledger,OPTIONS
from scale_audit import check

HERE = Path(__file__).resolve().parent


def digest(blob):
    return sha256(blob).hexdigest()


def panels(file):
    keys,raw = ledger(file)
    n = len(OPTIONS)
    out = np.zeros((20,n),np.int64)
    for idx,(c,name,*_) in enumerate(keys):
        period = (int(name[-4:])-2016)//2
        check(0<=period<5 and c in (0,1))
        row = 10*c+2*period
        out[row:row+2] += raw[:,idx,:2].T
    check(np.abs(out).max()<2**29)
    return out.astype("<i4")


def count(exe,panel):
    n = panel.shape[1]
    check(panel.shape==(20,n) and str(panel.dtype)=="int32" and sys.byteorder=="little")
    data = n.to_bytes(4,"little")+panel.tobytes()
    p = subprocess.run([exe],input=data,stdout=subprocess.PIPE,check=True,timeout=420)
    table = np.frombuffer(p.stdout,"<i4").reshape(n,2)
    counts,first = table.T
    check(np.all((counts>=0)&(counts<=n-np.arange(n))) and np.all((first>=np.arange(n))&(first<=n)))
    check(np.array_equal(counts==0,first==n))
    return table


def direct(mat):
    x = mat.astype(np.int64)
    n = x.shape[1]
    expected = []
    for i in range(n):
        both = x[:,i,None]+x[:,i:]
        ids = np.flatnonzero((both[::2]>0).all(0)&(both[1::2]>=0).all(0))
        expected.append([len(ids),int(i+ids[0]) if len(ids) else n])
    return expected


def run(file):
    axes = panels(file)
    n = axes.shape[1]
    rng = np.random.default_rng(261227)
    trials = 0
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/"count"
        subprocess.run(["c++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                        "-o",exe,HERE/"mix_margin_count.cpp"],check=True)
        for size in [1,2,63,64,65,1023,1024,1025,2051]:
            for mat in (rng.integers(-1,6,(20,size),dtype=np.int32),np.zeros((20,size),np.int32),
                        np.tile(np.array([[1],[0]],dtype=np.int32),(10,size)),
                        axes[:,rng.integers(0,n,size)]):
                check(np.array_equal(count(exe,mat),direct(mat)))
                trials += 1
        results = count(exe,axes)
    good = np.flatnonzero(results[:,0])
    first = [] if not len(good) else [int(good[0]),int(results[good[0],1])]
    if first:
        both = axes[:,first].sum(1)
        check(np.all(both[::2]>0) and np.all(both[1::2]>=0))
    return dict(panel=digest(axes.tobytes()),rows=digest(results.tobytes()),n=n,unordered=n*(n+1)//2,
                passing=int(results[:,0].sum()),positive_rows=len(good),first=first,tests=trials,
                weights=[OPTIONS[j] for j in first],sums=[] if not first else both.tolist())


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
