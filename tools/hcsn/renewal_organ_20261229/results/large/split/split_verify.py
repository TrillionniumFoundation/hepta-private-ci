"""Stand-alone narrow reproduction. No full 0.1B, 0.5B or 1B allocation."""
from pathlib import Path
import sys, hashlib, math, json, gc
import numpy as np
from types import SimpleNamespace
ROOT=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(Path(__file__).parent),str(ROOT.parent)]
from hcsn.direct_stem_20261227 import program as comp
from hcsn.leased_stem_20261230 import model as core
import split_cell as sp

def check(c,n='check'):
    if not c:raise AssertionError(n)
def pin(source,h):
    a=Path(source).read_bytes()
    check(hashlib.sha256(a).hexdigest()==h,'source changed')
    return a
COMP='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081'
KERNEL='9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b'
LANE='f6d5f4e7d4896cca2b7bd728a49193b55799c98639322b26f7e880b92cac630b'
pin(comp.__file__,COMP);pin(core.__file__,KERNEL)
src=pin(ROOT/'large_lanes.py',LANE)

def columns(d,count):
    # Same arithmetic as dct_basis, but keep only a narrow column prefix.
    result=np.empty((d,count))
    c=np.arange(count,dtype='i8')[None,:]
    for start in range(0,d,64):
        r=np.arange(start,min(start+64,d),dtype='i8')[:,None]
        v=np.cos((math.pi/d)*(r+.5)*c)
        v*=math.sqrt(2./d)
        v[((2*r+1)*c)%(2*d)==d]=0.
        v[:,0]=1./math.sqrt(d)
        result[start:start+len(r)]=v
    return result

def limited(name,count):
    # DirectProgram.fill without the full-grid constructor or a model checkpoint.
    c=comp.config_for(name);d=c.width
    p=object.__new__(comp.DirectProgram);p.config=c;p.specs=comp.tensor_specs(c)
    p.basis=columns(d,count)
    p.head_weights={n:8/math.sqrt(d)*(comp.probe_matrix(n)@p.basis[:,:32].T) for n in comp.FAMILIES}
    return p

def loadsmall(p,all_layers=False):
    w={s.name:p.fill(s,0,s.numel).reshape(s.shape) for s in p.specs
             if all_layers or not s.name.startswith('blocks.')}
    heads=np.vstack([w['heads.'+f+'.weight'] for f in comp.FAMILIES])
    return w,heads

def newtable(seed):
    return sp.weights(np.random.default_rng(seed).choice([-1.,1.],(512,16)))

def base_unit():
    p=limited('smoke',64);w,h=loadsmall(p,True)
    check(np.array_equal(comp.dct_basis(64),p.basis))
    c=p.config
    old=np.zeros((28,71),'f4')
    old[:,:64]=h
    net=core.Stem(c,{k:v for k,v in w.items() if k.startswith(('input_','blocks.'))},
                  old,[1.],[1.])
    mem=old.copy()
    mem[4:8]=0.
    mem[4:8,64:68]=np.eye(4)
    alt=net.replace_readout(mem)
    x=np.zeros(32);states=[None]*3
    t=newtable(9029)
    kids={k:sp.initial(k) for k in ('dense','fold','tiny')}
    count=0;bad_mem=0;reject=0
    addresses=np.random.default_rng(41051).permutation(512)
    X=sp.keys(9)
    for idx in addresses:
        x[:9]=X[idx]
        old0,s0,f0=net.step(x,states[0])
        y,s1,f1=net.step(x,states[1])
        m,s2,f2=alt.step(x,states[2])
        v=sp.raw9(y)
        vh=sp.hidden9(f2,w['input_projection.weight'])
        check(sp.pulse(v)[idx]==1 and sp.pulse(vh)[idx]==1,'decode')
        try:
            if sp.pulse(sp.raw9(m))[idx]!=1:bad_mem+=1
        except ValueError:reject+=1
        for kind in kids:
            r,kids[kind]=sp.audited_step(kind,kids[kind],v,t)
            check(np.all(r*t[idx]>0),'new task')
        check(y.tobytes()==old0.tobytes() and f1.tobytes()==f0.tobytes()==f2.tobytes())
        for f in ('ready','boundary','memory'):
            check(getattr(s0,f).tobytes()==getattr(s1,f).tobytes()==getattr(s2,f).tobytes())
        for f in ('core_id','cursor','physical_time','receipt','receipt_cursor'):
            check(getattr(s0,f)==getattr(s1,f)==getattr(s2,f))
        states=[s0,s1,s2];count+=1
    check(reject+bad_mem>0)
    return dict(size='smoke',D=64,L=2,inputs=count,unchanged_logits=count*28,
                different_state_bytes=0,mem_as_raw_rejections=reject,mem_as_raw_wrong=bad_mem,
                hidden_fallback=count,all_child_decisions=3*16*count)

