"""R13 rolling log-odds and multinomial blend replay from the 4997 Rust score rows."""
from auxiliary import auxiliary,Path,np,os,sys,json,sha,HERE,ROOT
from scipy.special import expit,logsumexp,softmax
from scipy.optimize import brentq
from collections import Counter
N=4997
K=1499
MODES=['narrow','weak','all']
top=lambda v:v.argmax(axis=1)
peak=lambda a:float(np.max(abs(a)))
def parse(path):
    buf=path.read_bytes()
    assert len(buf)==4*N*10+3*(2*N+8+3*(45*8+9*N))
    pos=0
    def take(n,dtype):
        nonlocal pos
        a=np.frombuffer(buf,dtype,count=n,offset=pos)
        pos+=a.nbytes
        return a
    x=take(10*N,'<f4').reshape(N,10).astype(float)
    rows={}
    assert np.isfinite(x).all()
    for seed in (123,456,789):
        u=take(N,'u1')
        t=float(take(1,'<f8')[0])
        blend=take(N,'u1')
        rec={}
        for name in MODES:
            steps=[(take(5,'<f8'),take(N,'u1')) for r in range(9)]
            rec[name]=(np.stack([a for a,b in steps]),np.stack([b for a,b in steps]))
        rows[seed]=(u,t,blend,rec)
    assert pos==len(buf)
    return x,rows

def schedule():
    # Round r contains the bye pair (9,r) and four pairs symmetric about r modulo nine.
    out=[]
    for r in range(9):
        ring=np.roll(np.arange(9),-r)
        pairs=[(9,int(ring[0]))]+[(int(i),int(j)) for i,j in zip(ring[1:5],ring[5:][::-1])]
        assert sorted(sum((list(p) for p in pairs),[]))==list(range(10))
        out.append(pairs)
    assert len({tuple(sorted(pair)) for block in out for pair in block})==45
    return out

def smooth(t):
    def contact(u):
        h=-np.expm1(-.15*np.clip(u,0,1))
        return h*h*(2+h*(h-4)/3)
    b=contact(t)
    return b/(b+contact(1-t))
def support(x,pair,mode):
    if mode=='all':return np.ones(len(x))
    p=x[:,list(pair)]
    rest=np.delete(x,pair,axis=1)
    def step(q):return np.prod(smooth((q[:,None]-rest)*20.),axis=1)
    if mode=='narrow':
        return step(np.logaddexp(p[:,0],p[:,1])-np.log(2))
    a,b=step(p[:,0]),step(p[:,1])
    return a+(1.-a)*b
def argmin(g):
    a,b=g(0.),g(1.)
    assert a<=b+1.e-9
    if a>=0:return 0.
    if b<=0:return 1.
    return float(brentq(g,0.,1.,xtol=2e-15,rtol=1.e-15))
def blend(x,t,y):
    delta=t-x
    # Center each column on the true-class direction before accumulating.
    q=delta-delta[np.arange(len(x)),y,None]
    return argmin(lambda a:float((softmax(x+a*delta,axis=1)*q).sum()))
def nll(x,y):
    return logsumexp(x,axis=1)-x[np.arange(len(x)),y]
def metrics(V,y):
    def info(x,v):
        a=top(x)
        return dict(n=len(x),correct=int(sum(a==v)),nll=float(np.mean(nll(x,v))),
                    ties=int(sum((x==x.max(1,keepdims=True)).sum(1)>1)))
    return dict(cal=info(V[:K],y[:K]),public=info(V[K:],y[K:]))

def direction(x,t,i,j,mode):
    g=x[:,i]-x[:,j]
    d=(t[:,i]-t[:,j]-g)*support(x,(i,j),mode)
    return g,d

def update(x,t,y,pair,mode):
    i,j=pair
    g,d=direction(x,t,i,j,mode)
    keep=np.isin(y,pair)
    signed=np.where(y[keep]==i,1.,-1.)
    r=g[keep]*signed; e=d[keep]*signed
    deriv=lambda a:float(-e@expit(-(r+a*e)))
    alpha=argmin(deriv)
    before=np.logaddexp(0.,-r)
    after=np.logaddexp(0.,-r-alpha*e)
    delta=float((before-after).sum())
    assert delta>=-1e-10
    return alpha,delta

def apply(x,t,pair,mode,a):
    i,j=pair
    g,d=direction(x,t,i,j,mode)
    margin=g+a*d
    q=margin*.5
    m=np.logaddexp(x[:,i],x[:,j])
    shift=m-np.logaddexp(q,-q)
    z=x.copy()
    used=(a*d!=0)
    z[used,i]=(shift+q)[used]
    z[used,j]=(shift-q)[used]
    return z,peak(np.logaddexp(z[:,i],z[:,j])-m)

def bound(v,t,y):
    p=top(v); z=top(t); start=t[np.arange(len(t)),p]; truth=t[np.arange(len(t)),y]
    agreement=p==z
    cannot=(p!=y)&(truth<=start)
    return dict(n=len(p),ties=int(sum((t==t.max(1,keepdims=True)).sum(1)>1)),agreement=int(sum(agreement)),
                agreement_wrong=int(sum(agreement&(p!=y))),unfixable=int(sum(cannot)),
                ceiling=int(len(p)-sum(cannot)),initial_correct=int(sum(p==y)))

