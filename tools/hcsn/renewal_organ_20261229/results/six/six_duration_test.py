"""Synthetic-only consistency, oracle and time tests. No corpus files opened."""
import os,sys,json,io,time,math
from pathlib import Path
from functools import lru_cache
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import six_duration as sd

SEED=62190
counts=(4,4,4,25,10,4)

def synth(rng,n=240):
    # Different prototypes, independent label order for each slot.
    proto=[.50*rng.normal(size=(k,1,31))+.28*rng.normal(size=(k,6,31)) for k in counts]
    quiet=rng.normal(scale=.15,size=31);quiet[24]=-3.0
    z={'frames':[],'offset':[0],'meta':[],'alignment':[]}
    ys=np.stack([rng.permutation(np.arange(n)%k) for k in counts],axis=1)
    for i,row in enumerate(ys):
        pad=rng.integers(0,6,size=7)
        if i%4==0:pad[1:-1]=0
        pad[1:-1]*=rng.integers(0,2,size=5)
        if i==0:pad[:]=0
        x=[];marks=[]
        for j,k in enumerate(row):
            x.extend([quiet]*int(pad[j]));a=len(x)
            d=int(rng.integers(5,14))
            # explicit integer time boundaries
            for h in range(6):
                w=(d*(h+1)+3)//6-(d*h+3)//6
                x.extend([proto[j][k,h]]*w)
            marks.append([a,len(x)])
        x.extend([quiet]*int(pad[6]))
        u=np.asarray(x)+rng.normal(scale=.11,size=(1,31))+rng.normal(scale=.27,size=(len(x),31))
        z['frames'].append(np.rint(512*u).astype('<i2'))
        z['offset'].append(len(x)+z['offset'][-1])
        z['meta'].append([1+i%17,i%2,*row]);z['alignment'].append(marks)
    z['frames']=np.vstack(z['frames'])
    for key in ('offset','alignment','meta'):z[key]=np.asarray(z[key],dtype='<i4')
    return z

def piece(z,i):
    a,b=z['offset'][i:i+2]
    return z['frames'][a:b]

def direct(m,x):
    # Enumerate every path of word segments. Conditional on each arc its label
    # is independent, so maximize over its entire alphabet before recursion.
    t=len(x);u=np.column_stack([sd._features(x),np.ones(t)])
    lo,hi=m['limits'].T
    @lru_cache(None)
    def arc(j,s,d):
        best=-math.inf;chosen=-1
        v=[]
        for h in range(6):
            a=s+(d*h+3)//6;b=s+(d*(h+1)+3)//6
            v.append(u[a:b].sum(0))
        for y in range(counts[j]):
            idx=sum(counts[:j])+y
            mu,st,g,t0,supported=m['lengths'][:,idx]
            if not supported:continue
            a=m['bias'][idx]-.5*((math.log(d)-mu-g*(math.log(t)-t0))/st)**2-math.log(d*st)
            for h in range(6):
                a+=v[h]@m['frame'][idx,h]
                a+=(v[h]@m['segment'][idx,h])*(6/d)
            if a>best:best=a;chosen=y
        return best,chosen
    def silent(which,length):
        mean,std=m['silence'][which]
        x=math.log(1+length)
        return -.5*((x-mean)/std)**2-x
    best=-math.inf;path=None;num=0
    def visit(j,t0,score,prefix):
        nonlocal best,path,num
        if j==6:
            ans=score+silent(1,t-t0);num+=1
            if ans>best:best=ans;path=prefix
            return
        rem=t-int(sum(lo[j+1:]))
        for width in range(int(lo[j]),int(hi[j])+1):
            for s in range(t0,rem-width+1):
                if j==0:delay=silent(0,s)
                else:
                    a,b,c=m['gaps'][j-1]
                    delay=(a if s==t0 else b+(s-t0-1)*c)
                val,label=arc(j,s,width)
                visit(j+1,s+width,score+val+delay,prefix+[(label,(s,s+width))])
    visit(0,0,0,[])
    return [x[0] for x in path],[x[1] for x in path],best,num

def test_oracle(m,rng):
    errors=[];total=0
    for minimum in (1,2,5,6,10):
        ref=dict(m,limits=np.tile([minimum,minimum+1],(6,1)).astype('<i4'))
        for room in (0,2,3,4):
            x=rng.integers(-700,700,(6*minimum+room,31),dtype='<i2')
            ids,spans,score,checked=direct(ref,x)
            a,b,c=sd.predict_detail(ref,x)
            assert a==ids and b==spans and abs(c-score)<1e-8
            errors.append(abs(c-score));total+=checked
    n=0
    for pars in m['gaps']:
        for i in range(10):
            y=rng.normal(size=56);y[:i]=-np.inf
            vals,trace=sd._gap_step(y,pars)
            for t in range(len(y)):
                q=[y[v]+(pars[0] if v==t else pars[1]+(t-v-1)*pars[2]) for v in range(t+1)]
                assert 0<=trace[t]<=t and np.isclose(vals[t],max(q)) and np.isclose(vals[t],q[trace[t]])
                n+=1
    return dict(phrases=len(errors),enumerated_paths=total,max_abs_error=max(errors),gap_endpoints=n)

