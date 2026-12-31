"""Factor a bounded 9-input controller into the last renewal layer and editable output rows."""
import math,hashlib,json
import numpy as np
from large_ram import materialize,digest,check,raw
from clock_draw import save,sha
import scan_machine as sm
from hcsn.leased_stem_20261230.model import affine_coefficients
from hcsn.direct_stem_20261227.program import FAMILIES
WIDTH=9
COUNT=1<<WIDTH
OFFSET=4
SIGNAL=slice(OFFSET,OFFSET+COUNT)
REF=OFFSET+COUNT
ALL=slice(OFFSET,REF+1)
AMP=2048.
GAIN=1024.
# 5 feedback bits, 3 action, 2 count, 3 repeat, 2 boundary and one validity bit
ROWS=(12,13,14,15,4,20,21,22,0,1,8,9,10,5,6,16)
WEIGHT_PIN='71b4a46eef7d30ebefe04292434a4ebd63a2a79f003bec12aa5de8f3fbe3d584'
def bits(index):
    v=np.asarray(index)
    check(v.dtype.kind in 'iu'and v.ndim==1 and len(v)and v.min()>=0 and v.max()<COUNT,'address')
    return ((v.astype('i8')[:,None]>>np.arange(8,-1,-1))&1)*2.-1.
def signals():
    a=sm.weights()
    check(a.shape==(COUNT,len(ROWS))and digest(a)==WEIGHT_PIN,'signal table')
    return a
