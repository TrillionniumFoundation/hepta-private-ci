"""Apply the same finite-horizon path calibration to Gamma precision, Weibull and time-varying PH."""
import argparse
import json
from pathlib import Path
import numpy as np
from coarsened_fit import H,chart
from conditional_newton import diff
from full_price_force import module
from gamma_precision import posterior,tails
from payoff_tilt import fit,scores
from strong_hazard import raw,poisson_arrays,poisson_score,weibull_score,endpoint_score
from two_mode import logmix
from true_debt import family
from voltage_history import hist_obs
from landmark_fit import law


def physics(g,pair,model):
    if pair:
        qp=[np.array(q) for q in model['q']];b=g['design6']@np.array(model['gate'])
        from coarsened_fit import pointwise
        obs=[-pointwise(q,g) for q in qp]
        L=[law(q[0]*g['dx'],np.full(len(g['t']),H),g['design']@q[1:])[:2] for q in qp]
        ls,lf=[logmix(x,y,b)[0] for x,y in zip(*L)];J=-logmix(*obs,b)[0]
    else:
        p=np.array(model['param']);dim=g['design'].shape[1];k=p[-1];theta=p[:dim]
        J,_,_,be,_=posterior(g,theta,p[dim:-1],k)
        ls,lf,_,_=tails(g['dx'],g['design']@theta,be,k,H)
    return dict(P=g['design6'],ls=ls,lf=lf,event=g['event'],joint=J,time=np.where(g['event'],J,-ls))


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','bond','gamma','hazard','data','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);a=ap.parse_args();read=lambda f:json.loads(f.read_text())
    obs=read(a.data);debt=read(a.bond);gamma=read(a.gamma)['fits']['bond'];ph=read(a.hazard)['fits'];m=debt['arms']['full']
    pp=module('gamma_tilt_frozen_price',a.pde_component);pr=pp.reference(a.pricing)
    cap=max(max(max(r[0],r[5]) for r in v['rows']) for v in obs.values());geom=chart(family(pp),pr,m,cap)
    old=read(a.frozen)['fits'] if a.frozen else None
    sets={n:{} for n in ['gamma','double','ph22','weibull']}
    for d0,o in obs.items():
        g=hist_obs(o['rows'],m,geom,True);r=raw(o)
        sets['gamma'][d0]=physics(g,False,gamma['starts'][gamma['best']])
        db=debt['fits']['full'];sets['double'][d0]=physics(g,True,db['starts'][db['best']])
        base=ph['ph22'];b=np.array(base['options'][base['selected']]['theta'])
        D,ex,ev=poisson_arrays(r,'ph22')
        tp,_,_=poisson_score(b,(D,ex,ev),r);logsp=-5*np.exp(D@b).sum(1)
        tw,_,_=weibull_score(r,ph['weibull']);logsw=-np.exp(r['P']@np.array(ph['weibull']['theta'][:-1]))
        xep=endpoint_score(r,ph['endpoint'])
        for name,time,ls in [('ph22',tp,logsp),('weibull',tw,logsw)]:
            lf=np.log(-np.expm1(ls));J=time.copy();J[~r['event']]+=xep
            sets[name][d0]=dict(P=r['P'],ls=ls,lf=lf,event=r['event'],joint=J,time=time)
    trained={};sc={};macro={};gaps={}
    for n,data in sets.items():
        for kind in ['features','none']:
            key=n+'_'+kind;f=old[key] if old else (fit(data,kind) if kind=='features' else dict(beta=[0.]))
            trained[key]=f;sc[key]={d:scores(v,np.array(f['beta'])) for d,v in data.items()}
    full=sc['gamma_features']
    for n,dd in sc.items():
        macro[n]={k:float(np.mean([v[k] for v in dd.values()])) for k in ('time','unified','binary','alive_endpoint')}
        macro[n].update({k:sum(v[k] for v in dd.values()) for k in ('predicted','hits','windows')})
        gaps[n]={k:diff([v[k] for v in full.values()],[dd[d][k] for d in full]) for k in ('unified','time','binary','alive_endpoint')}
    a.output.write_text(json.dumps(dict(fits=trained,by_donor=sc,summary=macro,full_minus=gaps),
                                  separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
