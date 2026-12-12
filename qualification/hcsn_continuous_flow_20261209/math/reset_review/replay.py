"""Single-wall R14 readouts with clock derivatives and condition-number stress."""
from .clock import *
from scipy.special import softmax,logsumexp
from label_audit.audit import raw_data

def distances(x,bank,pick):
    out=np.empty((len(x),len(pick)))
    for j,k in enumerate(pick):
        location=int(k)//140+1
        depth=location.bit_length()-1
        n=16>>depth
        start=(location-(1<<depth))*n
        sl=slice(start,start+n)
        delta=x[:,sl]-bank[k%140,sl]
        out[:,j]=np.einsum('ij,ij->i',delta,delta)/n
    assert out.min()>=0 and out.max()<=4.+1.e-12
    return out

def metrics(score,y,split):
    m=score[split==1];l=y[split==1]
    def risk(t):
        return float((softmax(t*m,axis=1)*m).sum()-m[np.arange(len(l)),l].sum())
    scale=0. if risk(0.)>=0 else 16. if risk(16.)<=0 else brentq(risk,0.,16.)
    def loss(v,t):
        a=score[split==v]*t
        labels=y[split==v]
        return float((logsumexp(a,axis=1)-a[np.arange(len(a)),labels]).mean())
    pred=score.argmax(1)
    return dict(correct=[int((pred[split==i]==y[split==i]).sum()) for i in range(3)],
        digest=sha256(pred.astype('u1').tobytes()).hexdigest(),temperature=float(scale),
        raw=[loss(i,1.) for i in (1,2)],scaled=[loss(i,scale) for i in (1,2)])

def fit(h,y,s,constant=False):
    mask=s==0
    t=2.*np.eye(10)[y[mask]]-1.
    target=t.mean(0)
    if constant:return np.zeros((140,10)),target
    X=h[mask]
    mu=X.mean(0)
    sd=X.std(0)
    assert np.all(sd>1.e-15)
    F=(X-mu)/sd
    U=F.T@F+.001*len(F)*np.eye(len(sd))
    B=np.linalg.solve(U,F.T@(t-target))/sd[:,None]
    return B,target-mu@B

def bounded_state(a):
    return np.clip(a,reset(np.array([-22.]))[0],reset(np.array([2.]))[0])
def gaussian(a):
    return np.exp(.25*(inverse_z(bounded_state(a))-2.))
def deploy(a,h,fun,w,b,y,s):
    test=s==2
    ref=(h[test]@w+b).argmax(1)
    a=a[test]
    out={}
    for dt in ('f4','f2'):
        cast=lambda x:x.astype(dt).astype(float)
        options={'boundary':back(np.clip(cast(wall(a)),wall(.2),wall(.5))),
                 'first_count':back_start(np.clip(cast(fixed_start(a)),fixed_start(.2),fixed_start(.5)))}
        for kind,A in options.items():
            recovered=fun(A)
            p=(recovered@w+b).argmax(1)
            out[kind+'_'+dt]=dict(correct=int((p==y[test]).sum()),flips=int((p!=ref).sum()),
                max_state_error=mx(A-a),max_feature_error=mx(recovered-h[test]),
                digest=sha256(p.astype('u1').tobytes()).hexdigest())
    return out

def run(path):
    check=pin()
    raw,y,s=raw_data(path/'inputs')
    x=raw.astype(float)/50.-1.
    bank=path/'pulse_scan/run001/bank.npz'
    compact=path/'pulse_scan/compact/COMPACT.npz'
    expected=json.loads((base/'pulse_scan/COMPACT_RESULT.json').read_bytes())
    assert sha(bank)==expected['bank'] and sha(compact)==expected['weights']
    ref=json.loads((base/'reset_channel/RESULT.json').read_bytes())['record']
    out=dict(manifest=check,hashes=0,matched_hashes=0,max_score_loss_difference=0.,models={})
    A=np.load(bank);B=np.load(compact)
    for seed in (123,456,789):
        key=str(seed)
        proto=A[key+'_proto'].reshape(140,16)
        for support,pick in [('whole',np.arange(140)),('sparse',B[key+'_Exact_greedy_pick'].astype(int))]:
            label=key+'_'+support
            d=distances(x,proto,pick)
            z=2.-6.*d
            # Only the scalar wall per feature enters the inference formulas below.
            b=wall(reset(z))
            a=back(b)
            result=dict(max_z_error=mx(inverse_z(bounded_state(a))-z),
                        max_gaussian_error=mx(gaussian(a)-np.exp(-1.5*d)),features={})
            exact=moment(a)
            for name,fun in (
                ('both',wall),('matching',lambda q:np.full_like(q,1./(e-eta))),
                ('rate',rate),('slow',lambda q:count(q,.25)),('fast',lambda q:count(q,4.)),
                ('sigmoid',lambda q:expit(inverse_z(bounded_state(q)))),
                ('RBF',gaussian),('start',fixed_start),('moment',moment),
                ('plus3',lambda q:moment(q,.001)),('minus3',lambda q:moment(q,-.001)),
                ('plus10',lambda q:moment(q,1.e-10)),('minus10',lambda q:moment(q,-1.e-10)),
                ('naive10',lambda q:(1./(e-eta)-count(q,1.+1.e-10))/1.e-10)):
                h=fun(a)
                w,c=fit(h,y,s,name=='matching')
                scores=h@w+c
                r=metrics(scores,y,s)
                if name in ('RBF','moment','start'):r['storage']=deploy(a,h,fun,w,c,y,s)
                if name.startswith(('plus','minus','naive')):r['max_moment_difference']=mx(h-exact)
                if label+'_'+name in ref:
                    prior=ref[label+'_'+name]
                    r['matched']=r['digest']==prior['digest']
                    out['matched_hashes']+=int(r['matched'])
                    out['hashes']+=1
                    gap=mx(np.array(r['scaled']+r['raw'])-np.array(prior['scaled']+prior['raw']))
                    out['max_score_loss_difference']=max(out['max_score_loss_difference'],float(gap))
                result['features'][name]=r
            out['models'][label]=result
            print(label,[(k,r['correct'][2]) for k,r in result['features'].items()],flush=True)
    return out

if __name__=='__main__':
    report=run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(report,f,allow_nan=False,separators=(',',':'))
