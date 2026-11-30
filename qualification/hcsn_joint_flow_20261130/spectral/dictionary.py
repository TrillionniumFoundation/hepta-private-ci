"""Bounded linear inverse of a physical response dictionary for blind neurons."""
import itertools
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import expm,expm_frechet
from scipy.optimize import least_squares

from pulse import DRIVES,HIT,PHYS_HI,PHYS_LO,WORDS_3
from spectral import Observer,initial,rollout

HERE=Path(__file__).resolve().parent

class Response:
    def __init__(self):
        self.geom=Observer()
        self.start=initial(self.geom)[:13]
        j=np.searchsorted(self.geom.x,.3)
        self.release0=np.zeros(13)
        self.slope=np.zeros(13)
        delta=self.geom.x[j]-self.geom.x[j-1]
        self.slope[j:j+2]=[-1/delta,1/delta]
        self.release0[j]=1
        self.release0-=self.geom.x[j-1]*self.slope

    def kernels(self,theta,deriv=False):
        offset,gain,location=theta
        mats=[]
        grads=[]
        for symbol in DRIVES:
            mu=offset+gain*symbol
            generator=.25*self.geom.generator(mu,False)
            if deriv:
                mat,der=expm_frechet(generator,.25*self.geom.generator(mu,True))
                der[0]=0.
                reset_der=np.zeros_like(mat)
                reset_der[0]=self.slope
                grads.append(np.stack([der,der*symbol,reset_der]))
            else:
                mat=expm(generator)
            mat[0]=self.release0+location*self.slope
            mats.append(mat)
        return np.stack(mats),np.stack(grads) if deriv else None

    def sample(self,theta,jacobian=False):
        trans,dtrans=self.kernels(theta,jacobian)
        mass=np.tile(self.start,(27,1))
        jac=np.zeros((27,13,3))
        for ids in WORDS_3.T:
            if jacobian:
                jac=(np.einsum('nis,nij->njs',jac,trans[ids])
                     +np.einsum('ni,nsij->njs',mass,dtrans[ids]))
            mass=np.einsum('ni,nij->nj',mass,trans[ids])
        rates=np.r_[self.start@trans[:,:,0].T,mass[:,0]]
        if jacobian:
            return rates,np.vstack((np.einsum('i,asi->as',self.start,dtrans[:,:,:,0]),jac[:,0,:]))
        return rates

    def optimizer(self,y):
        last=[None,None]
        def get(x):
            if last[0] is None or not np.array_equal(x,last[0]):
                rates,jac=self.sample(x,True)
                last[:]=[x.copy(),(rates-y,jac)]
            return last[1]
        res=least_squares(lambda x:get(x)[0],[0.,-.35,.28],jac=lambda x:get(x)[1],
                          bounds=(PHYS_LO,PHYS_HI),ftol=1e-12,xtol=1e-12,gtol=1e-12,max_nfev=80)
        return res.x,int(res.nfev)

class Dictionary:
    def __init__(self,response):
        self.offsets=np.linspace(PHYS_LO[0],PHYS_HI[0],33)
        self.gains=np.linspace(PHYS_LO[1],PHYS_HI[1],41)
        self.nodes=np.zeros((33,41,30))
        self.slopes=np.zeros_like(self.nodes)
        # Expensive transition exponentials are reused for repeated public drift values.
        cache={}
        for i,o in enumerate(self.offsets):
            for j,g in enumerate(self.gains):
                mats=[]
                for drive in DRIVES:
                    mu=o+drive*g
                    key=round(float(mu),14)
                    if key not in cache:
                        mat=expm(.25*response.geom.generator(mu,False))
                        mat[0]=0.
                        cache[key]=mat
                    mats.append(cache[key])
                mats=np.stack(mats)
                one=response.start@mats
                first=one[:,0]
                # Removing the refractory row from the second transition leaves all paths
                # which can fire on tick three without releasing a tick-one firing cell.
                survival=np.einsum('ai,bij->abj',one,mats)
                end=mats[:,:,0]
                base=np.einsum('abi,ci->abc',survival,end)
                reset=(response.release0+PHYS_LO[2]*response.slope)@end.T
                extra=first[:,None,None]*reset[None,None,:]
                slope=first[:,None,None]*(response.slope@end.T)[None,None,:]
                self.nodes[i,j]=np.r_[first,(base+extra).ravel()]
                self.slopes[i,j]=np.r_[np.zeros(3),np.broadcast_to(slope,(3,3,3)).ravel()]
        self.derivatives=[np.gradient(table,self.offsets,self.gains,axis=(0,1),edge_order=2)
                          for table in [self.nodes,self.slopes]]
        self.denom=(self.slopes*self.slopes).sum(axis=2)
        self.conditioned_nodes=len(cache)

    def inverse(self,y,refine):
        delta=y-self.nodes
        dr=np.clip((delta*self.slopes).sum(axis=2)/self.denom,0,PHYS_HI[2]-PHYS_LO[2])
        error=delta-self.slopes*dr[:,:,None]
        ind=np.unravel_index(np.argmin(np.einsum('ijk,ijk->ij',error,error)),dr.shape)
        r=dr[ind]
        theta=np.array([self.offsets[ind[0]],self.gains[ind[1]],r+PHYS_LO[2]])
        if not refine:
            return theta
        columns=[self.derivatives[0][k][ind]+r*self.derivatives[1][k][ind] for k in (0,1)]
        jac=np.column_stack(columns+[self.slopes[ind]])
        residual=error[ind]
        low=PHYS_LO-theta
        high=PHYS_HI-theta
        ix=np.arange(3)
        unconstrained=np.linalg.lstsq(jac,residual,rcond=None)[0]
        if np.all((unconstrained>=low)&(unconstrained<=high)):
            return theta+unconstrained
        # Exact bounded three-variable least squares by active-set enumeration.
        best_loss=np.inf
        best_step=np.zeros(3)
        for flags in itertools.product([-1,0,1],repeat=3):
            flags=np.asarray(flags)
            fixed=flags!=0
            step=np.where(flags<0,low,high)
            rhs=residual-jac[:,fixed]@step[fixed]
            if np.any(~fixed):
                step[~fixed]=np.linalg.lstsq(jac[:,~fixed],rhs,rcond=None)[0]
            if np.any((step[~fixed]<low[~fixed])|(step[~fixed]>high[~fixed])):
                continue
            dist=np.linalg.norm(residual-jac@step)
            if dist<best_loss:
                best_loss,best_step=dist,step.copy()
        return theta+best_step

