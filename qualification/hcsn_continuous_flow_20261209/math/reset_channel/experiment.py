"""Fixed-flow common stopping threshold and renewal features, independently fitted readout."""
import sys,json,math,hashlib
from pathlib import Path
import numpy as np
from scipy.special import expit,softmax,logsumexp
from scipy.optimize import brentq
from scipy.spatial.distance import cdist
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from pulse_scan.run import raw_data,regress,sha
source=json.loads((HERE.parent/'clocked_control/ANALYTIC_RESULT.json').read_bytes())
zeta=complex(*map(float,source['spectral']['root']))
eta=source['eta']
y0=-np.log(np.cosh(.9))
def wall(a):
    return 1-np.arccosh(np.e*np.cosh(1-a))
def values(a):
    beta=-1-np.log(np.cosh(1-a))
    tv=np.tanh(1-a)
    scale=.5*np.exp(1.5*beta-y0)
    B=.008*zeta*np.exp((1+zeta)*beta-y0)
    return scale,-scale+B.real,1.5*scale*tv,(-1.5*scale+((1+zeta)*B).real)*tv
e0,p0,_,_=values(.35)
def fixed(z,ge,gp):
    a=.2+.3*expit(z)
    err=0.
    for t in range(8):
        e,p,ea,pa=values(a)
        f=expit(z+ge*(e-e0)-gp*(p-p0))
        err=a-(.2+.3*f)
        df=.3*f*(1-f)
        den=1-df*(ge*ea-gp*pa)
        if abs(err).max()<2e-15:break
        a=a-err/den
    assert abs(err).max()<2e-15 and den.min()>.8
    return a,df/den
def count(a,s):
    w=np.sqrt(s)
    h=np.cosh(w*(1-a))/np.cosh(w*(1-wall(a)))
    return h/(1-eta**s*h)
def features(d):
    z=2-6*d
    yield 'sigmoid',expit(z)
    yield 'RBF',np.exp(-1.5*d)
    yield 'bare',wall(.2+.3*expit(z))
    for ge,gp,name in [(3.,0.,'reward'),(0.,3.,'risk'),(3.,3.,'both')]:
        a,_=fixed(z,ge,gp)
        yield name,wall(a)
    yield 'rate',1/(.5*((1-wall(a))**2-(1-a)**2)-np.log(eta))
    yield 'slow',count(a,.25)
    yield 'fast',count(a,4.)
    yield 'matching',np.full_like(a,1/(np.e-eta))
def check():
    z=np.linspace(-8,2,1001)
    a,j=fixed(z,3.,3.)
    b=wall(a)
    step=1e-5
    fd=(wall(fixed(z+step,3.,3.)[0])-wall(fixed(z-step,3.,3.)[0]))/(2*step)
    slope=j*np.e*np.sinh(1-a)/np.sinh(1-b)
    err=np.max(abs(fd-slope))
    r=count(a,4.)
    h=r/(1+eta**4*r)
    back=1-np.arccosh(np.sqrt((1-h)/(2*(1-np.e**2*h))))
    gap=np.max(abs(count(a,1.)-1/(np.e-eta)))
    assert np.all(np.diff(count(a,.25))>0.) and np.all(np.diff(count(a,4.))<0.)
    assert max(abs(back-a))<1e-13 and gap<1e-15 and err<1e-9
    return dict(max_jac_error=err,max_inverse_error=max(abs(back-a)),matching_error=gap)
def summary(scores,y,s):
    def loss(a,t):
        u=scores[s==t]*a
        v=y[s==t]
        return float(np.mean(logsumexp(u,axis=1)-u[np.arange(len(v)),v]))
    m=scores[s==1];n=y[s==1]
    def fun(t):return float((softmax(t*m,axis=1)*m).sum()-m[np.arange(len(n)),n].sum())
    alpha=0. if fun(0.)>=0. else 16. if fun(16.)<=0. else brentq(fun,0.,16.)
    pred=scores.argmax(1)
    return dict(correct=[int(sum(pred[s==k]==y[s==k])) for k in range(3)],temperature=alpha,
                raw=[loss(1.,1),loss(1.,2)],scaled=[loss(alpha,1),loss(alpha,2)],
                digest=hashlib.sha256(pred.astype('u1').tobytes()).hexdigest())
def dists(x,centers,picks):
    z=np.empty((len(x),len(picks)))
    for k in range(1,16):
        mask=(picks//140+1)==k
        if not mask.any():continue
        m=1<<(k.bit_length()-1);n=16//m;i=(k-m)*n
        z[:,mask]=cdist(x[:,i:i+n],centers[picks[mask]%140,i:i+n],'sqeuclidean')/n
    return z
def run(root,out,dataout):
    x,y,s=raw_data(root/'inputs')
    x=x/50.-1.
    f=s==0
    t=2*np.eye(10)[y[f]]-1.
    bank=root/'pulse_scan/run001/bank.npz'
    compact=root/'pulse_scan/compact/COMPACT.npz'
    ref=json.loads((HERE.parent/'pulse_scan/COMPACT_RESULT.json').read_text())
    assert sha(bank)==ref['bank'] and sha(compact)==ref['weights']
    A=np.load(bank);B=np.load(compact)
    result=dict(source=sha(Path(__file__)),inspection=check(),record={})
    archive={}
    for seed in [123,456,789]:
        p=A[str(seed)+'_proto'].reshape(140,16)
        for method,pick in [('whole',np.arange(140)),('sparse',B[str(seed)+'_Exact_greedy_pick'].astype(int))]:
            d=dists(x,p,pick)
            for name,H in features(d):
                if name=='matching':W,b=np.zeros((140,10)),t.mean(0)
                else:W,b=regress(H[f],t)
                scores=H@W+b
                ident=str(seed)+'_'+method+'_'+name
                r=summary(scores,y,s)
                if name=='RBF' and method=='whole':
                    assert np.array_equal(scores.argmax(1),B[str(seed)+'_RBF_whole_pred'])
                archive[ident+'_W']=W
                archive[ident+'_b']=b
                result['record'][ident]=r
                print(ident,r['correct'],r['scaled'][-1],flush=True)
    np.savez_compressed(dataout,**archive)
    result['weights']=sha(dataout)
    out.write_text(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__': run(*map(Path,sys.argv[1:]))