def sizes(name):
    p=limited(name,32);w,h=loadsmall(p)
    d=p.config.width;l=p.config.layers
    check((d,l) in ((1024,24),(2048,30),(2560,38)))
    r=2e-7*.375*math.sqrt(d)+.00101*.81*math.sqrt(d*l)+l*1e-9
    # Applied to any individual coordinate of the recovered 9-vector.
    eps=math.sqrt(2.)*(3*2e-8+8*r/math.sqrt(d))+1e-5
    check(eps<.06)
    codes=sp.keys(9).astype('f8')
    I=w['input_projection.weight']
    H=h[:9].astype('f8')
    perturb=sp.READ.astype(float)@H
    mx=0.;alt=0.;count=0;bad=0
    for i,code in enumerate(codes):
        state0=I[:,:9]@code
        direction=perturb[i%9]
        scale=r/np.linalg.norm(direction)
        for s in (-1,1):
            state=state0+s*scale*direction
            sensor=sp.raw9(H@state)
            sensor2=sp.hidden9(state,I)
            check(sp.pulse(sensor)[i]==1. and sp.pulse(sensor2)[i]==1.)
            mx=max(mx,float(abs(sensor-code).max()))
            alt=max(alt,float(abs(sensor2-code).max()))
            count+=1
        # Coordinates 29,30 lie outside the supported nine-bit domain.
        padded=np.zeros(32)
        padded[:9]=code
        padded[29:31]=-code[1]
        try:sp.pulse(sp.raw9(H@(I@padded)))
        except ValueError:bad+=1
    check(mx<eps and alt<eps and bad>0)
    return dict(size=name,D=d,L=l,physical_prefix_radius=r,component_bound=eps,synthetic_faces=count,
                sensor_error=mx,fallback_error=alt,off_domain_rejections=bad,
                rejected_bound_sqrt1p5=(mx>math.sqrt(1.5)*(3*2e-8+8*r/math.sqrt(d))+1e-5),
                extra_dense_tail_MAC=4*d*d,extra_reused_tail_upper_MAC=4*d*513,
                analog_extra_MAC=16*d+32*513,hidden_extra=9*d,
                parameter_reuse_readout_rows=9)

def stream():
    rng=np.random.default_rng(870283)
    ids=np.r_[np.zeros(80,int),np.arange(512),np.arange(511,-1,-1),rng.integers(0,512,size=4096)]
    X=sp.keys(9)
    t0=newtable(5199);t1=sp.weights(-t0)
    ks=('dense','fold','tiny')
    lower={k:10. for k in ks}
    s={k:sp.initial(k) for k in ks}
    max_fixed=max_changed=0.
    for i,idx in enumerate(ids):
        t=t0 if i<2048 or (i%2==0) else t1
        p=sp.pulse(X[idx].astype(float)+rng.uniform(-.05999,.05999,9))
        check(p[idx]==1.)
        y={}
        for k in ks:
            y[k],s[k]=sp.step(k,s[k],p,t)
            lower[k]=min(lower[k],float(min(y[k]*t[idx])))
        diff=float(max(abs(y['dense']-y['fold'])))
        if i<2048:max_fixed=max(diff,max_fixed)
        else:max_changed=max(diff,max_changed)
    check(max_fixed<1e-10 and max_changed>.01)
    check(lower['dense']>.18 and lower['fold']>.18 and lower['tiny']>.2)
    return dict(steps=len(ids),decisions=len(ids)*48,minimum=lower,
                dense_fold_fixed_error=max_fixed,dense_fold_changed_error=max_changed,
                standard_first=2048,alternating_tail=len(ids)-2048)

