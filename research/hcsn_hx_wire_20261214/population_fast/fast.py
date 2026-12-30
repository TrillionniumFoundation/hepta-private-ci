"""Fixed-age moment closure and a separate enclosure for the exact reference process."""
from pathlib import Path
import ctypes as ct
import sys,subprocess,tempfile
import numpy as np
from scipy.interpolate import CubicHermiteSpline
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'population'))
from model import arr,Queue,contract,pair,PANELS


def compile_lib():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/'fast.so'
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(HERE/'fast.cc'),
                        '-o',str(path)],check=True)
        lib = ct.CDLL(str(path))
    A = np.ctypeslib.ndpointer(np.float64,flags=('C_CONTIGUOUS','ALIGNED'))
    I = ct.c_int
    fields = [A,A,ct.c_double,A,I]
    for func,extra in [(lib.advance,[A,A,I,A]),(lib.adjoint,[A,A,A,A]),
                       (lib.reduce_queue,[I,A,A,I,I,A]),(lib.reduce_adjoint,[I,A,A,A,A]),
                       (lib.enclose,[I,A,A,A,A,A])]:
        func.argtypes = fields+extra
        func.restype = I
    return lib


class Reduced(Queue):
    """Panel A only. Also exposes the unchanged reference run and backward methods."""
    def __init__(self):
        self.h,self.q = contract(**PANELS['A'])
        z = np.arange(4097)/1024
        c,p,cx,px = pair(self.h,self.q,z)
        c[0],p[0],cx[0],px[0] = 0.,1.,0.,0.
        self.tab = CubicHermiteSpline(z,np.stack([c,p],1),np.stack([cx,px],1))
        self.coeff = arr(self.tab.c.transpose(1,0,2))
        self.lib = compile_lib()

    def solve(self,current,theta,K,dt=.5,dtheta=None,dcurrent=None,certificate=False):
        s = Solution()
        s.lib = self.lib
        u,th = arr(current),arr(theta)
        if u.ndim!=1 or th.shape!=(6,) or not (0<dt<=.5 and K*dt>=9 and K<=len(u) and int(K)==K):
            raise ValueError('Use a vector, six parameters, dt in (0,.5] ms and 9<=K*dt<=N*dt')
        if (not np.all(np.isfinite(u)) or not np.all(np.isfinite(th)) or np.min(u)<-.34
                or np.max(u)>1.13 or th[0]<8. or np.any(th[1:]<0)
                or np.any(th[1:]>[4.,.8,.3,1.,.0001])):
            raise ValueError('Signal or parameters exceed the verified range')
        tangent = certificate or dtheta is not None or dcurrent is not None
        dth = np.zeros_like(th) if dtheta is None else arr(dtheta)
        du = np.zeros_like(u) if dcurrent is None else arr(dcurrent)
        if du.shape!=u.shape or dth.shape!=th.shape or not np.all(np.isfinite(du)) or not np.all(np.isfinite(dth)):
            raise ValueError('Invalid tangent')
        s.args = (self.coeff,th,dt,u,len(u),int(K))
        s.out = np.zeros((len(u),16))
        s.du,s.dth,s.cert = du,dth,certificate
        rc = self.lib.reduce_queue(*s.args,dth,du,int(tangent),int(certificate),s.out)
        if rc or not np.all(np.isfinite(s.out)):
            raise ArithmeticError('Invalid state or tail mass underflow')
        s.spike,s.tangent = s.out[:,0],s.out[:,1]
        return s


class Solution:
    def _cost(self,cost):
        val = arr(cost)
        if val.shape!=self.spike.shape or not np.all(np.isfinite(val)):
            raise ValueError('One finite cost per sample is required')
        return val

    def reverse(self,cost):
        dth,du = np.zeros(6),np.zeros(len(self.out))
        rc = self.lib.reduce_adjoint(*self.args,self.out,self._cost(cost),dth,du)
        if rc or not np.isfinite(dth).all() or not np.isfinite(du).all():
            raise ArithmeticError('Adjoint failed')
        return dth,du

    def bounds(self,cost):
        if not self.cert:
            raise ValueError('Recompute the forward pass with certificate=True')
        result = np.zeros(4)
        rc = self.lib.enclose(*self.args,self.out,self.dth,self.du,self._cost(cost),result)
        if rc or not np.isfinite(result).all():
            raise ArithmeticError('Enclosure failed')
        return result.reshape(2,2)


def select_horizon(model,current,theta,cost,dtheta=None,dcurrent=None,dt=.5,
                   first=60,value_tol=1.e-4,tangent_tol=.02):
    """Offline validation policy. The derivative is always for a fixed chosen K."""
    N = len(current)
    if first<=0 or value_tol<=0 or tangent_tol<=0:
        raise ValueError('Positive initial age and error targets are required')
    K = min(N,max(int(first),int(np.ceil(9/dt))))
    records = []
    while True:
        solution = model.solve(current,theta,K,dt,dtheta,dcurrent,certificate=True)
        bracket = solution.bounds(cost)
        estimate = np.array([solution.spike@cost,solution.tangent@cost])
        radius = np.max(abs(bracket-estimate[:,None]),axis=1)
        accepted = bool(np.all(radius<=[value_tol,tangent_tol]))
        records.append(dict(K=K,approx=estimate.tolist(),enclosure=bracket.tolist(),
                            radius=radius.tolist(),accepted=accepted))
        if accepted or K==N:
            return solution,records
        K = min(N,2*K)
