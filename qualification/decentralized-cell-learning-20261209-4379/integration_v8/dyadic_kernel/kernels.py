"""C and NumPy paths for identical perturbation-free scalar order."""
from pathlib import Path
import ctypes as ct,subprocess,hashlib
import numpy as np
root=Path(__file__).resolve().parent
FLAGS=['gcc','-shared','-std=c11','-fPIC','-O3','-fno-fast-math','-ffp-contract=off','-fexcess-precision=standard','-Wall','-Werror']
sha=lambda b:hashlib.sha256(b).hexdigest()
def compile_c(directory):
    target=Path(directory)/'libhcsn_action.so'
    src=root/'kernel.c'
    assert not target.exists()
    subprocess.run(FLAGS+[str(src),'-lm','-o',str(target)],check=True,capture_output=True,timeout=40)
    fn=ct.CDLL(str(target)).apply_transport
    fn.argtypes=[ct.c_size_t,ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_int]
    fn.restype=ct.c_int
    def run(A,X,mode=0):
        n=len(A)
        assert A.shape==(n,9,9) and X.shape==(n,3,7)
        assert A.flags.c_contiguous and X.flags.c_contiguous and A.dtype==X.dtype==np.float64
        y=np.empty((n,3,9),dtype=np.float64)
        if fn(n,A.ctypes.data,X.ctypes.data,y.ctypes.data,mode):raise ValueError('restricted domain')
        return y
    version=subprocess.check_output(['gcc','-dumpfullversion'],text=True).strip()
    return run,dict(compiler=version,flags=FLAGS,kernel_sha256=sha(src.read_bytes()))
def vectorized(A,X):
    n=len(A)
    assert A.shape==(n,9,9) and X.shape==(n,3,7) and A.dtype==X.dtype==np.float64
    assert np.isfinite(X).all() and np.isfinite(A).all()
    assert abs(A).sum(2).max()<2.1 and abs(X).sum(2).max()<1.1
    permitted=[(0,1,4,7,8),(0,1,2,8),(1,2,3,8),(2,3,6,8),(4,5),(1,2,5),(),(),()]
    for i,cols in enumerate(permitted):
        for j in range(9):
            if j not in cols:assert not A[:,i,j].any()
    x=X.transpose(2,0,1)
    p,q,r,s,u,v=x[:6]
    a=A.reshape(n,81).T[:,:,None]
    for k in range(24,0,-1):
        P=x[0]+(p*a[0]+q*a[9])/k
        Q=x[1]+(((p*a[1]+q*a[10])+r*a[19])+v*a[46])/k
        R=x[2]+(((q*a[11]+r*a[20])+s*a[29])+v*a[47])/k
        S=x[3]+(r*a[21]+s*a[30])/k
        U=x[4]+(p*a[4]+u*a[40])/k
        V=x[5]+(u*a[41]+v*a[50])/k
        if k==1:
            extra=(x[6]+s*a[33],p*a[7],((p*a[8]+q*a[17])+r*a[26])+s*a[35])
        p,q,r,s,u,v=P,Q,R,S,U,V
    return np.stack((p,q,r,s,u,v,*extra),axis=-1)