def stress(m,rng):
    # Envelope of integer lengths from public inventory. No real frames or scores.
    lo=np.array([9,12,6,5,9,16]);hi=np.array([63,70,53,60,76,82])
    limits=np.stack([np.floor(.55*lo),np.ceil(1.2*hi)+2],axis=1).astype('<i4')
    ref=dict(m,limits=limits)
    out={}
    for n in (141,248,393):
        x=rng.integers(-600,600,(n,31),dtype='<i2')
        sd.predict(ref,x)
        timings=[]
        for j in range(12):
            x=rng.integers(-600,600,(n,31),dtype='<i2')
            t=time.perf_counter()
            ans=sd.predict(ref,x)
            timings.append(time.perf_counter()-t)
            assert all(0<=v<k for v,k in zip(ans,counts))
        out[n]=dict(runs=len(timings),median_ms=float(np.median(timings))*1e3,
                    p95_ms=float(np.quantile(timings,.95))*1e3,max_ms=max(timings)*1e3,
                    projected_3300s=float(np.mean(timings))*3300)
    return dict(limits=limits.tolist(),milliseconds_by_frames=out)

def schema(m,z,mask,rng):
    # Deliberately contaminate all held-out labels and features and every speaker/mode.
    aux={k:v.copy() for k,v in z.items()}
    aux['meta'][:,:2]=-500
    for idx in np.flatnonzero(~mask):
        aux['meta'][idx,2:]=999;aux['alignment'][idx]=-19
        x=piece(aux,idx);x[:]=rng.integers(-30000,30000,size=x.shape,dtype='<i2')
    m2=sd.train(aux,mask)
    for k in m:assert np.array_equal(m[k],m2[k])
    # Empty alignment and unavailable labels do not contribute.
    aux['alignment'][1]=-1;aux['meta'][2,3]=-1
    assert int(sd.train(aux,mask)['aligned'])==int(mask.sum())-2
    m3=sd.train(z,np.arange(len(mask))==0)
    assert sd.predict(m3,piece(z,0))==z['meta'][0,2:].tolist() # zero background, missing classes
    assert all(np.isfinite(v).all() for v in m3.values())
    assert sd.predict_detail(m,np.zeros((0,31),'<i2'))==([-1]*6,[],None)
    errors=0
    for f in (lambda:sd.train(z,~(mask|~mask)),lambda:sd.train(z,mask.astype('i4')),
              lambda:sd.predict(m,np.zeros((16,30),'<i2')),lambda:sd.predict(m,np.zeros((16,31),'f4'))):
        try:f()
        except ValueError:errors+=1
    assert errors==4
    f=io.BytesIO();np.savez(f,**m)
    with np.load(io.BytesIO(f.getvalue()),allow_pickle=False) as loaded:
        for k in m:assert np.array_equal(loaded[k],m[k])
        assert sd.predict(loaded,piece(z,1))==sd.predict(m,piece(z,1))
    return dict(masked_and_identity_invariant=True,zero_background_unobserved_classes=True,
                expected_exceptions=errors,invalid_empty_returns_six_abstentions=True,
                parameter_bytes=sum(v.nbytes for v in m.values()),npz_bytes=len(f.getvalue()))

def check(m,z,mask):
    true=[];pred=[];spans=[]
    for i in np.flatnonzero(~mask):
        a,b,c=sd.predict_detail(m,piece(z,i))
        assert len(a)==6 and len(b)==6 and np.isfinite(c)
        assert all(0<=s<e<=len(piece(z,i)) for s,e in b) and all(a[1]<=b[0] for a,b in zip(b,b[1:]))
        true.append(z['meta'][i,2:])
        pred.append(a);spans.append(b)
    eq=np.equal(pred,true)
    d=np.abs(np.array(spans)-z['alignment'][~mask])
    return dict(queries=len(true),words=eq.size,per_slot=eq.sum(0).tolist(),exact=int(eq.all(1).sum()),
                exact_word_intervals=int((d==0).all(2).sum()),boundary_mean_abs_frames=float(d.mean()),
                max_abs_frames=int(d.max()))


def pressure(m,z,mask):
    rng=np.random.default_rng(59535)
    def copy():return {k:a.copy() for k,a in z.items()}
    noisy=copy();rev=copy();erased=copy();blank=copy()
    for i in np.flatnonzero(~mask):
        p=piece(noisy,i)
        p[:]=np.rint(.48*p+rng.normal(0,790,p.shape)).astype('<i2')
        for a,b in z['alignment'][i]:
            y=piece(rev,i)[a:b]
            y[:]=y[::-1].copy()
        a,b=z['alignment'][i,3]
        piece(erased,i)[a:b]=0
        piece(blank,i)[:]=0
    frame_only=dict(m,segment=np.zeros_like(m['segment']),bias=np.zeros_like(m['bias']))
    segment_only=dict(m,frame=np.zeros_like(m['frame']))
    durations_only=dict(frame_only,frame=segment_only['frame'])
    # Query labels and locations below are used solely to generate diagnostics.
    return dict(noisy={key:check(model,noisy,mask) for key,model in
                      [('both',m),('frame_only',frame_only),('segment_only',segment_only),
                       ('duration_only',durations_only)]},
                words_reversed_vs_clean_targets=check(m,rev,mask),
                fourth_word_removed_vs_clean_targets=check(m,erased,mask),
                no_information=dict(tests=int(sum(~mask)),non_abstentions=int(sum(
                 min(sd.predict(m,piece(blank,i)))>=0 for i in np.flatnonzero(~mask)))))

if __name__=='__main__':
    rng=np.random.default_rng(SEED);z=synth(rng)
    mask=np.arange(len(z['meta']))<180
    t=time.perf_counter();m=sd.train(z,mask);train_ms=1e3*(time.perf_counter()-t)
    report=dict(scope='synthetic_Q9_only',seed=SEED,numpy=np.__version__,threads=1,
        train_ms=train_ms,training_rows=int(m['aligned']),train_frames=int(z['offset'][180]),
        schema=schema(m,z,mask,rng),synthetic=check(m,z,mask),oracle=test_oracle(m,rng),pressure=pressure(m,z,mask),timing=stress(m,rng))
    print(json.dumps(report,indent=2))
