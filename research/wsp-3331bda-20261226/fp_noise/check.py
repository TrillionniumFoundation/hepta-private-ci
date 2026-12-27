"""C++20 integer bounds and real policy interfaces. All compilation is local and temporary."""
from ranges import HERE, np, I, S, F, ceil, coefficients, poisson_weights
from contextlib import contextmanager
import ctypes as ct
import subprocess
import tempfile


def exact(a):
    a=np.asarray(a,dtype=float)
    assert np.isfinite(a).all() and np.max(abs(a))<8.
    return np.stack([np.floor(a*S),np.ceil(a*S)],axis=-1).astype('i8')


def pair(p):
    a=p.numerator*S
    b=p.denominator
    return a//b,ceil(a,b)


def measurements(s,confusion):
    emit=np.full((6,2,2),S,dtype='i8')
    for o in s['history']:
        y=o['observation']
        r=F(o['reliability'])
        for k in (0,1):
            prob=r*F(confusion[k][y])+(1-r)*F(confusion[1-k][y])
            assert 0<prob<=1
            emit[o['observation_tick']-1,k]=pair(prob)
    return emit


@contextmanager
def compiled():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        path=tmp+'/bounds.so'
        subprocess.run(['g++','-O3','-std=c++20','-Wall','-Wextra','-Werror','-shared','-fPIC',
                        '-fno-strict-overflow',str(HERE/'bounds.cpp'),'-o',path],check=True)
        lib=ct.CDLL(path)
        arr=np.ctypeslib.ndpointer(dtype='i8',flags='C_CONTIGUOUS')
        lib.kernels.argtypes=[arr]*3
        lib.kernels.restype=None
        lib.policy.argtypes=[arr]*10
        lib.policy.restype=ct.c_int
        lib.enclose_tanh.argtypes=[arr,arr,ct.c_int]
        lib.enclose_tanh.restype=None
        yield lib


def kernels(lib,outer):
    a=coefficients(outer)
    b=poisson_weights()
    assert a.shape==(65,2) and b.shape==(449,4,2)
    p=np.empty((12,33,33,2),dtype='i8')
    lib.kernels(a,b,p)
    lo,hi=p[:,:,:,0],p[:,:,:,1]
    assert ((lo<=hi)&(lo>=0)&(hi<=S)).all()
    assert (lo.sum(-1)<=S).all() and (hi.sum(-1)>=S).all()
    return p


class Bound:
    def __init__(self,lib,outer,actor,context):
        self.lib=lib
        self.tables=kernels(lib,outer)
        self.actor=actor
        self.confusion=actor.artifact['confusion']
        self.ctx=context
        self.params=tuple(exact(actor.network[k]) for k in ('w1','b1','w2','b2'))
        assert [a.shape for a in self.params]==[(48,85,2),(48,2),(4,48,2),(4,2)]
        self.checks=0
        self.cache={}

    def enclose(self,p,state):
        self.checks+=1
        mass,bank,pub=self.actor.represent(p,state)
        # A dyadic shift computed on the candidate, not on the unknown parent.
        center=self.actor.network['w1'][:,43:]@np.r_[mass,bank]
        assert abs(center).max()<32
        shift=np.rint(S*center).astype('i8')
        assert shift.shape==(48,) and pub.shape==(43,)
        times=(.25,.5,.75,1.5)
        indices=[3*times.index(t)+1+d for t,d in zip(p['duration'],p['drive'],strict=True)]
        prior=int(p['prior_distance']*16)
        assert len(indices)==6 and min(indices)>=0 and max(indices)<=11
        assert prior in (2,6,12) and 0<=state['tick']<=6
        schedule=np.array(indices+[state['tick'],prior],dtype='i8')
        emit=measurements(state,self.confusion)
        result=np.empty((6,2),dtype='i8')
        success=self.lib.policy(self.tables,*self.params,schedule,exact(pub),emit,shift,result)
        if not success:
            return None
        assert (result[:,0]<=result[:,1]).all()
        return result

    def choose(self,p,state):
        a=self.enclose(p,state)
        if a is None:
            return None
        legal=self.ctx.legal(p,state)
        ix=np.flatnonzero(legal)
        j=int(ix[a[ix,0].argmax()])
        # Allow exact ties against later indices, per the original argmax contract.
        if all(i==j or int(a[j,0])>=int(a[i,1])+int(i<j) for i in ix):
            return j
        return None
