"""Quantised projection path for the structured 0.1B parent.

Every dot accumulates integers. Nonlinearities are still binary64. The grid
after each residual is deliberate. Confirm the hashes on each new target.
"""
import numpy as np
import terminal_cpu as tc
import hia_q38 as h


def quantize(x, bits):
    x=np.asarray(x,dtype=np.float64)
    tc.check(0<=bits<=40 and x.size>0 and np.isfinite(x).all() and
             np.max(np.abs(x))<2.**(60-bits),'quantizer range')
    return np.ascontiguousarray(np.rint(x*(1<<bits)),dtype=np.int64)


def maxabs(z):
    return max(abs(int(z.min())),abs(int(z.max())))


def grid(x,bits):
    return quantize(x,bits).astype(np.float64)/(1<<bits)


def contract(a,w,shift):
    tc.check(a.dtype==w.dtype==np.int64 and a.ndim==w.ndim==2 and
             a.shape[1]==w.shape[1],'dot shape')
    bound=maxabs(a)*maxabs(w)*a.shape[1]
    tc.check(bound<(1<<62),'dot product bound')
    z=np.einsum('ik,jk->ij',a,w,optimize=False)
    tc.check(z.dtype==np.int64 and maxabs(z)<=bound,'dot product range')
    return z.astype(np.float64)/(1<<shift)


def project(x,w,lhs=24,rhs=24):
    return contract(quantize(x,lhs),quantize(w,rhs),lhs+rhs)


def norm(x):
    z=quantize(x,20)
    tc.check(z.ndim==2 and z.shape[1]==1024,'normalization width')
    tc.check(maxabs(z)**2*1024<(1<<62),'norm bound')
    rms=np.sqrt(np.einsum('ik,ik->i',z,z,optimize=False).astype(float)/(1<<50)+1e-6)
    return x/rms[:,None]


def body(events,root):
    d=1024
    x,inv=np.unique(events.reshape(-1,32),axis=0,return_inverse=True)
    k=np.arange(d)
    loc=((2*k[:,None]+1)*k)%(4*d)
    loc=np.minimum(loc,4*d-loc)
    loc[:,0]=2*d+1
    with np.load(root/'0.1B.npz',allow_pickle=False) as z:
        def unpack(key):
            value=z[key][loc]
            value.flat[z[key+'_idx']]=z[key+'_patch']
            return value
        base=quantize(unpack('basis'),26)
        out=quantize(unpack('output').T,30)
        x=grid(project(x,z['input_projection.weight'])+z['input_projection.bias'],26)
        for layer in range(23):
            s=quantize(norm(x),24)
            def read(row,col):
                a=np.ascontiguousarray(s[:,np.argsort(col%d)])
                return contract(a,base,50)[:,row%d]
            def bias(site):
                return z['blocks.'+str(layer)+'.'+site+'.bias'].astype(np.float64)
            drive=read(k+17*layer+1,k+31*layer+3)+bias('drive')
            time=.5*read(k+29*layer+5,d-1-k+11*layer)+bias('time')
            gate=.5*read(k+37*layer+7,k+23*layer+9)+bias('gate')
            db,g,u,_,_=tc.coef(drive,time)
            b=db*.5+g*.5+u
            inp=quantize(6*(b-.375)*tc.expit(gate),23)
            x=grid(x+24**-.5*(contract(inp,out,53)+bias('out')),26)
    return x[inv.reshape(-1)].reshape(len(events),4,d)


def encode(lines,root,p):
    tc.check(len(lines)>0 and len(lines)%2==0,'two commands per pair')
    words,priority=tc.features(lines,root)
    raw=words[:,:,:14].reshape(-1,4,14)
    events=np.ones((len(raw),4,32),dtype='<f4')
    events[:,:,:14]=raw
    events[:,:,29:]=-1
    for i in range(3):
        events[:,i,29+i]=0
    states=body(events,root)
    s=norm(states.reshape(-1,1024))
    t=project(s,p['time_rows']).reshape(-1,4,24)
    times=grid(t[:,:,:21]+t[:,:,p['add_row']],26)
    co=quantize(tc.coef(np.full_like(times,-64.),times),38)
    fix=h.S-co[3]-co[4]
    tc.check(np.abs(fix).max()<=1 and not co[1].any(),'ready term')
    co[4]+=fix
    return co,states[:,-1],priority,raw


def latent(last,b,p):
    return grid(last+24**-.5*(project(3*(b-.375),p['out'],31,22)+p['bias']),28)
