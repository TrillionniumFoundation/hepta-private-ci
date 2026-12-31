"""Pinned PF modules on invented vectors only. No speech or VM."""
from pathlib import Path
import sys
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import pacoustic_field as f


def fail(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("invalid operation accepted")


def check(root):
    modules = f.bind(root)
    mg,tr,mr = modules
    x = np.eye(32)
    w = np.zeros((2,32))
    w[:,0] = [.25,-.25]
    protect = x[:,0:1]
    def patch(e):
        return mr.minimum_margin_patch(w,x[0]+e*x[1],1,.5,protected_basis=protect,max_update_norm=1.)
    fail(lambda:patch(0))
    fail(lambda:patch(1/f.Q))
    l,r,t = patch(1)
    new = mr.apply_margin_patch(w,l,r,expected_field_sha256=t["base_field_sha256"])
    fail(lambda:mr.apply_margin_patch(new,l,r,expected_field_sha256=t["base_field_sha256"]))
    f.need(np.allclose(new[:,0],w[:,0]) and np.allclose(new[:,1],[-.5,.5]),"protection")
    rng = np.random.default_rng(4213)
    z = rng.integers(-f.Q,f.Q,(360,32),dtype=np.int64)
    z[:,0] = f.Q
    labels = z[:,3]>0
    out,_ = f.recover(modules,z,labels,np.arange(len(z)),"control",dict(direct=[],static=slice(16,None)))
    f.need(np.max(abs(out["static"][:,16:]))<1e-10,"off block")
    leaf = mg.leaf(z,np.zeros((len(z),2)),range(len(z)),"old")
    fail(lambda:mg.merge(leaf,leaf))
    fail(lambda:tr.transport(leaf,f.T,source_coordinate_id="wrong",target_coordinate_id="new"))
    X = np.array([[4096,0],[4096,0],[4096,31],[4096,32],[4096,60]])
    hits = f.ambiguity(X,np.array([1,0,1,0,1],bool))
    q = np.array([1024,2000])
    minimum = f.guard(q,X,hits)
    f.need(hits.tolist()==[1,1,1,1,0] and
           np.max(X[hits]@q)+8*sum(abs(q))<minimum<=X[-1]@q,"conflicts")
    print("pacoustic PF controls passed")


if __name__=="__main__":
    check(Path(sys.argv[1]))
