"""Checked sign compiler. A second terminal layer consumes the preterminal vector for the parent."""
import numpy as np
from large_lanes import (COUNT,ROWS,check,signals,specialize,overwrite,restore,step,head,prefix,slot,
    inputs,diff_state,aggregate,digest,affine_coefficients,materialize,save,AMP,dct_program)
from large_episodes import ROOTS

def sign_table(table):
    check(type(table) is np.ndarray and table.shape==(COUNT,len(ROWS))
          and table.dtype.kind in 'fiu','real matrix')
    # Copy before validation and use the same owned bytes in the compiler.
    a=np.array(table,copy=True,order='C',subok=False)
    check(np.all((a==1)|(a==-1)),'real signs')
    return a.astype('<f4')

def compile_checked(p,w,table):
    a=sign_table(table)
    specialize(p,w,a)
    return digest(a)

def table_tests():
    good=signals()
    z=good.copy()
    z[0,0]=np.inf
    nan=good.copy()
    nan[0,0]=np.nan
    bad=[good*1j,good+0j,good>0,good.astype(object),z,nan,good[:1],
         np.zeros_like(good),good.astype(float)*(1+2e-12),np.ma.array(good)]
    for item in bad:
        try:sign_table(item)
        except ValueError:continue
        raise RuntimeError('accepted invalid table')
    for dtype in [np.int8,np.float16,np.float32,np.float64]:
        check(np.array_equal(sign_table(good.astype(dtype)),good),'valid table')
    return dict(rejected=len(bad),accepted=4)

def parent_terminal(c,prior,v0,state=None):
    """Use prior weights and independent terminal state. Both lineages must see exactly the same inputs."""
    k='blocks.%d.'%(c.layers-1)
    if state is None:
        b=np.full(v0.shape,c.initial_boundary)
        a=np.full(v0.shape,c.initial_ready)
        mem=np.full((len(v0),4),.5)
        tick=0
    else:
        b,a,mem,tick=state
        check(b.shape==a.shape==v0.shape and mem.shape==(len(v0),4),'terminal state')
    def proj(x,name):return x@prior[k+name+'.weight'].T+prior[k+name+'.bias']
    v=v0/np.sqrt(np.mean(v0*v0,axis=1,keepdims=True)+c.rms_eps)
    f=affine_coefficients(proj(v,'drive'),proj(v,'time'),c.dt_min,c.dt_max)
    bn=f['db']*b+f['g']*a+f['rb']
    an=f['da']*a+f['ra']
    mix=6.*(bn-.375)/(1.+np.exp(-np.clip(proj(v,'gate'),-700,700)))
    h=v0+c.effective_residual_scale*proj(mix,'out')
    m=np.exp(-1.)*mem-np.expm1(-1.)*bn[:,:4]
    return h,(bn,an,m,tick+1)

def recover(prefix_state,tail):
    b,a,_,t=prefix_state
    x,y,m,j=tail
    check(t==j,'clock')
    b=b.copy()
    a=a.copy()
    b[-1]=x
    a[-1]=y
    return b,a,m.copy(),t

def equivalent(left,right):
    return left[-1]==right[-1] and all(np.array_equal(a,b) for a,b in zip(left[:3],right[:3],strict=True))

def test(d,size):
    tables=table_tests()
    p,w,info=materialize(size)
    check(aggregate(diff_state(w))==ROOTS[size][0],'base')
    undo=overwrite(p,w)
    compile_checked(p,w,signals())
    check(aggregate(diff_state(w))==ROOTS[size][1],'child')
    prior={**w,**undo}
    check(aggregate(diff_state(prior))==ROOTS[size][0],'parent view')
    dirs=[]
    cold=np.arange(COUNT)
    stream=np.random.default_rng(947426)
    ids=stream.integers(0,COUNT,size=(16,19))
    ids[:,0]=0
    ids[:,1]=(np.arange(16)%2)*511
    continuous=[inputs(x) for x in ids]
    off=stream.uniform(-1,1,(5,13,32))
    for label,xs in [('all_addresses',[inputs(cold)]),('history',continuous),('off_chart',off)]:
        s=t=u=None
        deltas=[]
        old=[]
        unchanged=[]
        hdiff=[]
        for x in xs:
            h,s,v=step(p.config,w,x,s,True)
            h0,t,_=step(p.config,prior,x,t)
            anchor,u=parent_terminal(p.config,prior,v['input'],u)
            check(np.array_equal(h0,anchor)and equivalent(recover(s,u),t),'old trajectory mismatch')
            actual=head(w,h)
            baseline=head(prior,h0)
            guarded=head(prior,anchor)
            check(np.array_equal(baseline,guarded),'old decision drift')
            ix=sorted(set(range(actual.shape[1]))-set(ROWS))
            deltas.append(actual[:,ix]-baseline[:,ix])
            unchanged.append(actual[:,ix])
            old.append(baseline[:,ix])
            hdiff.append(np.max(abs(h-h0)))
        dr=np.vstack(deltas)
        a0=np.vstack(old)
        a1=np.vstack(unchanged)
        # One further event with the original weights alone, using a contaminated or a recovered state.
        probe=inputs(np.arange(len(x))%COUNT)
        ref,r,_=step(p.config,prior,probe,t)
        raw,bad,_=step(p.config,prior,probe,s)
        ok,clean,_=step(p.config,prior,probe,recover(s,u))
        check(np.array_equal(ok,ref)and equivalent(r,clean),'resume')
        dirs.append(dict(kind=label,steps=len(xs),vectors=len(dr),untouched=ix,
           scalars=dr.size,drift_nonzero=int(np.count_nonzero(dr)),drift_max=float(np.max(abs(dr))),
           rms=float(np.sqrt(np.mean(dr*dr))),first=float(np.max(abs(dr[0]))),
           sign_changes=int(np.count_nonzero((a0>0)!=(a1>0))),argmax_changes=int(np.sum(a0.argmax(1)!=a1.argmax(1))),
           hidden_max=float(max(hdiff)),guarded_drift_max=0.,guarded_state_equal=True,
           resume_weights_only_hidden=float(np.max(abs(raw-ref))),
           resume_weights_only_readout=float(np.max(abs(head(prior,raw)-head(prior,ref)))),
           resume_weights_only_state_equal=equivalent(r,bad),resume_guarded_state_equal=True,
           parent_scores=digest(a0),edited_scores=digest(a1)))
    restore(w,undo)
    check(aggregate(diff_state(w))==ROOTS[size][0],'undo')
    save(d,'drift.json',dict(size=size,validation=tables,groups=dirs,
         added_weight_bytes=sum(v.nbytes for v in undo.values()),added_state_bytes_per_stream=(2*p.config.width+4)*8,
         layers=p.config.layers,restored=True))
