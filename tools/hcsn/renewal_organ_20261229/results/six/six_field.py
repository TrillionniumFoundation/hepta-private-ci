"""Separate audio child: overwrite the core projections in paired physical lanes.
Durations are specified as half-lives of the homogeneous b coefficient in ticks.
"""
import numpy as np,hashlib
from six_encoding import matrix,batches,CENTER,SCALE
from six_wave import encoded
from grid_stem import front,run

def child(parent,fast=3.,slow=9.,gain=.25,bias=.3):
    # Original readout preserved as archival data only and unused by this child. Use the same layout and positive theta spectrum.
    p={n:(a.copy() if n in ('memory_weights','rates','readout') else np.zeros_like(a)) for n,a in parent.items()}
    i=np.arange(31)
    p['input_projection.weight'][i,i+1]=1.
    p['input_projection.weight'][i+32,i+1]=-1.
    # Two reserved lanes supply a constant norm floor, with no port-0 read.
    p['input_projection.bias'][[31,63]]=[.75,-.75]
    for l,half in enumerate((fast,slow)):
        root='blocks.%d.'%l
        dt=np.log(2.)/(.75*half)
        if not .05<dt<1.:raise ValueError('clock')
        p[root+'time.bias'].fill(np.log((dt-.05)/(1-dt)))
        p[root+'drive.bias'].fill(bias)
        for sign,v in ((1,i),(-1,i+32)):
            p[root+'drive.weight'][v,v]=gain
            p[root+'out.weight'][v,i]=sign*.25
            p[root+'out.weight'][v,i+32]=-sign*.25
        # All gate matrices and biases zero, gate=1/2.
    return {n:(a if n in ('rates','memory_weights','readout') else a.astype('<f4').astype(float)) for n,a in p.items()}
def summary(original,new):
    def digest(a):return hashlib.sha256(np.ascontiguousarray(a,dtype='<f4').tobytes()).hexdigest()
    if set(new)!=set(original):raise ValueError('wrong layout')
    entries={}
    for k,v in sorted(new.items()):
        if v.shape!=original[k].shape or not np.isfinite(v).all():raise ValueError('tensor')
        a=original[k].astype('<f4')
        b=v.astype('<f4')
        entries[k]=dict(before=digest(a),after=digest(b),size=int(a.size),
            patterns_changed=int(np.sum(a.view('<u4')!=b.view('<u4'))),
            values_changed=int(np.sum(a!=b)),nonzero=int(np.count_nonzero(b)))
    return entries
def flip(x,lens):
    i=np.clip(lens[:,None]-1-np.arange(x.shape[1])[None,:],0,None)
    return x[np.arange(len(x))[:,None],i]
def encoded_child(c,p,clear=False):
    # h[:, :31] includes the input skip exactly once. Do not count it as new memory.
    return run(c,p,np.full(p.shape[:2],.01),clear=clear)[:,:,:31]-p[:,:,1:]
def arith(p,half=(3.,9.)):
    # Two scalar exponential filters per lane, with the same RMS scale and nominal b clocks.
    x=p[:,:,1:]
    history=[]
    for t in half:
        u=x/np.sqrt(1.e-6+(np.sum(x*x,axis=2,keepdims=True)+.75**2)/32.)
        r=2.**(-1./t)
        b=np.zeros_like(u[:,0])
        h=np.empty_like(u)
        for i in range(u.shape[1]):
            b=r*b+(1.-r)*u[:,i]
            h[:,i]=b
        history.append(.125*h)
        x=x+history[-1]
    return sum(history)
def compare(core,z,lens,arms):
    port=front(encoded(z),CENTER,SCALE)
    common=dict(matrix(core,z,lens,('context',)))['context']
    n,t,_=z.shape
    for family,runear in [('h',lambda x:encoded_child(core,x)),('e',arith),
                         ('r',lambda x:encoded_child(core,x,True)),('s',lambda x:x[:,:,1:])]:
        group=[k for k in arms if k[0]==family]
        if not group:continue
        x=runear(port)
        if family=='s':
            j=np.arange(t)[None,:]
            def lag(i):return x[np.arange(n)[:,None],np.clip(j+i,0,lens[:,None]-1)]
            x,y=lag(-6),lag(6)
        elif family=='r':y=x
        else:y=flip(runear(flip(port,lens)),lens)
        for k in group:
            if k[1:]=='sum':a=x+y
            elif k[1:]=='diff':a=x-y
            elif k[1:]=='both':a=np.concatenate((x+y,x-y),axis=2)
            else:raise ValueError('mode')
            yield k,np.concatenate((common,a),axis=2).astype('<f4')
def expand(c,frames,offset,arms):
    if not set(arms)<={'hsum','hdiff','hboth','esum','ediff','eboth','rsum','sdiff','sboth'}:raise ValueError('arm')
    bank={k:np.empty((len(frames),217 if k.endswith('both') else 186),dtype='<f4')for k in arms}
    for ids,lens,ix,keep in batches(frames,offset):
        for k,x in compare(c,frames[ix],lens,arms):bank[k][ix[keep]]=x[keep]
    return bank