def route(v,t,y,mode,observed):
    coef,pred=observed
    x=v.copy()
    paths=[]; derived=[]
    p0=top(x)
    aligned=p0==top(t)
    switched=np.zeros(len(x),int)
    drop=np.zeros(len(x),int)
    start=t[np.arange(len(t)),p0]; truth=t[np.arange(len(t)),y]
    irreparable=(p0!=y)&(truth<=start)
    prev=nll(x,y); total=[float(prev[:K].sum())]
    err=dict(logmass=0.,outside_probability=0.,full_minus_conditional=0.,max_calibration_increase=0.)
    for r,pairs in enumerate(schedule()):
        fit=[]; agreement_changes=rank_decreases=rescues=lost=0
        for pair in pairs:
            # The optimiser is only passed the 1499 calibration rows.
            a,dec=update(x[:K],t[:K],y[:K],pair,mode)
            fit.append(a)
            z,lme=apply(x,t,pair,mode,a)
            err['logmass']=max(err['logmass'],lme)
            out=np.delete(np.arange(10),pair)
            probs=softmax(x,axis=1)[:,out]-softmax(z,axis=1)[:,out]
            err['outside_probability']=max(err['outside_probability'],peak(probs))
            p,q=top(x),top(z)
            changed=p!=q
            orig_inside=np.isin(p,pair)
            dest_inside=np.isin(q,pair)
            target_delta=t[np.arange(len(t)),q]-t[np.arange(len(t)),p]
            switched+=changed
            drop+=(target_delta<0)
            rank_decreases+=int(sum(target_delta[K:]<0))
            agreement_changes+=int(sum((changed&aligned)[K:]))
            rescues+=int(sum((orig_inside&~dest_inside&(q==y))[K:]))
            lost+=int(sum(((p==y)&(q!=y))[K:]))
            if mode!='all': assert not np.any(changed&~orig_inside)
            if mode=='narrow':
                assert np.array_equal(orig_inside,dest_inside)
                assert np.all(target_delta[changed]>0)
                assert np.all(switched<=9)
                assert not np.any((q!=p0)&aligned) and not np.any((q==y)&irreparable)
            now=nll(z,y)
            change=float((prev[:K]-now[:K]).sum())
            err['full_minus_conditional']=max(err['full_minus_conditional'],abs(dec-change))
            err['max_calibration_increase']=max(err['max_calibration_increase'],-change)
            total.append(float(now[:K].sum()))
            prev=now; x=z
        derived.append(fit)
        q=top(x)
        assert np.array_equal(q,pred[r]),(mode,r,int(sum(q!=pred[r])))
        paths.append(dict(**metrics(x,y),public_agreement_changes=agreement_changes,
            public_target_rank_decreases=rank_decreases,public_third_class_rescues=rescues,
            public_losses=lost,public_correct_unfixable_under_narrow=int(sum(((q==y)&irreparable)[K:]))))
    alpha=np.array(derived)
    err['alpha']=peak(alpha-coef)
    assert err['alpha']<1e-8 and err['full_minus_conditional']<1e-9 and err['max_calibration_increase']<1e-9
    assert err['logmass']<1e-11 and err['outside_probability']<2e-13
    return dict(max_errors=err,calibration_nll_sums=total,steps=derived,rounds=paths,
            at_zero=int(sum(alpha.ravel()==0)),at_one=int(sum(alpha.ravel()==1)),
            public_max_switches=int(max(switched[K:])),public_agreed_changed=int(sum((aligned&(top(x)!=p0))[K:])),
            public_target_rank_fell_rows=int(sum(drop[K:]>0)),
            public_ties_at_end=paths[-1]['public']['ties'],
            public_switch_histogram={str(k):int(v) for k,v in sorted(Counter(switched[K:]).items())})


def main(root,path):
    pin='a2d9515adcd0b7c0250896114094acb5729e2eb559ddc05c966d5da86ab051cd'
    assert sha(path)==pin
    v,rows=parse(path)
    y,target,checks=auxiliary(root)
    assert checks==json.loads((HERE/'AUXILIARY.json').read_bytes())
    doc=dict(artifact_sha256=pin,auxiliary_sha256=sha(HERE/'AUXILIARY.json'),
             n_bytes=path.stat().st_size,base=metrics(v,y),seeds={})
    for seed,t in target.items():
        aux,coef,fused,edit=rows[seed]
        assert np.array_equal(top(t),aux)
        mix=blend(v[:K],t[:K],y[:K])
        combined=v+(t-v)*mix
        assert abs(mix-coef)<1e-9 and np.array_equal(top(combined),fused)
        r=dict(auxiliary=metrics(t,y),blend=metrics(combined,y),mix=mix,mix_error=abs(mix-coef),
               ceiling=bound(v[K:],t[K:],y[K:]),modes={})
        for mode in MODES:
            r['modes'][mode]=q=route(v,t,y,mode,edit[mode])
            print(seed,mode,q['max_errors'],q['rounds'][-1]['public'],flush=True)
        doc['seeds'][seed]=r
    doc['rust_predicted_classes_checked']=3*(2+3*9)*N
    doc['calibration_coefficients_checked']=3*(1+3*45)
    (HERE/'RESULT.json').write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__':
    os.sched_setaffinity(0,{2})
    main(Path(sys.argv[1]),Path(sys.argv[2]))