def boxed():
    # All four corners, each 5-bit word; the maps are monotone for fixed controls.
    signs=sp.keys(5).astype('f8')
    b=np.repeat([0.,0.,1.,1.],32);a=np.repeat([0.,1.,0.,1.],32)
    low=[]
    for drive in np.tile(signs,(4,1)).T:
        b,a=sp.renew(b,a,drive)
        low.append(float(min(16*drive*(b-5/12))))
    check(low[3]<0<low[4])
    return dict(worst_tiny=low,cases=128)

def analog_delta():
    """Only O(D*513) changed columns, thin products and 0.1B synthetic residuals."""
    p=limited('0.1B',544)
    d=p.config.width;s=p.config.effective_residual_scale
    U=p.basis[:,32:]
    t=newtable(89192)
    # DirectProgram.fill out[:,4:517] before the F32 edit. Strips avoid materializing C.
    old=np.empty((d,513),'f4');cc=np.arange(d)[None,:]
    for lo in range(4,517,32):
        rr=np.arange(lo,min(lo+32,517))[:,None]
        strip=np.cos((math.pi/d)*(rr+.5)*cc)
        strip*=math.sqrt(2./d)
        strip[((2*rr+1)*cc)%(2*d)==d]=0.
        strip[:,0]=1/math.sqrt(d)
        old[:,lo-4:lo-4+len(rr)]=(.001*strip).T
    # Same typed assignment as pinned overwrite. Keep only changed columns.
    new=np.empty_like(old)
    new[:,:512]=old[:,:512].astype(float)-(2048/s)*U
    new[:,512]=old[:,512].astype(float)+(2048/s)*U.sum(1)
    T=(t.astype(float).T@U.T/2048).astype('f4')
    fac=sp.factor(T,new,old,s)
    rng=np.random.default_rng(6327801)
    ids=np.r_[np.arange(0,512,29),rng.integers(0,512,size=42),[0,0,511,511]]
    q=sp.initial('dense');vstate=sp.initial('dense')
    ins,h=loadsmall(p)
    x=sp.keys(9).astype(float)
    drive=(-1024/(3*math.sqrt(d))*(x@p.basis[:,:9].T)).astype('f4')
    bias=float(np.float32(.825+.9*1024))
    hi=np.full(513,64.)
    old64=old.astype(float);new64=new.astype(float)
    max_affine=0.;max_factor=0.;max_pre=0.;mx_unprojected=0.
    floor=10.;npair=0
    for idx in ids:
        h0=ins['input_projection.weight'][:,:9]@x[idx]
        direction=rng.normal(size=d)
        h0+=.119*direction/np.linalg.norm(direction)
        u=h0/np.sqrt(np.mean(h0*h0)+1e-6)
        drive0=drive@u+bias
        check(drive0[idx]<-101 and np.sum(drive0>100)==511)
        f=core.affine_coefficients(np.r_[drive0,bias],hi,.05,1.)
        b,a=q
        q=(f['db']*b+f['g']*a+f['rb'],f['da']*a+f['ra'])
        # Same frozen common residual, including synthetic admissible old mix.
        m0=rng.uniform(-2.25,3.75,513)
        other=rng.normal(size=d)
        shared=h0+.005*other/np.linalg.norm(other)
        parent=shared+s*(old64@m0)
        child=shared+s*(new64@(3*(q[0]-.375)))
        raw=sp.raw9(h[:9]@parent)
        yy,vstate=sp.audited_step('dense',vstate,raw,t)
        max_affine=max(max_affine,*(float(np.max(abs(i-j))) for i,j in zip(q,vstate)))
        direct=T@child
        predicted=sp.analog(fac,parent,m0,vstate[0])
        max_factor=max(max_factor,float(np.max(abs(direct-predicted))))
        max_pre=max(max_pre,float(np.max(abs(direct-yy))))
        mx_unprojected=max(mx_unprojected,float(np.max(abs(direct-T@parent))))
        floor=min(floor,float(np.min(direct*t[idx])))
        npair+=1
    check(max_affine<1e-12 and max_factor<1e-9 and floor>.18 and mx_unprojected>.1)
    return dict(size='0.1B',pulses=npair,outputs=npair*16,minimum=floor,
            kernel_max_error=max_affine,analogue_delta_max_error=max_factor,
            side_channel_versus_original_max_error=max_pre,uncompensated_max_error=mx_unprojected)

