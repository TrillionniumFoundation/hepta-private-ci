"""Optimistic identity bound plus true separate-sweep adaptation for 154 frozen candidates."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from conditional_newton import inputs,combined,data,diff
from endpoint_likelihood import contract_grid,prepare
from joint_pareto import waves,waveobj
from joint_event_scale import prepare_windows
from landmark_fit import curve,metrics,cell
from full_price_force import module


def oracle(w,t):
    n,k=w.shape
    c=np.r_[np.zeros(n*k),1.]
    caps=np.vstack((np.r_[w.ravel()/n,-1],np.r_[t.ravel()/n,-1]))
    donor=np.pad(np.kron(np.eye(n),np.ones((1,k))),[(0,0),(0,1)])
    p=linprog(c,A_ub=caps,b_ub=np.zeros(2),A_eq=donor,b_eq=np.ones(n),
              bounds=[(0,None)]*(n*k)+[(None,None)],method='highs')
    assert p.success,p.message
    weights=p.x[:-1].reshape(n,k);s=-p.ineqlin.marginals[0]
    dual=float(np.min(s*w+(1-s)*t,axis=1).mean())
    assert abs(dual-p.fun)<1e-8
    return dict(max_gap_lower_bound=float(p.fun),dual=float(dual),wave_dual_weight=s,
                realized_gaps=[float((v*weights).sum()/n) for v in (w,t)],
                active=[[(int(j),float(row[j])) for j in np.flatnonzero(row>1e-9)] for row in weights],
                individual_best_max=np.minimum.reduce(np.maximum(w,t),axis=1).tolist())


def per_donor_record(raw,sw,landmark,donor,price,curve_event,curve_wave,baseline,base_geom,base_theta,glm,models):
    raw_x=raw['1']
    obs=landmark[donor]['rows']['40']
    assigned=sorted(sw,key=lambda s:(round(s['measured_pA'],1),s['sweep']))
    slot={s['sweep']:i%2 for i,s in enumerate(assigned)}
    foldv=np.concatenate([np.full(s['retained']['1'],slot[s['sweep']],int) for s in sw])
    assert len(raw_x)==len(foldv)
    actual={}
    for h in (0,1):
        subset=raw_x[foldv==h]
        selected=[r for r in obs if slot[int(r[-1])]==h]
        info={donor:dict(rows={'40':selected})}
        event=prepare_windows(info,40,'official',price,curve_event)[donor]
        G=dict(event,design=cell(selected,40,price,curve_event,True)['design'])
        baseline_t=metrics(G,glm,True)
        W=combined({donor:inputs(subset,curve_wave,price)},1)
        W0=combined({donor:inputs(subset,base_geom,baseline)},1)
        baseline_w=float(waveobj(base_theta,waves(W0,1.))[0])
        rec=[]
        for a,row in models.items():
            P=waves(W,float(a));e=dict(event,d=float(a)*event['d'])
            for lam,fit in row.items():
                th=np.array(fit['theta'])
                rec.append((float(waveobj(th,P)[0])-baseline_w,metrics(e,th,False)['joint_nll']-baseline_t['joint_nll']))
        actual[str(h)]=dict(events=int(event['event'].sum()),n_wave=len(W['z']),n_event=len(event['t']),
                            sweeps=sorted(k for k,f in slot.items() if f==h),gaps=rec)
    return actual


def aggregate_pair(rows,choices):
    dd={}
    for donor,entry in rows.items():
        first,second=entry['0'],entry['1']
        ii=choices[donor]
        w=np.array([[s['n_wave'],s['n_event']] for s in (first,second)])
        errors=np.array([first['gaps'][ii[0]],second['gaps'][ii[1]]])
        dd[donor]=((w*errors).sum(0)/w.sum(0)).tolist()
    ww=np.array(list(dd.values()))
    zero=np.zeros(len(ww))
    return dict(by_donor=dd,overall_wave=diff(ww[:,0],zero),overall_event=diff(ww[:,1],zero),
                donors_both_under_margin=int(np.sum((ww<=.01).all(axis=1))))


def main():
    ap=argparse.ArgumentParser()
    for key in ['pricing','pde-component','prices','manifest','endpoints','landmarks','fits','voltage-benchmark','event-fit','scores','output']:
        ap.add_argument('--'+key,type=Path,required=True)
    a=ap.parse_args()
    read=lambda f:json.loads(f.read_text())
    m=read(a.prices)['1']['arms'];manifest=read(a.manifest);land=read(a.landmarks)
    fits=read(a.fits)['rows'];pars=[(sc,lam) for sc,row in fits.items() for lam in row];scores=read(a.scores)['rows']
    mem=read(a.voltage_benchmark)['by_lag']['1']
    v0=mem['macro']['drop_both']['conditioned_newton']['train']
    glm=read(a.event_fit)['40']['glm'];t0=glm['history'][-1][0]
    global_ix=int(np.argmin([max(row['train_wave']-v0,row['train_spike']-t0) for val in fits.values() for row in val.values()]))
    ref_th=np.array(mem['arms']['drop_both']['newton']['theta'])
    pde=module('donor_identity_price',a.pde_component);p=pde.reference(a.pricing)
    g=contract_grid(pde,p,2048);wave=prepare(g,m['full']);base=prepare(g,m['drop_both'])
    event=curve(pde,p,40,m['full'])
    raw=data(a.endpoints);sub={str(x['donor']):x['sweeps'] for x in manifest['records'] if x['selected'] and str(x['donor']) in raw}
    folds={}
    for donor,panel in raw.items():
        folds[donor]=per_donor_record(panel,sub[donor],land,donor,m['full'],event,wave,m['drop_both'],base,ref_th,np.array(glm['theta']),fits)
    matrices={}
    for donor,v in folds.items():
        w=np.array([[s['n_wave'],s['n_event']] for s in v.values()])
        x=np.array([s['gaps'] for s in v.values()])
        matrices[donor]=(x*w[:,None,:]).sum(0)/w.sum(0)
    observed=np.array(list(matrices.values()));rep=observed.mean(0);maxerr=0.
    for k,(scale,lam) in enumerate(pars):
        s=scores[scale][lam]
        maxerr=max(maxerr,abs(float(rep[k,0])-s['wave_gap']['mean']),abs(float(rep[k,1])-s['time_gap']['mean']))
    assert maxerr<2e-8,maxerr
    lb=oracle(observed[:,:,0],observed[:,:,1])
    byfold={d:[int(np.argmin(np.max(np.array(v[str(1-f)]['gaps']),axis=1))) for f in (0,1)] for d,v in folds.items()}
    fixed={d:[global_ix,global_ix] for d in raw}
    loo={}
    for i,d in enumerate(raw):
        jj=int(np.argmin(np.max(np.delete(observed,i,axis=0).mean(0),axis=1)))
        loo[d]=[jj,jj]
    meta={d:[{k:v for k,v in r.items() if k!='gaps'} for r in row.values()] for d,row in folds.items()}
    out=dict(candidates=pars,oracle=lb,reconstruction_max_error=maxerr,donors=list(raw),folds=meta,
             individual_choice=byfold,calibration=aggregate_pair(folds,byfold),global_choice=global_ix,
             global_fixed=aggregate_pair(folds,fixed),leave_donor_choice=loo,leave_other_donors=aggregate_pair(folds,loo))
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
