"""Native HIA v9 ambiguity gate. Negative status means unresolved, never permission."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import numpy as np

UNIT=1<<24
EPS=1679


def words(act,verify,legal):
    a=np.asarray(act,float)
    v=np.asarray(verify,float)
    m=np.asarray(legal)
    if a.shape!=v.shape or a.shape!=m.shape or not a.ndim or a.shape[-1]!=4 or not a.size:
        raise ValueError('shape')
    if not ((np.abs(a)<=8.).all() and (np.abs(v)<=8.).all() and np.isin(m,[0,1]).all()):
        raise ValueError('domain')
    return np.ascontiguousarray(np.concatenate([np.rint(a*UNIT),np.rint(v*UNIT),m],axis=-1),dtype='<i8')


def reference(x):
    a,v,m=np.split(x,3,axis=-1)
    upper=np.where((m==1)&(v+EPS>0),a+EPS,-(1<<28))
    result=np.where(upper.max(axis=-1)<=0,0,-1)
    for i in range(4):
        others=np.max(np.delete(upper,i,axis=-1),axis=-1)
        valid=(m[...,i]==1)&(v[...,i]>EPS)&(a[...,i]-EPS>np.maximum(others,0))
        result=np.where(valid,i+1,result)
    return result


class NativeGuard:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path=Path(tmp)/'q24_guard.so'
        src=Path(__file__).with_name('q24_guard.hepta').read_bytes()
        r=build_core(assemble_program(src),path,backend='native',kind='shared',
                     foreign_buffer_exports=(('q24_guard',1<<20),))
        if not r['ok'] or sha256(path.read_bytes()).hexdigest()!=r['artifact_sha256']:
            raise ValueError('native build')
        self.info={k:r[k] for k in ('target','core_sha256','artifact_sha256',
                                    'implementation_sha256','machine_text_bytes','exports')}
        self.info['source_sha256']=sha256(src).hexdigest()
        self.lib=ct.CDLL(str(path.resolve()))
        self.fn=self.lib.q24_guard
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*2
        self.fn.restype=ct.c_uint64

    def __call__(self,act,verify,legal):
        x=words(act,verify,legal)
        y=np.empty(x.shape[:-1],'<i8')
        if x.nbytes>1<<20:
            raise ValueError('buffer extent')
        status=self.fn(x.ctypes.data,x.nbytes,y.ctypes.data,y.nbytes)
        if status or not np.array_equal(y,reference(x)):
            raise ArithmeticError('native guard mismatch')
        return y
