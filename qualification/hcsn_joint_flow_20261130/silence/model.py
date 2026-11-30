"""Known-regime regenerative HCSN with adjoints and the upstream nonlinear control."""
import ctypes as ct
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import expm, expm_frechet

HERE=Path(__file__).resolve().parent
# The GitHub destination is .../qualification/<study>/silence/.
REF=HERE.parents[1]/'hcsn_reachable_rate_20261130'/'state'
if '--repo' in sys.argv:
    REF=Path(sys.argv[sys.argv.index('--repo')+1])/'qualification/hcsn_reachable_rate_20261130/state'
sys.path.insert(0,str(REF))
from replay import ScalarCell
from observer import Observer

DRIVES=(0.,.55,-.55)
DEFAULT=np.array([.04,-.56,.30])
INT=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')


def kernels(geom, theta):
    """Per-regime matrix and its three derivatives, including all cumulative rewards."""
    offset, gain, reset_pos=theta
    j=np.searchsorted(geom.x,reset_pos)
    if not 0<j<len(geom.x) or np.min(abs(geom.x-reset_pos))<1e-10:
        raise ValueError("Reset derivative requires an interior inter-node position")
    reset=np.zeros_like(geom.x)
    inv=1/(geom.x[j]-geom.x[j-1])
    reset[j]=(reset_pos-geom.x[j-1])*inv
    reset[j-1]=1-reset[j]
    dr=np.zeros_like(reset)
    dr[j-1:j+1]=[-inv,inv]
    mats=[]; grads=[]
    for drive in DRIVES:
        mu=offset+gain*drive
        trans,d_mu=expm_frechet(.25*geom.generator(mu,False),.25*geom.generator(mu,True))
        trans[0]=np.r_[0.,reset]
        d_mu[0]=0.
        d_reset=np.zeros_like(trans)
        d_reset[0,1:]=dr
        payoff=np.zeros((13,3))
        payoff[0,0]=1.
        payoff[1:,1:]=geom.quote+drive*geom.slope
        mat=np.block([[trans,trans@payoff],[np.zeros((3,13)),np.eye(3)]])
        def extend(d):
            return np.block([[d,d@payoff],[np.zeros((3,16))]])
        mats.append(mat)
        grads.append([extend(d_mu),extend(drive*d_mu),extend(d_reset)])
    return np.stack(mats),np.stack(grads)


def initial(geom):
    # Reset position in theta acts on releases; the saved initial state is an independent input.
    return np.r_[0.,geom.reset,np.zeros(3)]


class Runner:
    def __init__(self, shared, dtype=np.float64):
        self.dtype=dtype
        real=np.ctypeslib.ndpointer(dtype=dtype,flags='C_CONTIGUOUS')
        self.lib=ct.CDLL(str(shared))
        signature=[INT,ct.c_int,ct.c_int,ct.c_int,real,real,real,real,real,real]
        self.lib.dense_train.argtypes=signature
        self.lib.jump_train.argtypes=[INT]+signature
        self.lib.runs.argtypes=[INT,ct.c_int,INT,INT]
        self.lib.runs.restype=ct.c_int
        forward_signature=[INT,ct.c_int,ct.c_int,real,real,real]
        self.lib.dense_forward.argtypes=forward_signature
        self.lib.jump_forward.argtypes=[INT]+forward_signature

    @staticmethod
    def check_inputs(symbols,mats,init,mode,encoded):
        if symbols.ndim!=1 or not 0<len(symbols)<2**31 or mats.shape!=(3,16,16) or init.shape!=(16,):
            raise ValueError("Expected a nonempty 1D int32 stream, three 16-square matrices and a 16-state")
        if mode not in ('dense','jump'):
            raise ValueError("Unknown execution mode")
        if encoded is not None:
            keys,lengths=encoded
            if keys.ndim!=1 or keys.shape!=lengths.shape or not 0<len(keys)<2**31:
                raise ValueError("Expected equally sized nonempty 1D run arrays")

    def forward(self,symbols,mats,init,mode,encoded=None):
        self.check_inputs(symbols,mats,init,mode,encoded)
        out=np.empty(16,dtype=self.dtype)
        if mode=='dense':
            status=self.lib.dense_forward(symbols,len(symbols),16,mats,init,out)
        else:
            keys,lengths=encoded if encoded is not None else self.encode(symbols)
            status=self.lib.jump_forward(keys,lengths,len(keys),16,mats,init,out)
        if status==-2: raise ValueError("Invalid regime or duration")
        if status: raise MemoryError("Native workspace allocation failed")
        return out

    def encode(self, symbols):
        keys=np.empty_like(symbols); lengths=np.empty_like(symbols)
        n=self.lib.runs(symbols,len(symbols),keys,lengths)
        return keys[:n],lengths[:n]

    def apply(self, symbols, mats, dm, init, bar, mode, encoded=None):
        self.check_inputs(symbols,mats,init,mode,encoded)
        if dm.shape!=(3,3,16,16) or bar.shape!=(16,):
            raise ValueError("Expected three parameter derivatives per input regime and a 16-cotangent")
        out=np.empty(16,dtype=self.dtype);gx=np.empty(16,dtype=self.dtype);gm=np.empty_like(mats)
        args=(3,16,mats,init,bar,out,gx,gm)
        if mode=='dense':
            status=self.lib.dense_train(symbols,len(symbols),*args)
        else:
            keys,lengths=encoded if encoded is not None else self.encode(symbols)
            status=self.lib.jump_train(keys,lengths,len(keys),*args)
        if status==-2: raise ValueError("Invalid regime or duration")
        if status: raise MemoryError("Native workspace allocation failed")
        return out,gx,np.einsum('sab,spab->p',gm,dm)


def counterexample():
    witnesses=[]
    model=Observer()
    for raw in (0., .45, -.3):
        cell=ScalarCell()
        start=np.r_[cell.f,cell.p]
        # Both trajectories are identical for the first step, including the inherited price feedback.
        mu0=cell.step(raw)
        K=expm(.25*model.generator(mu0,False))
        K[0]=np.r_[0.,model.reset]
        frozen=start@K
        assert np.max(abs(frozen-np.r_[cell.f,cell.p])) < 1e-13
        drifts=[float(mu0)]; marks=[float(cell.mark)]
        for t in range(2,65):
            drifts.append(float(cell.step(raw))); marks.append(float(cell.mark))
            frozen=frozen@K
            if t in [2,8,64]:
                true=np.r_[cell.f,cell.p]
                witnesses.append(dict(raw=raw,ticks=t,initial_drift=mu0,final_drift=drifts[-1],
                    drift_range=float(np.ptp(drifts)),mark_range=float(np.ptp(marks)),
                    mass_L1=float(abs(true-frozen).sum()),actual_hit=float(true[0]),frozen_hit=float(frozen[0])))
    return witnesses
