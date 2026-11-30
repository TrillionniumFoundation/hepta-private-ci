"""Window-latent two-mode physical diffusion, using a four-by-four solve and scalar root per M-step."""
import argparse
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
from coarsened_fit import ARMS,H,chart,observation,pooled,pointwise
from conditional_newton import diff
from full_price_force import module
from landmark_fit import law

RIDGE=1e-4
STARTS=((3.,.15,.1),(2.,.4,.3),(7.,.6,.5))
WORK={}


def weighted_fit(g,weights,bounds):
    w=weights/weights.sum();Q=g['Q'];B=Q.T@((w/g['t'])[:,None]*Q)
    slope=-np.linalg.solve(B[1:,1:],B[1:,0])
    residual=Q[:,0]+Q[:,1:]@slope
    C=float(w@(residual**2/g['t']))
    alive=~g['event'];wc=w[alive];ctrl=g['c'][alive];omega=wc.sum()
    if C<=0:raise ValueError('scale unidentifiable')
    def eq(a):
        u=ctrl*a*a;u0=np.exp(-u)
        G=u*u0/(-np.expm1(-u))
        return C*a*a-1-2*(wc@G)
    lo=1/np.sqrt(C);hi=np.sqrt((1+2*omega)/C)
    if eq(lo)>=0:q=lo
    elif eq(hi)<=0:q=hi
    else:q=brentq(eq,lo,hi,xtol=2e-14)
    a=float(np.clip(q,*bounds))
    return np.r_[a,a*slope],bool(abs(a-q)>1e-10)


def logmix(p,q,eta):
    # Return log total density and exact posterior for the second component.
    l0=p-np.logaddexp(0.,eta);l1=q-np.logaddexp(0.,-eta)
    total=np.logaddexp(l0,l1)
    return total,np.exp(l1-total)


def gatefit(P,beta,w,r):
    if P.shape[1]==1:
        avg=w@r
        return np.array([np.log(avg)-np.log1p(-avg)])
    penalty=np.r_[0.,np.full(P.shape[1]-1,RIDGE)]
    def obj(b):
        e=P@b;pr=expit(e)
        return w@(np.logaddexp(0.,e)-r*e)+.5*(penalty*b)@b, (w*(pr-r))@P+penalty*b,P.T@((w*pr*(1-pr))[:,None]*P)+np.diag(penalty)
    b=beta.copy()
    for _ in range(35):
        val,grad,Hess=obj(b)
        if max(abs(grad))<2e-9:break
        step=np.linalg.solve(Hess,grad)
        for k in range(30):
            f=2.**-k;c=b-f*step
            if obj(c)[0]<=val-1e-4*f*(grad@step)+2e-14:break
        else:raise ValueError('gate Newton line search')
        b=c
    return b


def setup(q0,comb):
    one,two,p=comb
    return [q0*one,q0*two],p


def EM(g,P,q0,start):
    w=g['weights'];qs,p=setup(q0,start)
    b=np.zeros(P.shape[1]);b[0]=np.log(p)-np.log1p(-p)
    stable=0;last=np.inf;bounded=[False,False];trace=[]
    bounds=(q0[0]/100,q0[0]*100)
    for i in range(1501):
        log,r=logmix(-pointwise(qs[0],g),-pointwise(qs[1],g),P@b)
        raw=-float(w@log)
        val=raw+.5*RIDGE*(b[1:]@b[1:])
        if val>last+2e-10:raise ValueError(('EM likelihood increase',i,last,val))
        if i<3 or i%25==0:trace.append([i,val])
        stable=stable+1 if last-val<1e-9 else 0
        if stable>=3 or i==1500:break
        last=val
        qs[0],bounded[0]=weighted_fit(g,w*(1-r),bounds)
        qs[1],bounded[1]=weighted_fit(g,w*r,bounds)
        b=gatefit(P,b,w,r)
    # Canonical order: the larger distance scale has the lower physical variance.
    if qs[0][0]<qs[1][0]:
        qs=qs[::-1];b=-b;r=1-r;bounded=bounded[::-1]
    return dict(q=[q.tolist() for q in qs],gate=b.tolist(),train_nll=raw,penalized_nll=val,
                iterations=i,converged=stable>=3,bound_active=bounded,posterior_state2=float(w@r),
                prior_state2=float(w@expit(P@b)),trace=trace+[[i,val]])


