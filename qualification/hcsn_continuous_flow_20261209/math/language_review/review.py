"""Independent replay of the twelve-update protocol and paired regional diagnostics."""
import ctypes as C, math, subprocess, tempfile, sys
from scipy.special import expit,logit,logsumexp,softmax
from counts import HERE,STUDY,NAMES,build,read,Path,np,hashlib,json

ARMS=('uniform','iid','static','no_wait','constant','physical','relaxed')
def cdf(x): return .5*math.erfc(-x/math.sqrt(2))
def hazard(x):
    sigma=.25*math.sqrt(.1)
    return cdf((.1/64-x)/sigma)+math.exp(.5*x)*cdf((-.1/64-x)/sigma)
LOW,HIGH=hazard(.146),hazard(.034)
LN2=np.log(2.)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def compile_cpp():
    global lib
    with tempfile.TemporaryDirectory() as d:
        so=Path(d)/'post.so'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-shared','-fPIC',str(HERE/'posterior.cpp'),'-o',str(so)],check=True)
        lib=C.CDLL(str(so))
    dbl=np.ctypeslib.ndpointer(dtype='f8',flags='C_CONTIGUOUS')
    byte=np.ctypeslib.ndpointer(dtype='u1',flags='C_CONTIGUOUS')
    lib.replay.argtypes=[C.c_int,C.c_int,dbl,byte,dbl,dbl,dbl,dbl,C.c_void_p,dbl]
    lib.replay.restype=C.c_int

def infer(X,pi,f,wait,probes=None):
    e,b=X[:2]
    n=len(e)
    assert e.shape==(n,64,5) and b.shape==(n,64) and b.max()<6
    assert pi.shape==(5,) and f.shape==(6,) and abs(pi.sum()-1)<1e-12
    assert pi.min()>=0 and f.min()>=0 and f.max()<=1
    loss=np.empty(n); s=np.empty(19);diag=np.zeros(2)
    if probes is not None:
        assert probes.flags.c_contiguous and probes.shape==b.shape and probes.dtype==np.float64
    status=lib.replay(n,int(wait),e,b,pi,f,loss,s,None if probes is None else probes.ctypes.data,diag)
    assert status==0 and np.isfinite(loss).all() and diag.max()<1e-12
    reset=s[5:11].sum(); stays=s[11:17].sum()
    assert abs(reset+stays+s[17]-63*n)<1e-8
    assert abs(s[:5].sum()-n-reset)<1e-8 and 0<=s[18]<=reset+1e-10
    return loss,s,diag

def posterior(s,n):
    r=s[5:11].sum()
    return dict(draws=s[:5].tolist(),eligible_reset=s[5:11].tolist(),eligible_stay=s[11:17].tolist(),
                reset_per_eligible=float(r/(r+s[11:17].sum())),reset_per_transition=float(r/n/63),
                blocked_per_transition=float(s[17]/n/63),identity_change_per_transition=float(s[18]/n/63))

def fit(X,arm):
    pi=np.full(5,.2)
    f=np.full(6,dict(iid=1.,static=0.,uniform=0.).get(arm,.25))
    wait=arm in ('physical','relaxed','constant')
    lo,hi=(1e-4,1.-1e-4) if arm=='relaxed' else (LOW,HIGH)
    history=[]
    for t in range(13):
        loss,s,d=infer(X,pi,f,wait)
        history.append(float(loss.sum()))
        if t==12 or arm=='uniform': break
        pi=s[:5]/sum(s[:5])
        if arm in ('iid','static'): continue
        r=s[5:11]; total=r+s[11:17]
        assert total.min()>0
        f=np.clip(np.repeat(r.sum()/total.sum(),6) if arm=='constant' else r/total,lo,hi)
    assert np.max(np.diff(history),initial=0)<=1e-6
    active=((f==lo)|(f==hi))
    rep=dict(nll=history,pi=pi.tolist(),hazards=f.tolist(),active=int(sum(active[:1] if arm=='constant' else active)),
             cal=posterior(s,len(loss)),cal_bpb=float(loss.mean()/(64*LN2)))
    return rep,pi,f,wait

def local_checks(X,pi,f,wait):
    # Probe fixed early/middle/late windows and repeat block permutations.
    rows=np.linspace(0,len(X[0])-1,512,dtype=int)
    e,b=[v[rows].copy() for v in X[:2]]
    z=np.empty(b.shape)
    q,s,_=infer((e,b),pi,f,wait,z)
    z2=np.empty_like(z)
    cut=(np.arange(len(e))*11%63)[:,None]
    changed=np.arange(64)[None,:]>cut
    e2=e.copy(); b2=b.copy()
    e2[changed]=e2[changed,::-1]; b2[changed]=(b2[changed]+1)%6
    infer((e2,b2),pi,f,wait,z2)
    assert np.array_equal(z[~changed],z2[~changed])
    rev=infer((e[::-1].copy(),b[::-1].copy()),pi,f,wait)[0]
    assert np.array_equal(q,rev[::-1])
    # Compare exact posterior count scores with directional derivatives in logits.
    dp=np.array([.5,.3,-1.,.7,-.5]); df=np.array([.5,-.1,-.4,-.3,.7,.2])
    analytic=[(s[:5]-pi*sum(s[:5]))@dp,(s[5:11]-f*(s[5:11]+s[11:17]))@df]
    err=[]
    for k,score in enumerate(analytic):
        def total(h):
            p=softmax(np.log(pi)+dp*h) if k==0 else pi
            a=expit(logit(f)+df*h) if k==1 else f
            return -infer((e,b),p,a,wait)[0].sum()
        h=1e-4
        numeric=(total(h)-total(-h))/(2*h)
        err.append(float(abs(numeric-score)/len(e)))
    assert max(err)<1e-7
    return dict(n_blocks=len(rows),unchanged_prefix_predictions=int((~changed).sum()),block_order_invariance=True,
                logit_score_abs_err_per_block=err)

