"""Local direct fields layered on a frozen handwritten switching readout."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
P=D.parent/'joint_belief_parts'
sys.path[:0]=[str(D),str(P)]
from holdout import load_frozen,load,consume,compact,tasks,model
from parts import np,training,check,get,data,field,design,observations,prediction,sha
from fields import evidence
from certify import verify
from protocol import estimate,budget

NAMES=('hcsn','ewma')
ARMS=('pst2','hybrid','near','local')
def switch(legacy,name,h,m):
    prior=legacy[name+'_prior']
    a=legacy['reduction']
    return (m@a[:4].astype(float)>=0)&(abs(prediction(h[:,:24],prior))<=a[4])
def matrix(h,g,arm):
    pair=h[:,[0,3]]*g[:,None]
    if arm in ('near','pst2'):return np.column_stack([h,pair])
    if arm in ('local','hybrid'):
        gate=1-(15/16 if arm=='local' else 1)*g[:,None]
        return np.column_stack([h[:,:24],gate*h,pair])
    raise ValueError('arm')
def center(legacy,name,n):
    out=np.zeros((2,n),'<f4')
    fixed=legacy[name+'_switch']
    out[:,:24]=fixed[:,:24];out[:,-2:]=fixed[:,24:]
    return out
def to_delta(x):return x[1].astype(float)-x[0].astype(float)
def make(folder,legacy,models):
    rows,plans,problems,err=training(folder)
    x=np.array([[{'+':1,'-':-1}[c] for c in r['observations']] for r in rows],dtype='i1')
    mass=evidence(legacy,x).sum(axis=2)
    for name in NAMES:
        p=problems[name+'_DMR']
        h=p['H']
        g=switch(legacy,name,h,mass)
        for arm in ARMS:
            Z=matrix(h,g,arm)
            middle=center(legacy,name,Z.shape[1])
            old=middle.copy()
            old[:,-2:]=0
            check(np.array_equal(old[:,:24],p['prior'][:,:24]))
            rms=np.r_[p['rms'][:24],np.sqrt(np.maximum((Z[:,24:]**2).mean(axis=0),1e-12))]
            yield name,arm,g,dict(p,H=Z,prior=old,middle=middle,rms=rms),rows,plans[name]
