"""Check training statistics, paired cross-observation diagnostic and numerical mass at extremes."""
import argparse
import json
from pathlib import Path
import numpy as np
from conditional_newton import data,inputs,numerical_moments,diff
from endpoint_likelihood import contract_grid,prepare,survival
from joint_event_scale import prepare_windows
from landmark_fit import metrics,curve
from full_price_force import module


def main():
    q=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','fitted','scores','endpoints','landmarks','membrane','output']:
        q.add_argument('--'+k,type=Path,required=True)
    a=q.parse_args()
    pm=json.loads(a.prices.read_text())['1']['arms'];pars=json.loads(a.fitted.read_text())
    scored=json.loads(a.scores.read_text());tr=json.loads(a.landmarks.read_text())
    membrane=json.loads(a.membrane.read_text())['by_lag']['1']['arms']
    held=data(a.endpoints);pde=module('frozen_price_check',a.pde_component);pr=pde.reference(a.pricing)
    geom=contract_grid(pde,pr,2048)
    out={}
    for tag,arms in pars.items():
        target,th=tag.split('_');th=int(th);tab={}
        for arm,fit in arms.items():
            m=pm[arm];c=curve(pde,pr,th,m);q=fit['distance_scale'];u=np.array(fit['theta'])
            train=prepare_windows(tr,th,target,m,c)
            train_scores={d:metrics(dict(g,d=q*g['d']),u,False) for d,g in train.items()}
            training={k:float(np.mean([s[k] for s in train_scores.values()])) for k in ('joint_nll','binary_nll','brier')}
            training.update({k:sum(s[k] for s in train_scores.values()) for k in ('events','predicted_events','windows')})
            vv=scored[tag]['arms'][arm]['voltage']['donors'];base=membrane[arm]['values']['conditioned_newton']['held']
            gap=diff([v['conditional_exact'] for v in vv.values()],[base[d] for d in vv])
            all_x=[inputs(p['1'],prepare(geom,m),m) for p in held.values()]
            z=np.concatenate([s['z'] for s in all_x])*q
            L=np.concatenate([s['L'] for s in all_x])*q
            mu=np.concatenate([s['phi']@u for s in all_x]);dist=np.minimum(z,L-z)
            inds=np.unique([z.argmin(),(L-z).argmin(),L.argmin(),abs(mu).argmax(),np.argmax(dist)])
            ma=0.
            for ix in inds:
                m1=numerical_moments(z[ix],L[ix],mu[ix],1)[0]
                m2=survival(z[[ix]],L[[ix]],mu[[ix]],1.,10)[0]
                ma=max(ma,abs(float(m1-m2)))
            assert ma<1e-9
            tab[arm]=dict(train=training,paired_waveform_gap=gap,
                          full_box_direct_quadrature_max_error=ma,checked_extremes=len(inds))
        out[tag]=tab
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
