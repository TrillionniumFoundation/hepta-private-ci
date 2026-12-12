"""Ablate root-dependent terms with individualized class states."""
from pathlib import Path
import sys,time,json
import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import minimize
from scipy.special import expit
from label_boundary.study import Field,solve,features,data,digest,metrics,lam

out=Path(__file__).resolve().parent
original=out.parent/'label_boundary'
def static(H,Y,U,N,constrained):
    n,d=H.shape
    R=solve_triangular(np.linalg.cholesky(.06*(H.T@H)/n+lam*np.eye(d)).T,np.eye(d))
    P=H@R
    nfree=d*10
    def fun(q,report=False):
        beta=q[:nfree].reshape(d,10)
        W=R@beta
        u=q[nfree:].reshape(2,10)
        a=P@beta+u[0]*U+u[1]*N
        obj=np.logaddexp(0.,a)-Y*a
        r=expit(a)-Y
        gu=np.stack([(r*U).mean(0),(r*N).mean(0)])+lam*u
        if report:
            projected=(np.clip(u-gu,1/16,7/16)-u) if constrained else gu
            return W,u,dict(projected_max=float(max(abs(H.T@r/n+lam*W).max(),abs(projected).max())))
        return obj.sum()/n+.5*lam*((W*W).sum()+(u*u).sum()),np.r_[(P.T@r/n+lam*R.T@W).ravel(),gu.ravel()]
    bounds=[(None,None)]*nfree+[(1/16,7/16)]*20 if constrained else None
    opt=minimize(fun,np.r_[np.zeros(nfree),np.full(20,.25)],jac=True,method='L-BFGS-B',bounds=bounds,
                 options=dict(maxiter=500,maxcor=25,ftol=1e-14,gtol=2e-8,maxls=35))
    W,u,dg=fun(opt.x,True)
    dg.update(success=bool(opt.success),message=str(opt.message),evaluations=int(opt.nfev))
    return W,u,dg

def code(X,Y,fit):
    m=Y.sum(0)
    sums=Y.T@X[fit]
    result=[]
    for j in range(10):
        dist=((X-sums[j]/m[j])**2).mean(1)
        dist[fit]*=(m[j]/(m[j]-Y[:,j]))**2
        result.append(np.rint(100*np.exp(-6*dist)).astype(int))
    return np.stack(result,1)

def compare(y,v,b):
    same=v.argmax(1)==b.argmax(1)
    return dict(differ=int((~same).sum()),won=int(((~same)&(v.argmax(1)==y)).sum()),lost=int(((~same)&(b.argmax(1)==y)).sum()))

def main(path):
    pin=out/'SOURCE_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['files'].items():assert digest(out.parent/f)==h
    old=np.load(original/'saved.npz',allow_pickle=False)
    old_scores=dict(zip(old['names'],old['v']))
    x,y,split=data(path)
    fit=split==0
    Y=np.eye(10)[y[fit]]
    codebook=code(x/100.,Y,fit)
    field=Field(x)
    field.x=.03+.001*codebook
    field.h=np.exp(-1.5*field.x)
    field.e=np.array([field.f.cell.extension(.03+.001*j)[0] for j in range(101)])[codebook]
    q=field.f.cell.solve_stationary(field.L+.5*field.d).threshold
    _,U,N,_=field.values(q,slice(None))
    rec=dict(freeze=digest(pin),models={},range_codes=[int(codebook.min()),int(codebook.max())])
    arr={'codes':codebook}
    for name,H,mean,sd in features(x,fit,rec):
        preds={}
        for method in ['STATIC','FREE','DYNAMIC','DIRECT']:
            tag=name+'_'+method
            start=time.perf_counter()
            if method in ('STATIC','FREE'):
                W,u,d=static(H[fit],Y,U[fit],N[fit],method=='STATIC')
            else:
                W,u,d=solve(H[fit],Y,('FY' if method=='DYNAMIC' else 'QP'),field,fit)
            d['fit_seconds']=time.perf_counter()-start
            a=H@W
            mid=a+u[0]*U+u[1]*N
            if method in ('STATIC','FREE'):
                v=expit(mid)
            else:
                v,c,md,d['max_residual']=field.exact(a,u)
                assert abs(md-mid).max()<1e-10
                d['table_v_diff']=float(abs(v-field.table(a,u,slice(None))).max())
                arr['c_'+tag]=c
            assert np.isfinite(v).all()
            preds[method]=v
            arr['v_'+tag]=v
            arr['W_'+tag]=W
            arr['u_'+tag]=u
            d['gains']=u.tolist()
            for k,part in enumerate(['training','validation','public']):
                m=split==k
                p=metrics(y[m],v[m],a[m],mid[m])
                refs={'BCE':old_scores[name+'_BCE'],'RIDGE':old_scores[name+'_RIDGE'],
                      'affine':a,'middle':mid,**preds}
                p['pairs']={k0:compare(y[m],v[m],r[m]) for k0,r in refs.items() if k0!=method}
                d[part]=p
            rec['models'][tag]=d
            print(tag,d['validation']['correct'],d['public']['correct'],d['public']['affine_disagree'],d['public']['middle_disagree'],d.get('projected_max'),flush=True)
    np.savez_compressed(out/'geometry.npz',**arr)
    rec['saved_sha256']=digest(out/'geometry.npz')
    with (out/'RESULT.json').open('x') as o:json.dump(rec,o,indent=2,allow_nan=False,default=float)
if __name__=='__main__':main(Path(sys.argv[1]))