def main():
    response=Response()
    begin=time.perf_counter()
    table=Dictionary(response)
    build_seconds=time.perf_counter()-begin
    checks=[]
    for i,j in [(0,0),(32,40),(8,18),(17,21)]:
        theta=[table.offsets[i],table.gains[j],.305]
        tab=table.nodes[i,j]+(.305-PHYS_LO[2])*table.slopes[i,j]
        checks.append(float(np.max(abs(tab-response.sample(theta)))))
    assert max(checks)<1e-13
    rng=np.random.default_rng(410150)
    thetas=rng.uniform([-.22,-1.15,.255],[.23,-.12,.354],size=(48,3))
    words=np.random.default_rng(63178).integers(0,3,(160,64))
    out=[]
    for i,theta in enumerate(thetas):
        true_rates=response.sample(theta)
        true_hits=rollout(words,response.start,response.kernels(theta)[0],HIT)[:,0]
        for n in (None,256,4096,65536):
            y=true_rates if n is None else rng.binomial(n,true_rates)/n
            record=dict(cell=i,n=n,truth=theta.tolist())
            for strategy in ('iterative','profile','linear'):
                begin=time.perf_counter()
                if strategy=='iterative':
                    estimate,nfev=response.optimizer(y)
                    record['nfev']=nfev
                else:
                    estimate=table.inverse(y,strategy=='linear')
                elapsed=time.perf_counter()-begin
                hits=rollout(words,response.start,response.kernels(estimate)[0],HIT)[:,0]
                record[strategy]=dict(ms=1000*elapsed,theta=estimate.tolist(),
                    held_rmse=float(np.sqrt(np.mean((hits-true_hits)**2))))
            out.append(record)
    summary=[]
    for n in (None,256,4096,65536):
        batch=[r for r in out if r['n']==n]
        v=dict(n=n)
        for m in ('iterative','profile','linear'):
            err=np.array([r[m]['held_rmse'] for r in batch])
            base=np.array([r['iterative']['held_rmse'] for r in batch])
            v[m]=dict(mean_held_rmse=float(err.mean()),mean_absolute_difference=float(np.mean(abs(err-base))),
               within_0001=int(np.sum(abs(err-base)<=1e-4)),median_ms=float(np.median([r[m]['ms'] for r in batch])),
               sum_ms=float(sum(r[m]['ms'] for r in batch)),
               parameter_mae=np.mean([abs(np.array(r[m]['theta'])-r['truth']) for r in batch],axis=0).tolist())
        summary.append(v)
    record=dict(build_seconds=build_seconds,unique_drifts=table.conditioned_nodes,checks=checks,results=out,summary=summary)
    (HERE/'dictionary_results.json').write_text(json.dumps(record,indent=2)+'\n')
    print('Setup',build_seconds)
    for r in summary:
        print(r['n'],[(k,r[k]['mean_held_rmse'],r[k]['within_0001'],r[k]['median_ms']) for k in ['iterative','profile','linear']])
if __name__=='__main__':
    main()
