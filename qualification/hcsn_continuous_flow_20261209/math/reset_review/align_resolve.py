"""Independent BVLS after QR, plus sender-side and receiver-side precision checks."""
from .clock import *
from .replay import distances,metrics
from label_audit.audit import raw_data
from scipy.optimize import lsq_linear
from scipy.linalg import lstsq

levels=2.**np.arange(-2,6)
reg=1.e-7
factor=np.cosh(.9)/(e-eta)
left=factor/np.cosh(.8)
right=factor/np.cosh(.5)
span=right-left

def kkt(dist,labels,classes,reported):
    n,p=dist.shape
    scale=1/np.sqrt(n*p)
    # Include regularization and the response in the same QR factor.
    R=np.column_stack((np.sqrt(reg)*np.eye(8),np.zeros(8)))
    for j in range(0,p,5):
        x=dist[:,j:j+5]
        X=np.exp(-x[:,:,None]*levels)
        T=(labels[:,None]==classes[j:j+5]).astype(float)
        X-=X.mean(0)
        T-=T.mean(0)
        data=np.column_stack((X.reshape(-1,8),T.ravel()))
        R=np.linalg.qr(np.vstack((R,data*scale)),mode='r')
    A=R[:,:8]
    b=R[:,8]
    sol=lsq_linear(A,b,bounds=(0.,np.inf),method='bvls',tol=1.e-14)
    assert sol.success
    w=np.array(reported['coefficients'])
    assert np.min(w)>=0 and w.sum()>0
    active=w>0.
    assert np.array_equal(active,sol.x>1.e-13)
    residual=A@w-b
    f=float(residual@residual)
    g=A.T@residual
    dual=np.where(active,0.,np.maximum(g,0.))
    k=g-dual
    G=A.T@A
    gap=float(2.*w@dual+k@np.linalg.solve(G,k))
    assert gap>=0 and mx(w-sol.x)<1.e-10 and mx(k)<1.e-12 and min(g[~active])>1.e-10
    assert abs(f-reported['objective'])<1.e-12
    z=sol.x/sol.x.sum()
    result=dict(BVLS=sol.x.tolist(),normal=z.tolist(),active=levels[active].tolist(),
                min_active=float(w[active].min()),min_inactive_gradient=float(g[~active].min()),
                half_gradient_residual=mx(k),complementarity=mx(w*g),objective=f,
                objective_error=abs(f-reported['objective']),dual_gap=gap,norm_bound=float(np.sqrt(gap/reg)),
                coefficient_error=mx(sol.x-w),normalized_error=mx(z-np.array(reported['normal'])))
    return z,result

def head(h,t):
    center=h.mean(0)
    std=h.std(0)
    x=(h-center)/std
    y=2*np.eye(10)[t]-1.
    a=np.vstack((x,np.eye(x.shape[1])*np.sqrt(.001*len(t))))
    b=np.vstack((y-y.mean(0),np.zeros((x.shape[1],10))))
    w=lstsq(a,b,lapack_driver='gelsy')[0]/std[:,None]
    return w,y.mean(0)-center@w

def recover(b):
    a=back(b)
    return ((fixed_start(a)-left)/span-.05)/.9

