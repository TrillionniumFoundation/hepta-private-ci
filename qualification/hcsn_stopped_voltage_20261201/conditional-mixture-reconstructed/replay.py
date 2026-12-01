"""Independent reimplementation of the preceding observational 10-ms mixture, after loss of its temporary files."""
from pathlib import Path
import gzip,json,hashlib,sys
import numpy as np
from scipy.special import expit,log_ndtr
from scipy.optimize import minimize,minimize_scalar
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'fractional-telemetry'));sys.path.insert(0,str(ROOT/'coherent-path'))
from model import raw
from stopped_voltage import read,FILES,coordinates,survival
from rolling_scores import terminal,map_inverse,log_hit,log_kernel
from path_law import RAT
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sample(n,old):
    if n in ('train','new24','reserve8'):
        w,mid,_=raw(n);z=mid[:,1]
    else:
        nu,dig=RAT if n=='rat' else FILES[n];w=read(ROOT/'data'/nu,dig)
        if n=='fifth':p='clock-inputs.json';j=0
        else:p='midpoints.json';j=1
        plain=old/p; packed=old/(p+'.gz'); content=plain.read_bytes() if plain.exists() else gzip.decompress(packed.read_bytes());grouped=json.loads(content)[n];z=np.array([r[j] for d in sorted(grouped) for r in grouped[d]['mid']],float)
    return w,z[w.t>10]
def data(w,mid,geo,params):
    ix=w.t>10;tr,grad=geo;b,e=params;t=w.t[ix]-10;v=w.hit[ix];m=tr(mid);y=tr(w.y[ix]);x=tr(w.x[ix])
    mu=w.design[ix]@b[1:];me=w.design[ix]@e[1:];a=b[0]*x;ar=e[0]*x;jac=np.log(grad(w.y[ix]))
    rt,_=terminal(b[0]*m,mu,t,b[0]*y,v,np.log(b[0])+jac);et,ej=terminal(e[0]*m,me,t,e[0]*y,v,np.log(e[0])+jac)
    rj=rt+(ej-et);z,_=map_inverse(a,mu,ar,me,10.,e[0]*m)
    at=np.empty_like(rt);aj=np.empty_like(rt);at[v]=log_hit(z[v],mu[v],t[v]);aj[v]=at[v]
    nv=~v;at[nv]=survival(z[nv],mu[nv],t[nv])
    dest,_=map_inverse(a[nv],mu[nv],ar[nv],me[nv],20.,e[0]*y[nv]);obs=log_kernel(ar[nv],me[nv],20.,e[0]*y[nv])-survival(ar[nv],me[nv],20.)
    int_=log_kernel(a[nv],mu[nv],20.,dest)-survival(a[nv],mu[nv],20.)
    aj[nv]=log_kernel(z[nv],mu[nv],t[nv],dest)+obs-int_+np.log(e[0])+jac[nv]
    def event(a):return np.logaddexp(log_ndtr((-a-10*mu)/np.sqrt(10.)),-2*mu*a+log_ndtr((-a+10*mu)/np.sqrt(10.)))
    surv=np.stack([survival(b[0]*m,mu,10.),survival(z,mu,10.)]);lp=np.stack([event(b[0]*m),event(z)])
    return dict(T=np.stack([rt,at]),J=np.stack([rj,aj]),S=surv,H=lp,x=expit((w.x[ix]-mid)/.25),hit=v,ds=w.donor[ix])
def logm(y,p):
    with np.errstate(divide='ignore'):return np.logaddexp(np.log1p(-p)+y[0],np.log(p)+y[1])
def fit(q,gate):
    ds,iv,n=np.unique(q['ds'],return_inverse=True,return_counts=True);weights=1/(len(ds)*n[iv]);x=q['x'];X=np.column_stack([1-x,x]) if gate else np.ones((len(x),1))
    yy=q['T'];r,t=np.exp(yy-np.max(yy,axis=0))
    def f(c):return -weights@logm(yy,X@c)
    def jac(c):
        p=X@c;return -X.T@(weights*((t-r)/np.maximum(1e-300,(1-p)*r+p*t)))
    scalar=lambda fn:min((0.,float(minimize_scalar(fn,bounds=(0,1),method='bounded',options={'xatol':1e-13}).x),1.),key=fn)
    if not gate:opts=[[scalar(lambda c:f([c]))]]
    else:
        opts=[minimize(f,[.5,.5],jac=jac,bounds=[(0,1)]*2,method='L-BFGS-B',options={'ftol':1e-15,'gtol':1e-10,'maxiter':400,'maxls':100}).x]
        for i in (0,1):
            for y in (0.,1.):
                v=lambda t:[t,y] if i else [y,t]
                opts.append(v(scalar(lambda k:f(v(k)))))
    sol=np.array(min(opts,key=f));assert np.max(abs(sol-np.clip(sol-jac(sol),0,1)))<3e-6
    return sol.tolist()
