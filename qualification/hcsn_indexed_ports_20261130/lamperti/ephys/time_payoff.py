"""Exact two-bin terminal hitting-time payoffs via convex three-class exponential tilt."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from coarsened_fit import ARMS,H,chart,observation
from landmark_fit import law
from payoff_tilt import raw_components
from two_mode import logmix,RIDGE
from full_price_force import module
from conditional_newton import diff


def bin_logs(arm,g,params,single,raw):
    n=len(g['event']);half=np.full(n,H/2)
    if arm=='factorized':
        hazard=np.exp(g['design6']@np.array(single['factorized']['hazard']))
        se=-H/2*hazard;fe=np.log(-np.expm1(se))
    else:
        def prob(q):return law(q[0]*g['dx'],half,g['design']@q[1:])[:2]
        if arm=='single':se,fe=prob(np.array(single['full']['param']))
        else:
            rec=params[arm+'_causal'];p=rec['starts'][rec['best']]
            eta=g['design6']@np.array(p['gate'])
            aa,bb=[prob(np.array(q)) for q in p['q']]
            se,fe=[logmix(x,y,eta)[0] for x,y in zip(aa,bb)]
    ls=raw['ls'];lf=raw['lf'];late=np.empty(n)
    lower=fe < np.log(.5)
    # Late mass = F(T)-F(T/2) = S(T/2)-S(T), choosing the better-resolved representation.
    for ix,big,small in [(lower,lf,fe),(~lower,se,ls)]:
        delta=small[ix]-big[ix]
        if np.any(delta>=0):raise ValueError('late bin probability below numerical resolution')
        late[ix]=big[ix]+np.log(-np.expm1(delta))
    logs=np.c_[ls,fe,late]
    assert abs(logsumexp(logs,axis=1)).max()<1e-10
    cls=np.where(g['event'],np.where(g['t']<=H/2,1,2),0)
    return dict(raw,base=logs,cls=cls)


def tilted(q,r):
    eta=r['P']@q[:-1]
    log=r['base']+np.c_[np.zeros(len(eta)),eta,eta+q[-1]]
    Z=logsumexp(log,axis=1)
    return log-Z[:,None],Z,eta


def fit(dd,beta):
    keys=['P','base','cls'];g={k:np.concatenate([p[k] for p in dd.values()]) for k in keys}
    P=g['P'];y=g['cls']
    w=np.concatenate([np.full(len(v['cls']),1/len(dd)/len(v['cls'])) for v in dd.values()])
    yA=(y>0);yL=(y==2);q=np.r_[beta,0.]
    penalty=np.r_[0.,np.full(len(q)-1,RIDGE)]
    def obj(q):
        logprobs,_,_=tilted(q,g);p=np.exp(logprobs);A=p[:,1:].sum(1);L=p[:,2]
        val=-(w@logprobs[np.arange(len(w)),y])+.5*(q*penalty)@q
        grad=np.r_[(w*(A-yA))@P,w@(L-yL)]+penalty*q
        Haa=P.T@((w*A*(1-A))[:,None]*P)
        cross=(w*L*(1-A))@P
        Hess=np.block([[Haa,cross[:,None]],[cross[None,:],np.array([[w@(L*(1-L))]])]])+np.diag(penalty)
        return val,grad,Hess
    hist=[]
    for i in range(100):
        value,gr,h=obj(q)
        hist.append([float(value),float(abs(gr).max()),float(np.linalg.eigvalsh(h)[0])])
        if abs(gr).max()<5e-10:break
        delta=np.linalg.solve(h,gr)
        for j in range(45):
            f=2.**-j;trial=q-f*delta
            if obj(trial)[0]<=value-1e-4*f*(gr@delta)+2e-15:break
        else:raise ValueError('line search')
        q=trial
    if hist[-1][1]>1e-7:raise ValueError('termination')
    return dict(theta=q.tolist(),trace=hist)


def score(r,q):
    lp,Z,eta=tilted(q,r);ev=r['event'];cls=r['cls']
    effect=Z-ev*eta-(cls==2)*q[-1]
    joint=r['joint']+effect;time=r['time']+effect
    lf=np.logaddexp(lp[:,1],lp[:,2]);binary=np.where(ev,-lf,-lp[:,0])
    end=joint[~ev]+lp[~ev,0]
    assert abs(end-(r['joint'][~ev]+r['ls'][~ev])).max()<1e-8
    return dict(unified=float(joint.mean()),time=float(time.mean()),binary=float(binary.mean()),
                alive_endpoint=float(end.mean()),predicted=float(np.exp(lf).sum()),predicted_early=float(np.exp(lp[:,1]).sum()),
                hits=int(ev.sum()),early=int((cls==1).sum()),windows=len(ev))


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','data','single','modes','previous','output']:
        ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);a=ap.parse_args()
    get=lambda f:json.loads(f.read_text())
    obs=get(a.data);price=get(a.prices)['1']['arms'];single=get(a.single)['fits'];modes=get(a.modes)['trained']
    prev=get(a.previous)['fits'];old=get(a.frozen)['fits'] if a.frozen else None
    pde=module('two_bin_pricing',a.pde_component);contract=pde.reference(a.pricing)
    cap=max(max(max(row[0],row[5]) for row in s['rows']) for s in obs.values())
    fits={};sc={};macro={}
    for arm in ['full','drop_E','drop_P','uniform','single','factorized']:
        m=price.get(arm if arm not in ('factorized','single') else 'full')
        geom=chart(pde,contract,m,cap) if m else None
        dd={}
        for d,v in obs.items():
            gg=observation(v['rows'],m,geom);rr=raw_components(arm,gg,modes,single)
            dd[d]=bin_logs(arm,gg,modes,single,rr)
        f=old[arm] if old else fit(dd,prev[arm+'_features']['beta'])
        fits[arm]=f;sc[arm]={d:score(v,np.array(f['theta'])) for d,v in dd.items()}
        macro[arm]={k:float(np.mean([r[k] for r in sc[arm].values()])) for k in ('unified','time','binary','alive_endpoint')}
        macro[arm].update({k:sum(r[k] for r in sc[arm].values()) for k in ('predicted','predicted_early','hits','early','windows')})
    full=sc['full'];gaps={}
    for arm,by in sc.items():
        gaps[arm]={k:diff([v[k] for v in full.values()],[by[d][k] for d in full]) for k in ('unified','time','binary','alive_endpoint')}
    a.output.write_text(json.dumps(dict(fits=fits,by_donor=sc,summary=macro,gaps=gaps),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