def quantized(b,w,c,scores,y,p,ref,features,proto,pick,mode,mix):
    lower=wall(.2);upper=wall(.5)
    step=(upper-lower)/(2**p-1)
    codes=(b-lower)/step
    nearest=np.floor(codes+.5)
    tie_distance=float(np.min(np.abs((codes%1)-.5)))
    near=[]
    with mp.workdps(90):
        for i,j in np.argwhere(abs(codes%1-.5)<1.e-8):
            k=int(pick[j])
            level=k//140+1
            power=1<<(level.bit_length()-1)
            width=16//power
            start=(level-power)*width
            u=sum((mp.mpf(int(features[i,t]))/50-1-mp.mpf(float(proto[k%140,t])))**2
                  for t in range(start,start+width))/width
            profile=(sum(mp.mpf(float(wi))*mp.exp(-mp.mpf(float(fi))*u) for wi,fi in zip(mix,levels))
                     if mode=='fit' else mp.exp(-mp.mpf(mode)*u))
            # eta and the fixed-start numerator cancel in the normalized count.
            n=1/mp.cosh(mp.mpf('.8'))+(mp.mpf('.05')+mp.mpf('.9')*profile)*(
                1/mp.cosh(mp.mpf('.5'))-1/mp.cosh(mp.mpf('.8')))
            lo=mp.acosh(mp.e*mp.cosh(mp.mpf('.8')))
            hi=mp.acosh(mp.e*mp.cosh(mp.mpf('.5')))
            index=(lo-mp.acosh(mp.e/n))*(2**p-1)/(lo-hi)
            gap=abs(index-mp.floor(index)-mp.mpf('.5'))
            discrepancy=abs(index-mp.mpf(float(codes[i,j])))
            assert gap>discrepancy and mp.nint(index)==nearest[i,j]
            near.append(dict(row=int(i),prototype=int(j),code=int(nearest[i,j]),index=mp.nstr(index,65),
                             half_bin_distance=float(gap),discrepancy=float(discrepancy)))
    decoded=lower+nearest*step
    phat=recover(decoded)
    qscore=phat@w+c
    pred=qscore.argmax(1)
    exact=scores.argmax(1)
    err=mx(phat-recover(b))
    # Exact global maximum of e F tanh(1-b) / cosh(1-b) over the support.
    eps=(step/2)*e*factor*np.sinh(1-upper)/(.9*span*np.cosh(1-upper)**2)
    assert err<=eps+1.e-13
    ds=abs(w.T[:,None,:]-w.T[None,:,:]).sum(2)
    safe=scores.max(1,keepdims=True)-scores-ds[exact]*eps
    safe[np.arange(len(b)),exact]=np.inf
    safe=safe.min(1)>1.e-10
    assert np.array_equal(exact[safe],pred[safe])
    # A receiver needs only the code and model. It does not know the exact score.
    l=np.maximum(0.,recover(np.maximum(lower,decoded-step/2)))
    h=np.minimum(1.,recover(np.minimum(upper,decoded+step/2)))
    actual=recover(b)
    assert np.max(l-actual)<1.e-12 and np.max(actual-h)<1.e-12
    margin=np.full(len(b),np.inf)
    for j in range(10):
        idx=np.flatnonzero(pred==j)
        D=w[:,j,None]-w
        gap=l[idx]@np.maximum(D,0.)+h[idx]@np.minimum(D,0.)+c[j]-c
        gap[:,j]=np.inf
        margin[idx]=gap.min(1)
    verified=margin>1.e-10
    assert np.array_equal(exact[verified],pred[verified])
    stats=[int((pred==y).sum()),int((pred!=exact).sum()),int(safe.sum())]
    assert stats==ref[:3] and mx(np.array([eps,err])-np.array(ref[3:]))<1.e-10
    return dict(near=near,correct=stats[0],flips=stats[1],reference_safe=stats[2],
                receiver_safe=int(verified.sum()),intersection=int((verified&safe).sum()),
                union=int((verified|safe).sum()),min_tie_distance=tie_distance,
                eps=float(eps),error=err,bits_per_example=p*b.shape[1],
                predictions=sha256(pred.astype('u1').tobytes()).hexdigest())

def study(path):
    pin()
    tag=here/'ALIGN_TIE_MANIFEST.json'
    for f,h in json.loads(tag.read_text())['files'].items():assert sha(base/f)==h,f
    ref=json.loads((base/'reset_channel/ALIGN_RESULT.json').read_text())
    assert np.array_equal(levels,np.array(ref['rates']))
    raw,y,s=raw_data(path/'inputs')
    x=raw.astype(float)/50.-1.
    bank=path/'pulse_scan/run001/bank.npz'
    compact=path/'pulse_scan/compact/COMPACT.npz'
    control=json.loads((base/'pulse_scan/COMPACT_RESULT.json').read_text())
    assert sha(bank)==control['bank'] and sha(compact)==control['weights']
    A=np.load(bank);B=np.load(compact)
    result=dict(manifest=sha(tag),profiles={},trials={},matched_predictions=0,checked_quantizers=0)
    train=s==0
    test=s==2
    for seed in ('123','456','789'):
        proto=A[seed+'_proto'].reshape(140,16)
        for support,pick in [('whole',np.arange(140)),('sparse',B[seed+'_Exact_greedy_pick'].astype(int))]:
            name=seed+'_'+support
            d=distances(x,proto,pick)
            mix,res=kkt(d[train],y[train],(pick%140)//14,ref['profiles'][name])
            result['profiles'][name]=res
            for mode in ('1.5','4','16','fit'):
                key=name+'_'+mode
                prior=ref['trials'][key]
                q=(sum(v*np.exp(-f*d) for v,f in zip(mix,levels) if v>0.)
                   if mode=='fit' else np.exp(-float(mode)*d))
                counts=left+span*(.05+.9*q)
                b=1.-np.arccosh(e*factor/counts)
                a=back_start(counts)
                z=inverse_z(a)
                # Recheck equilibrium using full centered utilities after decoding b.
                anew=.2+.3*expit(z+drive(back(b)))
                assert mx(wall(anew)-b)<1.e-11
                features=recover(b)
                W,c=head(features[train],y[train])
                score=features@W+c
                metric=metrics(score,y,s)
                assert metric['digest']==prior['digest'] and metric['correct']==prior['correct']
                result['matched_predictions']+=len(y)
                diff=mx(np.array(metric['raw']+metric['scaled'])-np.array(prior['raw']+prior['scaled']))
                assert diff<1.e-10
                row=dict(label_hash=metric['digest'],correct=metric['correct'],loss_error=diff,
                         profile_error=mx(q-features),wall_error=mx(wall(anew)-b),bits={})
                for p in (8,12):
                    row['bits'][str(p)]=quantized(b[test],W,c,score[test],y[test],p,prior['bits'][str(p)],raw[test],proto,pick,mode,mix)
                    result['checked_quantizers']+=1
                result['trials'][key]=row
            print(name,res['active'],res['coefficient_error'],flush=True)
    return result

if __name__=='__main__':
    out=study(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(out,f,separators=(',',':'),allow_nan=False)