def by_region(q):
    b=q/(64*LN2)
    merged=[float(x.mean()) for x in np.array_split(b,40)]
    n,r=divmod(len(q),40)
    assert abs(np.average(merged,weights=[n+1]*r+[n]*(40-r))-b.mean())<1e-12
    return dict(bits_per_byte=float(b.mean()),regions=merged)

def contrasts(s):
    p=s['physical']
    out={}
    for k,r in s.items():
        if k=='physical': continue
        dif=np.subtract(p['regions'],r['regions'])
        jack=(dif.sum()-dif)/39
        out[k]={'delta_bpb':float(p['bits_per_byte']-r['bits_per_byte']),
                'delta_region_avg_bpb':float(dif.mean()),'regions_lower':int(sum(dif<0)),
                'min_max_region_delta':[float(dif.min()),float(dif.max())],
                'leave_one_region_out_avg_range':[float(jack.min()),float(jack.max())]}
    return out

def closed_form(X,pi,arm,q):
    e=X[0]
    ref=-np.log(e@pi).sum(axis=1) if arm=='iid' else -logsumexp(np.log(e).sum(axis=1)+np.log(pi),axis=1)
    err=float(np.max(abs(q-ref)))
    assert err<1e-10
    return err

def recompute(data,info):
    result=dict(inputs=info,fit={},metrics={},bounds=[LOW,HIGH],checks={},differences={})
    result['metrics']={k:{name:by_region(-np.log(X[0][:,:,i]).sum(axis=1)) for i,name in enumerate(NAMES)}
                        for k,X in data.items() if k!='cal'}
    for arm in ARMS:
        rep,pi,f,w=fit(data['cal'],arm)
        result['fit'][arm]=rep
        if arm in ('physical','no_wait'):
            result['checks'][arm]=local_checks(data['cal'],pi,f,w)
        for k,X in data.items():
            if k=='cal': continue
            loss,s,d=infer(X,pi,f,w)
            rep[k]=posterior(s,len(loss))
            rep[k].update(max_prior_mass_error=float(d[0]),max_excess_over_expert_range=float(d[1]))
            result['metrics'][k][arm]=by_region(loss)
            if arm in ('iid','static','uniform'):
                rep[k]['closed_form_block_nll_max_error']=closed_form(X,pi,arm,loss)
        print(arm,result['metrics']['test'][arm]['bits_per_byte'],flush=True)
    for k,m in result['metrics'].items(): result['differences'][k]=contrasts(m)
    return result

def verify(r):
    orig=json.loads((STUDY/'RESULT.json').read_bytes())
    assert all(sha(STUDY/k)==v for k,v in orig['source'].items())
    for k in ('train_bytes','windows','bytes_ignored'): assert r['inputs'][k]==orig['inputs'][k]
    for i,k in enumerate(('contexts','edges')):
        assert sum(item[k] for item in r['inputs']['orders'].values())==orig['inputs']['count_stat'][i]
    errors={}
    def compare(k,a,b):
        err=float(np.max(abs(np.subtract(a,b))))
        errors[k]=max(errors.get(k,0),err)
    compare('bounds',r['bounds'],orig['bounds'])
    for arm,rep in r['fit'].items():
        o=orig['fit'][arm]
        assert o['active']==rep['active']
        for k in ('pi','hazards','nll'): compare(k,rep[k],o[k])
        for split in ('valid','test'):
            compare('eligible_reset_rate',rep[split]['reset_per_eligible'],o[split+'_posterior_switch_per_eligible'])
    for split,m in r['metrics'].items():
        assert m.keys()==orig['metrics'][split].keys()
        for arm,p in m.items():
            for k,val in p.items(): compare(k,val,orig['metrics'][split][arm][k])
    for k,v in errors.items(): assert v<(1e-4 if k=='nll' else 1e-9),(k,v)
    return dict(reference_sha256=sha(STUDY/'RESULT.json'),max_abs_error=errors,
                compared_regions=40*12*2,compared_calibration_totals=sum(len(v['nll']) for v in r['fit'].values()))

if __name__=='__main__':
    compile_cpp()
    result=recompute(*build(*read(Path(sys.argv[1]))))
    result['verification']=verify(result)
    print(result['verification'],flush=True)
    (HERE/'REPLAY.json').write_text(json.dumps(result,allow_nan=False,indent=2)+'\n')

