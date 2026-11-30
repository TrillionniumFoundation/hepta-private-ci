"""Compare equal-access causal voltage history in physical and factorized first-hit models."""
import argparse
import json
import multiprocessing as mp
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from coarsened_fit import ARMS,observation,chart,pooled,fit_base,score_base
from two_mode import STARTS,EM,scoring,weighted_fit
from full_price_force import module
from conditional_newton import diff

STATE={}


def hist_obs(rows,m,geom,use):
    raw=np.asarray(rows,float);assert raw.shape[1]==9
    g=observation(raw[:,:7],m,geom)
    if use:
        g['design']=np.c_[g['design'],raw[:,7:]]
        g['design6']=np.c_[g['design6'],raw[:,7:]]
        sign=np.where(g['event'],1.,-1.)
        g['Q']=np.c_[g['Q'],(sign*g['t'])[:,None]*raw[:,7:]]
    return g


def worker(arm):
    g,q0=STATE[arm]
    rr=[EM(g,g['design6'],q0,init) for init in STARTS]
    return arm,dict(best=int(np.argmin([v['penalized_nll'] for v in rr])),starts=rr,single=q0.tolist())


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','data','single','modes','output']:
        ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--original-data',type=Path);ap.add_argument('--frozen',type=Path);ap.add_argument('--workers',type=int,default=4)
    a=ap.parse_args();read=lambda f:json.loads(f.read_text())
    data=read(a.data);single=read(a.single)['fits'];modes=read(a.modes)['trained'];prices=read(a.prices)['1']['arms']
    pde=module('causal_history_complete_prices',a.pde_component);contract=pde.reference(a.pricing);orig=read(a.original_data) if a.original_data else None
    cap=max(max(max(row[0],row[5]) for row in s['rows']) for s in data.values())
    regen=0.
    if orig:
        assert set(orig)==set(data)
        for donor,s in data.items():
            assert s['nwb_sha256']==orig[donor]['nwb_sha256']
            diff0=float(np.max(abs(np.asarray(s['rows'])[:,:7]-np.asarray(orig[donor]['rows']))))
            regen=max(regen,diff0)
        assert regen==0.
    panels={'rich':{},'base':{}}
    for arm in ARMS:
        m=prices.get(arm);geom=chart(pde,contract,m,cap) if m else None
        for label in ['rich','base']:
            panels[label][arm]={d:hist_obs(v['rows'],m,geom,label=='rich') for d,v in data.items()}
        g=pooled(panels['rich'][arm])
        if not a.frozen:
            q,_=weighted_fit(g,g['weights'],(0.,np.inf));STATE[arm]=(g,q)
    if a.frozen:fitted=read(a.frozen)['fits']
    else:
        with ProcessPoolExecutor(a.workers,mp_context=mp.get_context('fork')) as pool:fitted=dict(pool.map(worker,ARMS))
        fitted['factorized']=fit_base(pooled(panels['rich']['full']))
    scores={}
    for label,armset in panels.items():
        for arm,dd in armset.items():
            fit=fitted[arm] if label=='rich' else modes[arm+'_causal']
            model=fit['starts'][fit['best']]
            scores[arm+'_'+label]={d:scoring(model,v) for d,v in dd.items()}
        fac=fitted['factorized'] if label=='rich' else single['factorized']
        scores['factorized_'+label]={d:score_base(fac,v) for d,v in armset['full'].items()}
    macro={};gap={};full=scores['full_rich']
    for arm,d in scores.items():
        macro[arm]={k:float(np.mean([x[k] for x in d.values()])) for k in ('unified','time','binary','alive_endpoint')}
        macro[arm].update({k:sum(x[k] for x in d.values()) for k in ('hits','windows','predicted')})
        gap[arm]={k:diff([r[k] for r in full.values()],[d[key][k] for key in full]) for k in ('unified','time','binary','alive_endpoint')}
    a.output.write_text(json.dumps(dict(fits=fitted,by_donor=scores,summary=macro,full_rich_minus=gap,
                                     verified_original_rows=orig is not None,original_columns_max_error=regen if orig else None),
                                  separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