def packing():
    t=newtable(972393)
    coded=sp.pack(t)
    states={k:sp.initial(k) for k in ('fold','tiny')}
    alt={k:sp.initial(k) for k in ('fold','tiny')}
    for i,x in enumerate(sp.keys(9).astype(float)):
        p=sp.pulse(x)
        check(np.array_equal(sp.signs(p,coded),t[i]))
        for k in states:
            y,states[k]=sp.audited_step(k,states[k],x,t)
            z,alt[k]=sp.audited_step(k,alt[k],x,coded)
            check(z.tobytes()==y.tobytes() and all(a.tobytes()==b.tobytes() for a,b in zip(states[k],alt[k])))
    # Mixing packed weights before pulse saturation need not preserve bitwise superposition.
    trial=np.ones((512,16))
    trial[0,1:]=-1.; trial[1,:2]=-1.
    p=np.zeros(512);p[:2]=.5
    check(not np.array_equal(sp.signs(p,sp.pack(trial)),p@trial))
    return dict(bytes=coded.nbytes,entries=len(coded),equal_branch_outputs=2*512*16,
                fractional_input_failure=True)

def rollback():
    # Branch parameters can be rolled back immediately. State rollback needs a paired checkpoint.
    v=sp.keys(9).astype('f8')
    t=sp.weights(np.ones((512,16)))
    minus=sp.weights(-t)
    stats={}
    for kind in ('dense','fold','tiny'):
        s=sp.initial(kind)
        for row in v[:11]:_,s=sp.audited_step(kind,s,row,t)
        def run(state,weights):
            for row in v[11:22]:_,state=sp.audited_step(kind,state,row,weights)
            return state
        left=run(s,t)
        right=run(s,minus)
        expected,new=sp.audited_step(kind,left,v[22],t)
        after,bad=sp.audited_step(kind,right,v[22],t)
        replay,fixed=sp.audited_step(kind,run(s,t),v[22],t)
        check(expected.tobytes()==replay.tobytes() and all(x.tobytes()==y.tobytes() for x,y in zip(new,fixed)))
        err=float(max(abs(expected-after)))
        check((err==0)==(kind=='dense') and min(after)>0)
        stats[kind]=dict(parameter_only_max_error=err,paired_checkpoint_equal=True)
    return stats

def main(out):
    result=dict(compiler=COMP,kernel=KERNEL,lane=LANE)
    for label,fn in (('smoke',base_unit),('sensors',lambda:[sizes(s) for s in ('0.1B','0.5B','1B')]),
                     ('stream',stream),('warm',boxed),('rollback',rollback),('analog',analog_delta),('packing',packing)):
        result[label]=fn();print(label,result[label],flush=True);gc.collect()
    data=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    out=Path(out);out.mkdir(exist_ok=True)
    (out/'split_report.json').write_bytes(data)
    print(len(data),hashlib.sha256(data).hexdigest())
if __name__=='__main__':main(sys.argv[2])