def slot(r,suffix):
    return 'heads.'+FAMILIES[r//4]+'.'+suffix,r%4
def matrix(w):
    return np.vstack([w['heads.'+n+'.weight'] for n in FAMILIES]).astype(float),np.concatenate(
        [w['heads.'+n+'.bias']for n in FAMILIES]).astype(float)
def head(w,h):
    W,b=matrix(w)
    return h@W.T+b
def dct_program(p):
    return p.basis[:,32:32+COUNT]
def prefix(p):return 'blocks.%d.'%(p.config.layers-1)
def diff_state(w):
    return {k:digest(v)for k,v in w.items()}
def aggregate(ids):
    return sha(json.dumps(ids,sort_keys=True,separators=(',',':')).encode())
def overwrite(p,w):
    """Save only modified tensors for undo. All earlier layers are untouched."""
    k=prefix(p)
    names=[k+op+'.'+field for op in ('drive','time','gate')for field in ('weight','bias')]
    names.append(k+'out.weight')
    names+=sorted({slot(i,t)[0]for i in ROWS for t in ('weight','bias')})
    undo={n:w[n].copy()for n in names}
    d=p.config.width
    check(d>=REF+1,'width')
    address=bits(np.arange(COUNT))
    u=p.basis[:,:WIDTH]
    w[k+'drive.weight'][SIGNAL]=(-GAIN/(3.*math.sqrt(d)))*(address@u.T)
    w[k+'drive.weight'][REF]=0.
    w[k+'drive.bias'][ALL]=.825+.9*GAIN
    for op,bias in [('time',64.),('gate',0.)]:
        w[k+op+'.weight'][ALL]=0.
        w[k+op+'.bias'][ALL]=bias
    # In ideal arithmetic the added final hidden vector is 3 AMP U (b_ref - b_i).
    U=dct_program(p)
    factor=AMP/p.config.effective_residual_scale
    out=w[k+'out.weight']
    out[:,SIGNAL]=out[:,SIGNAL].astype(float)-factor*U
    out[:,REF]=out[:,REF].astype(float)+factor*U.sum(1)
    return undo
def specialize(p,w,table):
    check(table.shape==(COUNT,len(ROWS))and np.all(abs(table)==1),'grammar')
    values=table.astype(float).T@dct_program(p).T/AMP
    for row,y in zip(ROWS,values):
        k,i=slot(row,'weight');w[k][i]=y
        k,i=slot(row,'bias');w[k][i]=0.
def restore(w,undo):
    for k,v in undo.items():w[k][:]=v
def changes(w,undo):return {k:int((w[k]!=v).sum())for k,v in undo.items()}
def step(c,w,x,state=None,observe=False):
    """Dense batched NumPy version. Complete state for renewal. No address lookup in forward."""
    check(x.ndim==2 and x.shape[1]==32 and np.isfinite(x).all()and np.max(abs(x))<=1,'numeric32')
    N=len(x)
    h=x.astype(float)@w['input_projection.weight'].T+w['input_projection.bias']
    if state is None:
        b=np.full((c.layers,N,c.width),c.initial_boundary)
        a=np.full_like(b,c.initial_ready)
        oldmem=np.full((N,4),.5)
        ticks=0
    else:
        b,a,oldmem,ticks=state
        check(b.shape==a.shape==(c.layers,N,c.width)and oldmem.shape==(N,4),'state')
    b1=np.empty_like(b);a1=np.empty_like(a)
    proof={}
    for i in range(c.layers):
        name='blocks.%d.'%i
        v=h/np.sqrt(np.mean(h*h,axis=1,keepdims=True)+c.rms_eps)
        def project(x,s):return x@w[name+s+'.weight'].T+w[name+s+'.bias']
        drive=project(v,'drive')
        q=affine_coefficients(drive,project(v,'time'),c.dt_min,c.dt_max)
        b1[i]=q['db']*b[i]+q['g']*a[i]+q['rb']
        a1[i]=q['da']*a[i]+q['ra']
        mix=6.*(b1[i]-.375)/(1.+np.exp(-np.clip(project(v,'gate'),-700,700)))
        if observe and i==c.layers-1:proof=dict(drive=drive[:,ALL].copy(),input=h.copy())
        h=h+c.effective_residual_scale*project(mix,'out')
    mem=np.exp(-1.)*oldmem-np.expm1(-1.)*b1[-1,:,:4]
    check(np.isfinite(h).all() and 0.<=min(a1.min(),b1.min())and max(a1.max(),b1.max())<=1.,'flow')
    return h,(b1,a1,mem,ticks+1),proof
def inputs(index):
    x=np.zeros((len(index),32));x[:,:WIDTH]=bits(index);return x
def audit(ids,proof,b):
    drive=proof['drive']
    select=drive[np.arange(len(ids)),ids]
    nxt=drive.copy();nxt[np.arange(len(ids)),ids]=np.inf
    check(select.max()<-20 and nxt.min()>20,'switching margin')
    z=b[-1,:,REF,None]-b[-1,:,SIGNAL]
    peak=z[np.arange(len(ids)),ids]
    gap=2*peak-abs(z).sum(1)
    check(gap.min()>.02,'history invariant')
    return dict(match_max=float(select.max()),others_min=float(nxt.min()),gap_min=float(gap.min()),
                min_pulse=float(peak.min()),peak_tail_sum=float(abs(z).sum(1).max()))
def vector_test(d,size):
    p,w,info=materialize(size)
    origin=diff_state(w);t=signals()
    undo=overwrite(p,w);specialize(p,w,t)
    detail=changes(w,undo);child=diff_state(w)
    ids=np.arange(COUNT)
    h,state,q=step(p.config,w,inputs(ids),observe=True)
    result=head(w,h)[:,ROWS]
    proof=audit(ids,q,state[0])
    minimum=float((result*t).min())
    check(minimum>.05,'address errors')
    print('decoded',size,result.shape,minimum,proof['gap_min'],flush=True)
    f=d/'signals.npy'
    with f.open('xb')as fp:np.save(fp,result,allow_pickle=False)
    # Reverse all bits independently, then specialize back, without re-running the body.
    specialize(p,w,-t)
    reverse=head(w,h)[:,ROWS]
    check(np.array_equal(result,-reverse),'negative control')
    specialize(p,w,t);check(np.array_equal(result,head(w,h)[:,ROWS]),'positive control')
    check(diff_state(w)==child,'exact restore of child')
    restore(w,undo);check(diff_state(w)==origin,'exact restore of base')
    save(d,'lanes.json',dict(base=info,initial=aggregate(origin),edited=aggregate(child),
          changed={k:detail[k]for k in detail if detail[k]},addresses=COUNT,logits=result.size,
          min_signed_logit=minimum,max_signed_logit=float((result*t).max()),proof=proof,
          table=digest(t),numerical=sha(f.read_bytes()),negative_control=True,restored=True))
