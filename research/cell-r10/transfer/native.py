import ctypes as ct,subprocess,sys,tempfile
from pathlib import Path
import numpy as np
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'hia'))
import kernel
def build(t):
    kernel.kernels.clear()
    v=(-2**63+1,2**63-1)
    kernel.port('compareedge',dict(value=v,cut=v),False,
                lambda c,s,a,l,x,y:s(c('le',x,y),1,0),lambda x,y:int(x<=y))
    kernel.port('buy',dict(gap=(0,1000001),end=(0,1000002)),False,
                lambda c,s,a,l,x,y:s(c('lt',x,y),1,0),lambda x,y:int(x<y))
    f=kernel.build(t,p)
    lib=t/'walk.so'
    subprocess.run(['cc','-Wall','-Wextra','-Werror','-fPIC','-O3','-shared',str(p/'walk.c'),'-o',str(lib)],check=True)
    h=ct.CDLL(str(lib)).run
    P=ct.c_void_p;I=ct.c_int
    h.argtypes=[P,P,P,I,I,P,I,ct.c_double,P,P];h.restype=I
    return h,f
def make(h,f,m):
    nodes=[];params=[];roots=[]
    for (est,) in m._predictors:
        k=len(nodes);roots.append(k)
        for v in est.nodes:
            assert not v['is_categorical']
            if v['is_leaf']:
                nodes.append([-1,0,0]);params.append(v['value'])
            else:
                nodes.append([v['feature_idx'],v['left']+k,v['right']+k]);params.append(v['num_threshold'])
    n=np.asarray(nodes,dtype='<i8');r=np.asarray(roots,dtype='<i8');a=np.asarray(params,dtype='<f8')
    b=float(m._baseline_prediction[0,0]);edge=f['compareedge']
    def raw(x):
        x=np.ascontiguousarray(x,dtype='<f8');z=np.empty(len(x),dtype='<f8')
        assert x.ndim==2 and x.shape[1]==16
        assert h(n.ctypes.data,a.ctypes.data,r.ctypes.data,len(r),len(n),x.ctypes.data,len(x),b,z.ctypes.data,edge)==0
        return z
    return raw
