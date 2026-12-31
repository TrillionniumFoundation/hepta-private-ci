"""Post hoc apples-to-apples cost of finite-domain specializations. No end-score memoization."""
import os,sys,json
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from benchmark import batches,extra
import numpy as np
from controls import events,need,Hcsn,Table,tier,R,bank,DT
import model
class Fold:
    def __init__(self,h):
        self.W=h.byrow
        high,low=h.ref
        self.mean=h.sum
        self.contrast=high-low
        self.low=low
        self.scale=h.s
        # Compile the seven-bit similarity into a radial function, independent of all task planes.
        self.radial=np.array(list(map(float,bank.G)),DT)
        self.projection=h.H.T/np.sqrt(np.float32(7/2048+1e-6))
        self.bias=h.bias
    def dot(self,x):
        i=x[:,0,:11].argmax(axis=1)
        g=1/(1+np.exp(-(x[:,1,20:27]@self.projection+self.bias)))
        return self.read(i,g)
    def read(self,i,g):
        return self.scale*(self.contrast*(self.W[i]@g[:,:,None])[:,:,0] + self.low*(g@self.mean.T))
    def radial_gate(self,x):
        i,j=model.ids(x)
        words=np.arange(128,dtype=np.uint8)
        hamm=np.bitwise_count(words[None,:]^j.astype(np.uint8)[:,None])
        return self.read(i,self.radial[hamm])
def run():
    x=events()
    h=Hcsn()
    t=tier.oracle()
    a=model.load()
    f=Fold(h)
    progs=dict(attention_algebra=a.collapsed,hcsn_frozen_dt=f.dot,hcsn_radial=f.radial_gate,
               table_i8=Table(t).forward)
    goal=h.forward(x)
    errors={}
    for k,fn in progs.items():
        y=fn(x)
        need(y.dtype==DT and tier.check(y.reshape(11,128,23))['pass'])
        errors[k]=float(abs(y-(goal if k.startswith('hcsn_') else a(x))).max())
    need(max(errors.values())<2e-5)
    return dict(single=batches(progs,x,9,True),batch=batches(progs,x,9,False),
                timing_extra=extra(progs,x),max_diff=errors)
if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
