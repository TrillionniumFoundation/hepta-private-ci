"""Wide physical role assembly, with disjoint CLINC and Alarm input addresses."""
from pathlib import Path
from hashlib import sha256
import numpy as np
if __package__:
    from . import hia_child as h
else:
    import hia_child as h

m,need=h.m,h.need
SCALES={"0.5B":(2048,30),"1B":(2560,38)}
WIDTH=1024
BATCH=256
ORIGINAL=("turn","clinc","alarm")
NAMES=ORIGINAL+("draft","stress")


def layout(n):
    need(n in (2041,2553),"height")
    # Half-open bounds [row start,row end,col start,col end].
    return {"stress":(0,n,0,84),"draft":(0,961,84,756),"clinc":(0,1017,756,906),
            "alarm":(1017,2029,906,968),"reserve":(0,n,968,986),"turn":(0,48,986,1024)}


def extract(x,name):
    lo,hi,a,b=layout(len(x))[name]
    need(x.shape==(len(x),WIDTH),"matrix")
    return x[lo:hi,a:b]


def stress(n):
    # Walsh signs with distinct 12-bit masks, including the constant column.
    masks=(np.arange(84)*1543)%4096
    parity=np.array([i.bit_count()%2 for i in range(4096)],dtype="<i8")
    return 12*(1-2*parity[np.arange(n)[:,None]&masks[None,:]])


def codes(n):
    need(n in (2041,2553),"address domain")
    x=(np.arange(32)[:,None]>>np.arange(5))&1
    basis=np.column_stack((np.ones(32,dtype=int),x,x[:,:1]*x[:,1:],x[:,1]*x[:,2],x[:,1]*x[:,3]))
    bits=(np.arange(n)[:,None]>>np.arange(12))&1
    out=(1.-2.*((bits@basis.T)&1))/np.sqrt(32.)
    need(np.array_equal(out[:2048],m.codes(min(n,2048))),"legacy prefix")
    return out


def empty(weights,scale):
    d,l=SCALES[scale]
    n=d-7
    bank=m.Bank(Path(weights),scale,np.zeros((min(n,2048),WIDTH),dtype="<i8"))
    need((bank.cfg.width,bank.cfg.layers)==(d,l) and m.act.J==7,"profile")
    code=codes(n)
    if n>2048:
        p=bank.w["input_projection.weight"].astype(float)
        inverse=np.sqrt(1/64+bank.cfg.rms_eps)*np.linalg.solve(p.T@p,p.T)
        coeff=code[2048:]@inverse
        def put(key,val):
            field=bank.w[key][2055:]
            bank.changed+=int(np.count_nonzero(field!=np.asarray(val,dtype=field.dtype)))
            field[:]=val
        for name,slope,bias in (("gate",48.,-36.),("drive",.55,0.),("time",0.,0.)):
            put("blocks.0."+name+".weight",coeff*slope if slope else 0.)
            put("blocks.0."+name+".bias",bias)
        bank.x=code.astype("<f4")
        bank.inp=slice(7,d)
        bank.initial=bank.x@p[bank.out].T
        bank.writable=bank.w[h.TENSOR][bank.out,bank.inp].T
        bank.base=bank.digest()
    need(bank.writable.shape==(n,WIDTH) and not bank.writable.any(),"blank")
    return bank


def install(bank,name,values):
    need(name in NAMES,"protected")
    target=extract(bank.writable,name)
    need(type(values) is np.ndarray and values.dtype==np.dtype("<i8")
         and values.shape==target.shape and values.min()>=-12 and values.max()<=12,"type or bounds")
    need(not target.any() and values.any(),"occupied or empty")
    target[:]=values


def fork(parent):
    # Share read-only views and duplicate exactly one full F32 parameter matrix.
    other=h.fork(parent)
    for key,value in parent.w.items():
        if key!=h.TENSOR:
            need(np.shares_memory(value,other.w[key]) and not other.w[key].flags.writeable,"unshared")
    return other


def changes(one,two,name):
    delta=one.w[h.TENSOR].view("<u4")!=two.w[h.TENSOR].view("<u4")
    count=int(np.count_nonzero(delta))
    extract(delta[one.out,one.inp].T,name)[:]=False
    need(count and not delta.any(),"unexpected edits")
    return count


def read(bank,ids):
    # Each row is an independent one-event sequence. Read exclusively from the final latent.
    rows=[]
    for start in range(0,len(ids),BATCH):
        x=bank.x[ids[start:start+BATCH]]
        rows.append(m.dense_history(bank.w,bank.cfg,x[:,None])[:,0])
    latent=np.vstack(rows)
    raw=(latent[:,bank.out].astype(float)-bank.initial[ids])/bank.unit
    rounded=np.rint(raw).astype("<i8")
    err=np.abs(raw-rounded)
    need(np.isfinite(raw).all() and err.max()<.25,"rounding margin")
    return rounded,err,latent


def raw(x):
    return sha256(np.ascontiguousarray(x)).hexdigest()


def field(bank,latent,logical):
    # Diagnose the block-0 excitation matrix independently after the full physical sweep.
    w,cfg=bank.w,bank.cfg
    n=len(bank.x)
    for i in range(cfg.layers):
        key=f"blocks.{i}.out."
        need(not w[key+"bias"][bank.out].any(),"bias")
        if i:
            need(not w[key+"weight"][bank.out].any(),"unprotected")
    need(not w[h.TENSOR][bank.out,:7].any(),"ACT cross term")
    row_error,margin,residual=0.,float("inf"),0.
    col_error=np.zeros(n)
    table=logical.astype(float)
    for start in range(0,n,BATCH):
        index=slice(start,start+BATCH)
        x=bank.x[index]
        hid=x@w["input_projection.weight"].T+w["input_projection.bias"]
        z=hid/np.sqrt((hid*hid).mean(axis=1,keepdims=True)+cfg.rms_eps)
        def project(name):
            key="blocks.0."+name
            return z@w[key+".weight"].T+w[key+".bias"]
        b=m.c.r.flow(project("drive")[:,None],project("time")[:,None])[:,0]
        activation=m.c.r.sigmoid(project("gate"))*(6*(b-.375))
        g=activation[:,bank.inp].astype(float)*cfg.effective_residual_scale/bank.unit
        measured=(latent[index,bank.out].astype(float)-bank.initial[index])/bank.unit
        residual=max(residual,float(abs(measured-g@table).max()))
        k=np.arange(len(g))
        diag=g[k,start+k].copy()
        g[k,start+k]=0
        off=abs(g).sum(axis=1)
        margin=min(margin,float((abs(diag)-off).min()))
        row_error=max(row_error,float((abs(diag-1)+off).max()))
        g[k,start+k]=diag-1
        col_error+=abs(g).sum(axis=0)
    spectral=float(np.sqrt(row_error*col_error.max()))
    need(margin>0 and spectral<1 and row_error*12+residual<.25,"observation bound")
    return dict(margin=margin,n=n,unit=float(bank.unit),row_error=row_error,column_error=float(col_error.max()),
                spectral_error_bound=spectral,condition_bound=(1+spectral)/(1-spectral),measured_residual=residual,
                derived_bound=12*row_error+residual,linear_dimension=n*WIDTH)