def work(key):
    arm,gate=key;g,q=WORK[arm]
    P=g['design6'] if gate=='causal' else np.ones((len(g['t']),1))
    fitted=[EM(g,P,q,init) for init in STARTS]
    best=min(range(3),key=lambda i:fitted[i]['penalized_nll'])
    return arm+'_'+gate,dict(best=best,starts=fitted)


def scoring(model,g):
    q0,q1=map(np.array,model['q']);b=np.array(model['gate'])
    P=g['design6'] if len(b)>1 else np.ones((len(g['t']),1));eta=P@b
    joint,r=logmix(-pointwise(q0,g),-pointwise(q1,g),eta)
    one=[law(q[0]*g['dx'],np.full(len(eta),H),g['design']@q[1:]) for q in (q0,q1)]
    ls,_=logmix(one[0][0],one[1][0],eta);lf,_=logmix(one[0][1],one[1][1],eta)
    ev=g['event'];alive=~ev
    binary=np.where(ev,-lf,-ls);time=np.where(ev,-joint,-ls)
    end=-joint[alive]+ls[alive]
    assert abs((-joint).mean()-time.mean()-len(end)*end.mean()/len(eta))<1e-9
    return dict(unified=float(-joint.mean()),time=float(time.mean()),binary=float(binary.mean()),
                alive_endpoint=float(end.mean()),predicted=float(np.exp(lf).sum()),hits=int(ev.sum()),windows=len(eta),
                prior_state2=float(expit(eta).mean()),posterior_state2=float(r.mean()),
                posterior_state2_hits=float(r[ev].mean()) if ev.any() else None)


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','data','single','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);ap.add_argument('--baseline-scores',type=Path)
    ap.add_argument('--workers',type=int,default=3)
    a=ap.parse_args();obs=json.loads(a.data.read_text());pms=json.loads(a.prices.read_text())['1']['arms']
    single=json.loads(a.single.read_text());pde=module('two_mode_complete_contract',a.pde_component);p=pde.reference(a.pricing)
    cap=max(max(max(r[0],r[5]) for r in s['rows']) for s in obs.values())
    dd={};checks=[]
    for arm in ARMS:
        m=pms[arm] if arm in pms else None;cg=chart(pde,p,m,cap) if m else None
        raw={d:observation(s['rows'],m,cg) for d,s in obs.items()};dd[arm]=raw
        gr=pooled(raw);q=np.array(single['fits'][arm]['param']);WORK[arm]=(gr,q)
        if not a.frozen:
            w=gr['weights'];root,_=weighted_fit(gr,w,(0.,np.inf))
            checks.append(float(abs(root-q).max()))
    if a.frozen:trained=json.loads(a.frozen.read_text())['trained']
    else:
        assert max(checks)<2e-8
        # Fork read-only numeric arrays initialized above; each arm is independent.
        import multiprocessing as mp
        items=[(arm,gate) for arm in ARMS for gate in ('constant','causal')]
        with ProcessPoolExecutor(a.workers,mp_context=mp.get_context('fork')) as pool:
            trained=dict(pool.map(work,items))
    scores={}
    for ident,rec in trained.items():
        arm=ident.rsplit('_',1)[0];mo=rec['starts'][rec['best']]
        scores[ident]={d:scoring(mo,g) for d,g in dd[arm].items()}
    ref=json.loads(a.baseline_scores.read_text()) if a.baseline_scores else single
    combine={**scores,**ref['by_donor']}
    agg={};compar={}
    for name,by in combine.items():
        mean={k:float(np.mean([s[k] for s in by.values()])) for k in ('unified','time','binary','alive_endpoint')}
        mean.update({k:sum(s[k] for s in by.values()) for k in ('windows','hits','predicted')})
        if 'prior_state2' in next(iter(by.values())):
            mean['prior_state2']=float(np.mean([s['prior_state2'] for s in by.values()]))
            mean['posterior_state2']=float(np.mean([s['posterior_state2'] for s in by.values()]))
        agg[name]=mean
        full=scores['full_causal']
        compar[name]={k:diff([v[k] for v in full.values()],[by[d][k] for d in full]) for k in ('unified','time','binary','alive_endpoint')}
    a.output.write_text(json.dumps(dict(trained=trained,scores=scores,summary=agg,full_minus=compar,
                                  single_newton_vs_schur_max=max(checks) if checks else None),
                                  separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
