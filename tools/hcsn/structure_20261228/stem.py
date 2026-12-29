"""Physically widen PRED by four recurrent inputs. Never modify the original model files."""
import numpy as np
from .ordered import Ordered,check,digest,graph
from ..generation_20261228.actor import FullWidth,encode
from ..native24_mapping_20261228.continuous import Readout


def original(model):
    return np.stack([np.column_stack(model.pair("heads."+name))
                     for name in ("CTRL","ACT","PRED")])


def write(core,base):
    check(base.shape==(3,4,1025) and base.dtype=="<f4","head order")
    # Transfer the PRED term into a new edge from the nonlinear channel.
    signal = np.zeros((*base.shape,5),"<f4")
    signal[...,0] = np.array([-1.,-1.,-.875],"<f4")[:,None,None]
    signal[...,2] = base
    signal[...,3] = base[2]
    rows = core.run(signal.reshape(-1,5))[:,3].reshape(base.shape)
    check(np.array_equal(rows,base+signal[...,0]*signal[...,3]),"installation mismatch")
    out = np.zeros((3,4,1029),"<f4")
    out[:,:,:1024] = rows[:,:,:1024]
    out[:,:,-1] = rows[:,:,-1]
    out[2,:,1024:1028] = np.eye(4,dtype="<f4")*.875
    return out


class Agent:
    def __init__(self,model,n,mode,weights,kernel,code):
        self.actor = model
        self.actor.used.clear()
        self.kind = mode
        self.memory = None
        self.weights = weights
        self.kernel = kernel
        self.ordered = Ordered(n,code,kernel if mode=="physical" else None)
        self.peak = 0.

    def score(self,frame):
        obs,lag,d,fee,ok = frame
        x = encode(obs[:,None],abs(obs[:,None]),fee[:,None],ok[:,None])
        h,r,self.memory = self.actor.forward(x,self.memory)
        check(self.actor.used==set(self.actor.tensors),"incomplete execution")
        p = r["PRED"][:,0]
        if self.kind=="frozen":
            return r["ACT"][:,0]
        if self.kind=="priced":
            return r["ACT"][:,0]+d*p-p
        q = self.ordered.observe(obs,lag)
        appended = d*(.125*p+.875*q)-p
        reference = np.stack([r[role][:,0]+appended for role in ("CTRL","ACT")],axis=1)
        if self.kind=="readonly":
            return reference[:,1]
        check(self.kind=="physical","unknown actor")
        z = np.column_stack((h[:,0],q)).astype("<f4")
        values = np.einsum("ik,rjk->irj",z,self.weights[:,:,:-1])+self.weights[None,:,:,-1]
        result = values[:,:2]+d[:,None]*values[:,2:3]
        self.peak = max(self.peak,float(abs(result-reference).max()))
        return result[:,1]
