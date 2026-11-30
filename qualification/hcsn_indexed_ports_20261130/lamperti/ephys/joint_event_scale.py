"""Joint convex censored-event training of one positive distance scale and four drift weights."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import log_ndtr
from full_price_force import module
from landmark_fit import PERIOD,LOG2PI,cell,curve,pooled,metrics,law
from endpoint_likelihood import contract_grid,prepare,score


def objective(param,g):
    a=param[0];theta=param[1:];D=g['d'];phi=g['design'];t=g['t'];y=g['event'];w=g['weights']
    if a<=0:return np.inf,None,None
    d=a*D;mu=phi@theta;r=np.sqrt(t)
    A=(d+mu*t)/r;B=(-d+mu*t)/r
    ls,_,nmu,hmu=law(d,t,mu)
    U=np.exp(-2*mu*d+log_ndtr(B)-ls)
    M=np.exp(-.5*B*B-.5*LOG2PI-log_ndtr(B))
    Gmu=-nmu
    Gd=2*U*(M/r+mu)
    hdd=Gd*Gd+2*U*M*(A/t+mu/r)+4*mu*mu*U
    hdmu=Gd*Gmu-2*U*(1-2*d*mu-d*M/r)
    E=d+mu*t
    event_nll=.5*(LOG2PI+3*np.log(t))-np.log(d)+.5*(E*E)/t
    loss=w@np.where(y,event_nll,-ls)
    grad_a=w@np.where(y,-1/a+E*D/t,-Gd*D)
    grad_mu=(w*np.where(y,E,nmu))@phi
    Haa=w@np.where(y,1/a**2+D**2/t,hdd*D**2)
    Ham=(w*np.where(y,D,hdmu*D))@phi
    Hmm=phi.T@((w*np.where(y,t,hmu))[:,None]*phi)
    grad=np.r_[grad_a,grad_mu]
    H=np.block([[np.array([[Haa]]),Ham[None,:]],[Ham[:,None],Hmm]])
    return float(loss),grad,H


def newton(start,g):
    par=np.asarray(start,float)
    hist=[]
    for step in range(100):
        value,grad,H=objective(par,g)
        mineig=float(np.min(np.linalg.eigvalsh(H)))
        hist.append([value,float(abs(grad).max()),mineig,float(par[0])])
        if abs(grad).max()<3e-9:break
        if mineig<=0:raise ValueError(('joint Hessian not positive',hist[-1]))
        delta=np.linalg.solve(H,grad)
        for j in range(40):
            frac=2.**(-j)
            candidate=par-frac*delta
            if candidate[0]<=0:continue
            try:val,_,_=objective(candidate,g)
            except (ValueError,FloatingPointError):continue
            if np.isfinite(val) and val<=value-1e-4*frac*(grad@delta)+1e-15:break
        else:raise ValueError(('line search failed',hist[-1]))
        par=candidate
    if hist[-1][1]>1e-6:raise ValueError(('joint calibration did not converge',hist[-1]))
    return par,hist


def fit(g,prior):
    p,h=newton(np.r_[1.,prior],g)
    p2,h2=newton(np.r_[.1,np.zeros(4)],g)
    assert max(abs(p-p2))<2e-6
    # Normalize direction perturbations to keep them well within the physical a>0 domain.
    direc=np.linspace(.25,.75,5);direc[0]=.1*p[0];direc/=np.linalg.norm(direc)
    e=1e-5
    _,gr,H=objective(p,g)
    vp,gp,_=objective(p+e*direc,g);vm,gm,_=objective(p-e*direc,g)
    return dict(distance_scale=float(p[0]),physical_variance_multiplier=float(1/p[0]**2),
                theta=p[1:].tolist(),newton_history=h,second_start_steps=len(h2)-1,
                starting_point_max_discrepancy=float(abs(p-p2).max()),
                grad_dir_error=float(abs((vp-vm)/(2*e)-gr@direc)),
                hessian_dir_error=float(abs((gp-gm)/(2*e)-H@direc).max()))


def prepare_windows(data,threshold,target,m,coord):
    dd={d:cell(r['rows'][str(threshold)],threshold,m,coord,False) for d,r in data.items() if r['rows'][str(threshold)]}
    if target=='official':
        for d,g in dd.items():
            time=np.asarray(data[d]['rows'][str(threshold)],float)[:,5]
            g['event']=time>0;g['t']=np.where(g['event'],time,PERIOD)
    return dd


def paired(full,base):
    rng=np.random.default_rng(813087)
    ind=rng.integers(0,len(full),(4000,len(full)))
    out={}
    for k in ['joint_nll','binary_nll','brier']:
        delta=np.array([v[k]-base[d][k] for d,v in full.items()])
        out[k]=dict(mean=float(delta.mean()),ci95=np.quantile(delta[ind].mean(1),[.025,.975]).tolist())
    return out


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','cross-fit','official-fit','data','output']:
        ap.add_argument('--'+k,type=Path,required=True)
    for k in ['frozen','cross-scores','official-scores','matched','endpoints']:
        ap.add_argument('--'+k,type=Path)
    args=ap.parse_args()
    prior_price=json.loads(args.prices.read_text())['1']['arms']
    prior={'official':json.loads(args.official_fit.read_text()),'crossing':json.loads(args.cross_fit.read_text())}
    pde=module('event_amplitude_frozen_finance',args.pde_component);price=pde.reference(args.pricing)
    data=json.loads(args.data.read_text())
    if args.frozen:
        pars=json.loads(args.frozen.read_text())
        base_reports={'official':json.loads(args.official_scores.read_text()),'crossing':json.loads(args.cross_scores.read_text())}
        matched=json.loads(args.matched.read_text())
        finance_grid=contract_grid(pde,price,2048)
        tr=[]
        for rec in json.loads((args.endpoints/'endpoint_receipt.json').read_text()):
            name=str(rec['donor'])
            with np.load(args.endpoints/(name+'.npz')) as pack:
                raw=pack['1']
                good=(raw[:,0]>.25)&(raw[:,0]<2.25)&(raw[:,1]>.25)&(raw[:,1]<2.25)
                tr.append((name,raw[good]))
    output={}
    for target,th in [('official',40),('crossing',40),('crossing',45)]:
        tag=f'{target}_{th}'
        arms={}
        for name in ['full','drop_E','drop_P']:
            m=prior_price[name]
            c=curve(pde,price,th,m)
            d=prepare_windows(data,th,target,m,c)
            if args.frozen:
                f=pars[tag][name];a=f['distance_scale'];theta=np.array(f['theta'])
                pred={key:metrics(dict(g,d=a*g['d']),theta,False) for key,g in d.items()}
                fixed=base_reports[target][str(th)]['by_arm'][name]['event_newton']
                arms[name]=dict(pred=pred,vs_fixed=paired(pred,fixed))
                # Apply the identical adjusted parameters to subthreshold voltage.
                modified=dict(m,params=m['params'].copy(),drift=theta.tolist())
                modified['params'][0]-=2*np.log(a)
                curves=prepare(finance_grid,modified)
                score_rows={}
                image_diff=0
                for donor,df in tr:
                    p4=score(df,1,modified,curves,4)
                    p10=score(df,1,modified,curves,10)
                    image_diff=max(image_diff,abs(p4['conditional_exact']-p10['conditional_exact']))
                    score_rows[donor]=p10
                arms[name]['voltage']=dict(macro=float(np.mean([x['conditional_exact'] for x in score_rows.values()])),
                                         minimum_box_in_sd=min(v['min_width_in_sd'] for v in score_rows.values()),
                                         images_4_vs_10_max=image_diff,donors=score_rows)
            else:
                arms[name]=fit(pooled(d),prior[target][str(th)][name]['theta'])
        if args.frozen:
            ref=base_reports[target][str(th)]['by_arm']
            full=arms['full']['pred']
            summary={name:{q:float(np.mean([x[q] for x in r['pred'].values()])) for q in ['joint_nll','binary_nll','brier']}
                     for name,r in arms.items()}
            for name,r in arms.items():
                summary[name].update({q:sum(v[q] for v in r['pred'].values()) for q in ['events','predicted_events','windows']})
            four=ref['glm4']['event_newton'] if target=='official' else matched[str(th)]['held']
            versus={key:paired(full,other) for key,other in [('glm6',ref['glm']['event_newton']),('glm4',four),
                                                              ('drop_E',arms['drop_E']['pred']),('drop_P',arms['drop_P']['pred'])]}
            output[tag]=dict(arms=arms,summary=summary,full_minus=versus)
            print(tag,summary['full'],versus['glm6']['binary_nll'],arms['full']['voltage']['macro'],flush=True)
        else:
            output[tag]=arms
            print(tag,[(n,f['distance_scale'],f['physical_variance_multiplier'],f['newton_history'][-1]) for n,f in arms.items()],flush=True)
    args.output.write_text(json.dumps(output,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':main()
