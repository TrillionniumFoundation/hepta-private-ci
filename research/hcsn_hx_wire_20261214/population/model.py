"""HX cohort population. Durations in ms, current in nA, hazard in inverse ms."""
from pathlib import Path
import ctypes as ct
import sys,subprocess,tempfile
import numpy as np
from scipy.interpolate import CubicHermiteSpline

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'debt_put'))
from solution import contract,pair,PANELS

REST = .32
DT = .5
BIN = 5.
THETA = np.array([18.,2.5,.8,.3,1.,.0001])


def compile_lib():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/'population.so'
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(HERE/'queue.cc'),
                        '-o',str(path)],check=True)
        lib = ct.CDLL(str(path))
    arr = np.ctypeslib.ndpointer(np.float64,flags=('C_CONTIGUOUS','ALIGNED'))
    fields = [arr,arr,ct.c_double,arr,ct.c_int,arr,arr]
    lib.advance.argtypes = fields+[ct.c_int,arr]
    lib.adjoint.argtypes = fields+[arr,arr]
    lib.advance.restype = lib.adjoint.restype = ct.c_int
    return lib


def arr(x):
    return np.ascontiguousarray(x,np.float64)


class Queue:
    def __init__(self,kind='A'):
        self.h,self.q = contract(**PANELS[kind])
        z = np.arange(4097)/1024
        c,p,cx,px = pair(self.h,self.q,z)
        c[0],p[0],cx[0],px[0] = 0.,1.,0.,0.
        self.tab = CubicHermiteSpline(z,np.stack([c,p],1),np.stack([cx,px],1))
        self.coeff = arr(self.tab.c.transpose(1,0,2))
        self.lib = compile_lib()

    def run(self,current,theta=THETA,dt=DT,dtheta=None,dcurrent=None):
        current,theta = arr(current),arr(theta)
        if (current.ndim!=1 or theta.shape!=(6,) or dt<=0 or theta[0]<=0 or theta[4]<0
                or theta[5]<0 or not np.all(np.isfinite(theta))):
            raise ValueError('Invalid signal, step or model vector')
        tangent = dtheta is not None or dcurrent is not None
        dtheta = np.zeros(6) if dtheta is None else arr(dtheta)
        dcurrent = np.zeros(len(current)) if dcurrent is None else arr(dcurrent)
        if dtheta.shape!=theta.shape or dcurrent.shape!=current.shape:
            raise ValueError('Shape mismatch in tangent')
        out = np.empty((len(current),13))
        rc = self.lib.advance(self.coeff,theta,dt,current,len(current),dtheta,dcurrent,int(tangent),out)
        if rc or not np.all(np.isfinite(out)):
            raise ValueError('State or probability went out of range')
        return out

    def backward(self,current,theta,spike,cost,dt=DT):
        current,theta,spike,cost = map(arr,(current,theta,spike,cost))
        if (current.ndim!=1 or theta.shape!=(6,) or current.shape!=spike.shape
               or cost.shape!=spike.shape or dt<=0 or theta[0]<=0):
            raise ValueError('Invalid adjoint dimensions or time scale')
        dtheta,dcurrent = np.empty(6),np.empty_like(current)
        if self.lib.adjoint(self.coeff,theta,dt,current,len(current),spike,cost,dtheta,dcurrent):
            raise ArithmeticError('Adjoint failed')
        return dtheta,dcurrent
