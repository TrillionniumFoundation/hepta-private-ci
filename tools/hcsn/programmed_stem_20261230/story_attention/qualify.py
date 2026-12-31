"""Complete-domain readout, interventions, pulse separation and a scope-limited edit."""
import math,json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import model
from controls import (Hcsn,Table,Packed,events,pins,tier,sha,need,addr,counter,SLOTS,DT,R)
def peak(a):return float(np.abs(a).max())

def simple(v,t):
    need(v.shape==t.shape and t.ndim==2 and t.shape[1]==23 and v.dtype==DT and np.isfinite(v).all())
    signed=v*t
    used=t!=0
    z=signed[used]
    reject=(z<.90)
    return dict(bits=len(z),wrong=int((z<=0).sum()),below=int(reject.sum()),
                role_pass=int((signed[:,:5]>=.90).all(axis=1).sum()),
                event_pass=int(((signed>=.90)|(~used)).all(axis=1).sum()),margin=float(z.min()),
                false_positive_inactive=int((np.abs(v[~used])>=.90).sum()))
def baseline(v,t):
    z=v.reshape(11,128,23)
    r=tier.check(z)
    m=z[t==0]
    need(r['pass'])
    return dict(summary=r,digest=sha(z.tobytes()),inactive=int(len(m)),
                inactive_max=peak(m),inactive_high=int((np.abs(m)>=.90).sum()))
def details(count):
    return dict(arrays=count,elements=sum(a['count'] for a in count.values()),
                nonzero=sum(a['nonzero'] for a in count.values()),
                physical_bytes=4*sum(a['count'] for a in count.values()))
def invalid(t,x):
    trials=[x[:1].astype(float),x[:1,:1],x[:0]]
    for event,axis,val in [(0,0,0),(0,12,1),(0,0,np.nan),(0,1,1),(1,23,0),(1,22,2),(1,27,1)]:
        v=x[:1].copy()
        v[0,event,axis]=val
        trials.append(v)
    for v in trials:
        try:t(v)
        except ValueError:continue
        raise ValueError('bad query admitted')
    return len(trials)

def local(a,x,y):
    # Counterfactual weights only, no changes to the build or scores delivered to the text pipeline.
    # Add on source 7, question byte 5 (5, carry=0). Toggle bit 0 of its digit.
    weights={k:v.copy() for k,v in a.w.items()}
    slot=7*128+5
    col=23
    old=weights['ffout'][slot,col]
    weights['ffout'][slot,col]*=-1
    test=model.Attention(weights)
    z=test(x)
    flips=np.argwhere((y>0)!=(z>0)).tolist()
    need(flips==[[slot,5]] and np.argwhere(y!=z).tolist()==flips)
    weights['ffout'][slot,col]=old
    restored=model.Attention(weights)
    need(restored.payload()==a.payload() and np.array_equal(y,restored(x)))
    return dict(edited_floats=1,changed_logits=len(flips),changed_signs=flips,byte_undo=True,
                address=[7,5],output=5,old=float(y[slot,5]),new=float(z[slot,5]))

def clean():
    labels=tier.oracle()
    t=labels.reshape(R,23)
    x=events()
    need(np.array_equal(addr(x),SLOTS))
    a=model.load()
    h=Hcsn()
    direct=Table(labels)
    compressed=Packed(labels)
    recomp=model.compile_plane(labels)
    need(recomp.payload()==a.payload())
    y,tr=a.forward(x,inspect=True)
    need(np.array_equal(y,a(x)) and np.all(tr['active']==1) and np.array_equal(tr['index'],SLOTS))
    need(not tr['first'].any())
    paths=dict(transformer=y,transformer_last=a.forward(x,last=True),
               transformer_algebra=a.collapsed(x),hcsn_physical=h.physical(x),
               hcsn_tied=h.forward(x),hcsn_contracted=h.contracted(x),
               direct=direct.forward(x),packed=compressed.forward(x))
    verdicts={k:baseline(v,labels) for k,v in paths.items()}
    errors={k:peak(v-(paths['hcsn_physical'] if k.startswith('hcsn_') else y))
            for k,v in paths.items()}
    need(max(errors.values())<2e-5)
    nofuture=tr['initial'].reshape(11,128,-1)
    need(all(np.all(r==r[0]) for r in nofuture))
    removed={}
    for k in ('Q','K','V','Q_content','constant_logits','residual1','residual2','ffn','rms1','rms2','norms','source'):
        alt=a.forward(x,remove=k)
        removed[k]=dict(**simple(alt,t),changed=int((alt!=y).sum()))
    stats={k:[float(tr[k].min()),float(tr[k].max())] for k in ('source_attention','amplitude','active')}
    return dict(streams=R,bits=int((t!=0).sum()),checks=verdicts,within_family_max_abs=errors,
             params=dict(transformer=details(a.stats()),hcsn_active=details(h.counts()),
                         table_bytes=direct.t.nbytes,packed_bytes=compressed.nbytes(),
                         arbitrary_code_lower_bytes=math.ceil((R*math.log2(5)+10000)/8)),
             attention_trace=stats,first_output_future_invariant=True,coverage=int(len(set(tr['index']))),
             source_pins=pins(),payload_sha256=sha(a.payload()),negative_input=invalid(a,x),
             local_example=local(a,x,y),ablate=removed)

def gaps():
    a=model.load()
    h=Hcsn()
    x=events()
    t=tier.oracle().reshape(R,23)
    direct=Table(t.reshape(11,128,23))
    keep=(h.forward(x),a(x),direct.forward(x))
    out=[]
    for gap in (0,1,2,4,8,16,32,64):
        pairs={}
        blank=None
        for kind in (('empty','queries') if gap else ('empty',)):
            v=counter(x,gap,kind)
            # Evaluate the actual sequence in chunks, with only the last query attended.
            z=np.concatenate([a.forward(v[k:k+128],last=True) for k in range(0,R,128)])
            b,g=h.state(v)
            q=h.dense(b,g)
            m,n=h.refreshed(b,g)
            if blank is not None:
                need(all(np.array_equal(s,r) for s,r in zip(blank,(z,b,g,q))))
            else:blank=(z,b,g,q)
            # Input-only filtering: no programmed source axis is occupied in a silent interval.
            need(not v[:,1:-1,:11].any())
            filtered=v[:,[0,-1],:]
            for reduced,known in zip((h.forward(filtered),a(filtered),direct.forward(filtered)),keep):
                need(np.array_equal(reduced,known))
            pairs[kind]=dict(hcsn=simple(q,t),attention=simple(z,t),hcsn_rebalanced=simple(m,t),
                active_rows=n,boundary_contrast=float(b[0,0]-b[0,1]),filtered_exact=True)
        out.append(dict(gap=gap,profiles=pairs))
    times=[]
    for dt in (.10,.20,.35,.50,.75,.95):
        b,g=h.state(x,dt=dt)
        q=h.dense(b,g)
        m,n=h.refreshed(b,g)
        times.append(dict(dt=dt,raw=simple(q,t),rebalanced=simple(m,t),active=n,
                          boundary_contrast=float(b[0,0]-b[0,1])))
    return dict(inserted=out,unencoded_dt_hcsn_only=times)
if __name__=='__main__':
    need(__debug__)
    print(json.dumps(dict(clean=clean(),synthetic=gaps()),indent=1,sort_keys=True))