def scores(q,pp):
    d=q['ds'];ev=q['hit'];u=q['x'];s={};out={}
    for key,p in {'restart':np.zeros_like(u),'transport':np.ones_like(u),'constant':np.zeros_like(u)+pp['constant'][0],'gate':(1-u)*pp['gate'][0]+u*pp['gate'][1]}.items():
        T=logm(q['T'],p);J=logm(q['J'],p);H=logm(q['H'],p);S=logm(q['S'],p);P=np.exp(H)
        assert np.max(abs(np.logaddexp(H,S)))<1e-8
        binary=-np.where(ev,H,S);by={}
        for name in sorted(set(d)):
            k=d==name;by[name]=dict(time=float(-T[k].mean()),joint=float(-J[k].mean()),binary=float(binary[k].mean()),brier=float(np.mean((P[k]-ev[k])**2)),predicted=float(P[k].sum()),observed=int(ev[k].sum()),windows=int(k.sum()))
        out[key]={'by_donor':by,'means':{a:float(np.mean([r[a] for r in by.values()])) for a in ['time','joint','binary','brier']},'predicted':float(P.sum()),'observed':int(ev.sum()),'n':len(ev)}
    return out
def pair(a,b):
    ds=sorted(a);idx=np.random.default_rng(9120261201).integers(len(ds),size=(20000,len(ds)));r={}
    for k in ['time','joint','binary','brier']:
        v=np.array([a[d][k]-b[d][k] for d in ds]);r[k]=dict(mean=float(v.mean()),interval=None if len(ds)<3 else np.quantile(v[idx].mean(1),[.025,.975]).tolist(),negative=int((v<0).sum()))
    return r
def run(old):
    frozen=json.loads((ROOT/'fractional-telemetry/results.json').read_bytes());doc={'cohorts':{},'weights':{}}
    before={'flat':[.01095114988699841,.04182689509310429,0.],'native_prices':[.011481947316964496,.04326989790960807,0.]}
    for g in ('flat','native_prices'):
        geo=coordinates(g);pars=[np.asarray(frozen[g]['fits'][k]['parameters']) for k in ('0.0','1.0')]
        for name in ('train','fifth','sixth','rat','new24','reserve8'):
            w,mid=sample(name,old);o=data(w,mid,geo,pars)
            if name=='train':
                pp={m:fit(o,m=='gate') for m in ('constant','gate')};doc['weights'][g]=pp
                assert np.max(np.abs(np.array(pp['constant']+pp['gate'])-before[g]))<1e-7
            v=scores(o,pp);v['gate_minus_restart']=pair(v['gate']['by_donor'],v['restart']['by_donor'])
            doc['cohorts'].setdefault(name,{})[g]=v
    z=doc['cohorts']['reserve8']['native_prices'];ref=-.006601668606162081
    assert abs(z['gate_minus_restart']['time']['mean']-ref)<1e-8 and z['gate']['observed']==43 and z['gate']['n']==2443
    for n,r in doc['cohorts'].items():r['native_minus_flat_gate']=pair(r['native_prices']['gate']['by_donor'],r['flat']['gate']['by_donor'])
    doc['reconstruction']={'provenance':'New independent source after temporary workspace was lost; exact recorded prior values checked, not original byte identity.','original_reported_frozen_fit_sha256':'88766eeee8bbbad4bda4e0be7e0ba7f812a6f7564bbcdced238257a5d8c117b6','absolute_previous_reserve_primary_mean_disagreement':abs(z['gate_minus_restart']['time']['mean']-ref)}
    (HERE/'recomputed.json').write_text(json.dumps(doc,indent=2)+'\n');print(doc['reconstruction'],doc['weights'])
if __name__=='__main__':run(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
