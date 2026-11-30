"""Compare true wall-crossing time to official spikes and decompose NLL without deleting observations."""
import argparse
import json
from pathlib import Path
import numpy as np
from coarsened_fit import H,chart
from conditional_newton import diff
from full_price_force import module
from landmark_fit import LOG2PI,law
from strong_hazard import raw,poisson_arrays,poisson_score
from true_debt import family
from two_mode import logmix
from voltage_history import hist_obs


def score_physical(g,t,ev,model):
    p=model['starts'][model['best']];eta=g['design6']@np.array(p['gate'])
    comp=[]
    for param in p['q']:
        q=np.array(param);d=q[0]*g['dx'];mu=g['design']@q[1:]
        ls,_,_,_=law(d,np.full(len(t),H),mu)
        lf=np.log(d)-.5*(LOG2PI+3*np.log(t))-.5*(d+mu*t)**2/t
        comp.append(np.where(ev,lf,ls))
    return -logmix(*comp,eta)[0]


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','debt','models','ph','official','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--sources',nargs='+',required=True);a=ap.parse_args();read=lambda f:json.loads(f.read_text())
    pp=module('crossmark_prices',a.pde_component);pr=pp.reference(a.pricing);db=family(pp)
    bonds=read(a.debt);power=read(a.prices)['1']['arms']['full'];phys=read(a.models)['fits']['full']
    ph=read(a.ph)['fits']['ph22'];pars=np.array(ph['options'][ph['selected']]['theta'])
    allmarks=read(a.official);out={}
    for spec in a.sources:
        tag,path=spec.split(',');obs=read(Path(path));marks=allmarks[tag];by={};delays=[]
        quarter_labels=['early5','5to10','10to15','15to20','uncrossed']
        cap=max(max(max(row[0],row[5]) for row in s['rows']) for s in obs.values())
        geom=chart(pp,pr,power,cap);debtshape=chart(db,pr,bonds['arms']['full'],cap)
        for d,v in obs.items():
            m=marks[d]['observations'];g=raw(v);t=g['t'];ev=g['event']
            assert len(m)==len(t)
            ot=np.array([r[2] if r[2] is not None else H for r in m]);oe=np.array([r[2] is not None for r in m],bool)
            assert ot.min()>0 and ot.max()<H+1e-9
            ot=np.minimum(ot,H)  # A marker exactly at the endpoint may round upward by 2e-14 ms.
            delta=np.array([r[3] if r[3] is not None else np.nan for r in m])
            valid=delta[ev & np.isfinite(delta)];delays.extend(valid.tolist())
            summary=dict(windows=len(t),crossings=int(ev.sum()),official=int(oe.sum()),
               both_windows=int((oe&ev).sum()),cross_only=int((ev&~oe).sum()),official_only=int((oe&~ev).sum()),
               matched3=int((abs(valid)<=3).sum()),matched10=int((abs(valid)<=10).sum()),
               nearest_missing=int(ev.sum()-len(valid)),nearest_before_prior_exclusion=int(((t+delta)<-15).sum()))
            gp=hist_obs(v['rows'],power,geom,True);gb=hist_obs(v['rows'],bonds['arms']['full'],debtshape,True)
            losses={}
            for label,tt,ee in [('cross',t,ev),('official',ot,oe)]:
                proxy=dict(g,t=tt,event=ee);cost=poisson_score(pars,poisson_arrays(proxy,'ph22'),proxy)[0]
                arr={'ph22':cost,'power':score_physical(gp,tt,ee,phys),'bond':score_physical(gb,tt,ee,bonds['fits']['full'])}
                cuts=[ee&(tt>lo)&(tt<=lo+5) for lo in (0,5,10,15)]+[~ee]
                means={n:float(s.mean()) for n,s in arr.items()}
                detail={n:{k:float(s[c].sum()/len(t)) for k,c in zip(quarter_labels,cuts)} for n,s in arr.items()}
                assert all(abs(sum(detail[n].values())-means[n])<1e-8 for n in means)
                losses[label]=dict(means=means,by_time=detail,counts=[int(c.sum()) for c in cuts])
            by[d]=dict(labels=summary,loss=losses)
        total={k:sum(r['labels'][k] for r in by.values()) for k in next(iter(by.values()))['labels']}
        A=np.array(delays);total['delay_quantiles_ms']=np.quantile(A,[0,.1,.25,.5,.75,.9,1]).tolist()
        total['matched10_delay_quantiles_ms']=np.quantile(A[abs(A)<=10],[.1,.25,.5,.75,.9]).tolist() if np.any(abs(A)<=10) else []
        total['official_positive_delay']=int((A>0).sum())
        comparison={}
        for label in ('cross','official'):
            power0=[r['loss'][label]['means']['power'] for r in by.values()]
            debt0=[r['loss'][label]['means']['bond'] for r in by.values()]
            ph0=[r['loss'][label]['means']['ph22'] for r in by.values()]
            comparison[label]=dict(power_minus_ph=diff(power0,ph0),bond_minus_ph=diff(debt0,ph0),
                mean=dict(power=float(np.mean(power0)),bond=float(np.mean(debt0)),ph22=float(np.mean(ph0))),
                by_time={n:{k:float(np.mean([r['loss'][label]['by_time'][n][k] for r in by.values()])) for k in quarter_labels}
                         for n in ('ph22','power','bond')})
        out[tag]=dict(total=total,by_donor=by,comparison=comparison)
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
