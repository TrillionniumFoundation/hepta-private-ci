"""Design and evaluate terminal-only interventions under a matched cell-tick budget."""
import itertools
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import least_squares
from scipy.linalg import expm

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from dictionary import Response
from pulse import DRIVES,HIT,PHYS_LO,PHYS_HI
from spectral import INDEX,WORDS,rollout,train_states

def groups(words):
    return [(np.array([i for i,w in enumerate(words) if len(w)==n],dtype=int),
             np.array([w for w in words if len(w)==n],dtype=int)) for n in sorted(set(map(len,words)))]

def endpoints(mats,dm,start,by_length):
    output=np.zeros(sum(len(ix) for ix,_ in by_length))
    sensitivities=np.zeros((len(output),3)) if dm is not None else None
    for ix,ws in by_length:
        state=np.tile(start,(len(ws),1))
        if dm is not None:
            grad=np.zeros((len(ws),13,3))
        for keys in ws.T:
            if dm is not None:
                grad=np.einsum('nis,nij->njs',grad,mats[keys])+np.einsum('ni,nsij->njs',state,dm[keys])
            state=np.einsum('ni,nij->nj',state,mats[keys])
        output[ix]=state[:,0]
        if dm is not None:
            sensitivities[ix]=grad[:,0]
    return output,sensitivities

def allocate_design(info,iterations):
    w=np.full(len(info),1./len(info))
    for _ in range(iterations):
        current=np.einsum('n,nij->ij',w,info)
        multipliers=np.einsum('ij,nji->n',np.linalg.inv(current),info)/3.
        w*=multipliers
        w/=w.sum()
    return w

def select(response):
    candidates=[w for w in WORDS if len(w) in (1,3,5,7)]
    indexes=np.array([INDEX[w] for w in candidates])
    costs=np.array([1+len(w) for w in candidates])
    info=np.zeros((len(candidates),3,3));avg=np.zeros(len(candidates))
    ranges=PHYS_HI-PHYS_LO
    for theta in itertools.product(np.linspace(-.2,.2,3),np.linspace(-1.1,-.15,3),np.linspace(.26,.35,3)):
        mats,dm=response.kernels(theta,True)
        states,sens=train_states(mats,response.start,dm)
        p=states[indexes,0]
        j=sens[indexes,0,:]*ranges
        info+=j[:,:,None]*j[:,None,:]/(p*(1-p)*costs)[:,None,None]/27
        avg+=p/27
    prior=np.array(allocate_design(info,1500))
    chosen=np.sort(np.argsort(-prior,kind='stable')[:12])
    weight=allocate_design(info[chosen],3000)
    base=np.array([i for i,w in enumerate(candidates) if len(w)<=3])
    def arm(ix,w):
        return {'words':[candidates[i] for i in ix],'fraction':w,'prior':avg[ix],
                'information':np.einsum('n,nij->ij',w,info[ix]),'cost':costs[ix]}
    return {'base':arm(base,costs[base]/costs[base].sum()),'design':arm(chosen,weight)}

def allocation(arm,n):
    total=114*n
    ideal=total*arm['fraction']/arm['cost']
    counts=np.floor(ideal).astype(int)
    left=int(total-counts@arm['cost'])
    while np.any(arm['cost']<=left):
        ids=np.flatnonzero(arm['cost']<=left)
        i=ids[np.argmax((ideal-counts)[ids])]
        counts[i]+=1
        left-=arm['cost'][i]
    return counts

def bounded_step(jac,residual,x):
    low,high=PHYS_LO-x,PHYS_HI-x
    step=np.linalg.lstsq(jac,residual,rcond=None)[0]
    if np.all((step>=low)&(step<=high)):
        return x+step
    best=np.inf;optimal=np.zeros(3)
    for flags in itertools.product([-1,0,1],repeat=3):
        fixed=np.array(flags)!=0
        step=np.where(np.array(flags)<0,low,high)
        res=residual-jac[:,fixed]@step[fixed]
        if np.any(~fixed):
            step[~fixed]=np.linalg.lstsq(jac[:,~fixed],res,rcond=None)[0]
        if np.any((step[~fixed]<low[~fixed])|(step[~fixed]>high[~fixed])):
            continue
        cost=np.sum((jac@step-residual)**2)
        if cost<best:
            best,optimal=cost,step
    return x+optimal

class Table:
    def __init__(self,response,all_words):
        self.coords=[np.linspace(lo,hi,n) for lo,hi,n in zip(PHYS_LO,PHYS_HI,[33,41,9])]
        self.probes=groups(all_words)
        self.data=np.empty((33,41,9,len(all_words)));cache={}
        # In a word of L ticks the reset can enter the final hit at most floor((L-1)/2)
        # times. Four distinct reset locations suffice for L <= 7.
        reset_axis=self.coords[2]
        poly_nodes=np.array([0,2,6,8])
        rvec=np.linspace(-1,1,9)
        interpolation=np.vander(rvec,4)@np.linalg.inv(np.vander(rvec[poly_nodes],4))
        for i,o in enumerate(self.coords[0]):
            for j,g in enumerate(self.coords[1]):
                base=[]
                for drive in DRIVES:
                    key=round(float(o+g*drive),14)
                    if key not in cache:
                        cache[key]=expm(.25*response.geom.generator(o+g*drive,False))
                    base.append(cache[key])
                mats=np.stack(base)
                coarse=[]
                for idx in poly_nodes:
                    mats[:,0,:]=response.release0+reset_axis[idx]*response.slope
                    coarse.append(endpoints(mats,None,response.start,self.probes)[0])
                self.data[i,j]=interpolation@np.stack(coarse)
        self.derivatives=np.stack(np.gradient(self.data,*self.coords,axis=(0,1,2),edge_order=2),axis=-1)
        self.polynomial_check=[]
        for i,j,k in [(0,40,1),(32,0,3),(15,22,4),(25,36,5),(5,8,7)]:
            th=[self.coords[0][i],self.coords[1][j],self.coords[2][k]]
            prob=endpoints(response.kernels(th)[0],None,response.start,self.probes)[0]
            self.polynomial_check.append(float(np.max(abs(prob-self.data[i,j,k]))))
        assert max(self.polynomial_check)<3e-13

    def fit(self,y,weights,ix):
        values=self.data[:,:,:,ix]
        err=(y-values)*weights
        index=np.unravel_index(np.argmin(np.einsum('ijkl,ijkl->ijk',err,err)),err.shape[:3])
        x=np.array([axis[j] for axis,j in zip(self.coords,index)])
        jac=self.derivatives[index][ix]*weights[:,None]
        return bounded_step(jac,err[index],x)

def exact_fit(resp,probes,obs,weights):
    last=[None,None]
    def get(x):
        if last[0] is None or not np.array_equal(last[0],x):
            mats,dm=resp.kernels(x,True)
            p,jac=endpoints(mats,dm,resp.start,probes)
            last[:]=[x.copy(),((p-obs)*weights,jac*weights[:,None])]
        return last[1]
    return least_squares(lambda x:get(x)[0],[0.,-.35,.28],jac=lambda x:get(x)[1],
              bounds=(PHYS_LO,PHYS_HI),max_nfev=80,ftol=1e-12,xtol=1e-12,gtol=1e-12).x

def experiment(select_fn=select, parameter_seed=771450, test_seed=72410, cells=36, output="results.json", target="design"):
    start=time.perf_counter();response=Response()
    arms=select_fn(response)
    design_seconds=time.perf_counter()-start
    words=sorted(set(w for arm in arms.values() for w in arm['words']),key=lambda w:(len(w),w))
    for arm in arms.values():
        arm['ix']=np.array([words.index(w) for w in arm['words']]);arm['probes']=groups(arm['words'])
    start=time.perf_counter();table=Table(response,words);table_s=time.perf_counter()-start
    rng=np.random.default_rng(parameter_seed)
    thetas=rng.uniform([-.22,-1.15,.255],[.23,-.12,.354],size=(cells,3))
    test=np.random.default_rng(test_seed).integers(0,3,(160,64))
    results=[]
    for cell,theta in enumerate(thetas):
        mats,_=response.kernels(theta)
        p=endpoints(mats,None,response.start,table.probes)[0]
        truth=rollout(test,response.start,mats,HIT)[:,0]
        for n in (64,256,4096):
            for key,arm in arms.items():
                counts=allocation(arm,n)
                obs=np.divide(rng.binomial(counts,p[arm['ix']]),counts,out=np.zeros(len(counts)),where=counts>0)
                weights=np.sqrt(counts/(arm['prior']*(1-arm['prior'])))
                weights/=max(weights)
                record=dict(cell=cell,truth=theta.tolist(),n=n,arm=key,counts=counts.tolist(),
                            cell_ticks=int(counts@arm['cost']))
                for name in ('direct','iterative'):
                    start=time.perf_counter()
                    if name=='direct':
                        fit=table.fit(obs,weights,arm['ix'])
                    else:
                        fit=exact_fit(response,arm['probes'],obs,weights)
                    ms=1000*(time.perf_counter()-start)
                    held=rollout(test,response.start,response.kernels(fit)[0],HIT)[:,0]
                    record[name]=dict(theta=fit.tolist(),held_rmse=float(np.sqrt(np.mean((held-truth)**2))),ms=ms)
                results.append(record)
    aggregate=[]
    for n in (64,256,4096):
        for m in ['direct','iterative']:
            rec={'n':n,'method':m}
            measurements={}
            for a in arms:
                sub=[r for r in results if r['n']==n and r['arm']==a]
                rmse=np.array([r[m]['held_rmse'] for r in sub])
                measurements[a]=rmse
                rec[a]=dict(held_rmse=float(rmse.mean()),median_rmse=float(np.median(rmse)),
                    median_ms=float(np.median([r[m]['ms'] for r in sub])),
                    mean_absolute_param=np.mean([abs(np.array(r[m]['theta'])-r['truth']) for r in sub],axis=0).tolist())
            diff=measurements[target]-measurements['base']
            boot=np.random.default_rng(553).choice(diff,(12000,len(diff)),replace=True).mean(1)
            rec['paired_difference']=float(diff.mean());rec['ci']=np.quantile(boot,[.025,.975]).tolist()
            aggregate.append(rec)
    arm_docs={k:{'words':[list(w) for w in a['words']],'cost_share':a['fraction'].tolist(),
                'prior_probability':a['prior'].tolist(),'information_eigenvalues':np.linalg.eigvalsh(a['information']).tolist()}
              for k,a in arms.items()}
    doc=dict(design_seconds=design_seconds,table_seconds=table_s,polynomial_max_errors=table.polynomial_check,
             arms=arm_docs,summary=aggregate,results=results)
    (HERE/output).write_text(json.dumps(doc,indent=2)+'\n')
    print(design_seconds,table_s,table.polynomial_check,flush=True)
    for r in aggregate:
        print(r['n'],r['method'],r['base']['held_rmse'],r[target]['held_rmse'],r['ci'])
if __name__=='__main__':
    experiment()
