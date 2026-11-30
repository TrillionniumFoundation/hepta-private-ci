"""Re-score all fitted drift/scale pairs using the full two-wall reflection formula."""
import argparse
import json
from pathlib import Path
import numpy as np
from endpoint_likelihood import contract_grid,prepare,survival,bridge
from conditional_newton import data,inputs,combined
from joint_pareto import moments
from full_price_force import module


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','train','held','fits','output']:
        ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args()
    m=json.loads(a.prices.read_text())['1']['arms']['full'];pde=module('pareto_check_price',a.pde_component)
    geometry=prepare(contract_grid(pde,pde.reference(a.pricing),2048),m)
    fits=json.loads(a.fits.read_text())['rows'];out={}
    for name,source in [('train',a.train),('held',a.held)]:
        raw=combined({d:inputs(p['1'],geometry,m) for d,p in data(source).items()},1)
        vals=[];box=np.inf;max_mu=0.
        for scale,params in fits.items():
            q=float(scale);z=q*raw['z'];L=q*raw['L']
            box=min(box,float(L.min()))
            for ray,p in params.items():
                mu=raw['phi']@np.array(p['theta'])
                max_mu=max(max_mu,float(abs(mu).max()))
                S,_,_=moments(z,L,mu)
                exact=survival(z,L,mu,1.,3)
                vals.append(float(np.max(abs(np.log(S)-np.log(exact)))))
        out[name]=dict(candidates=len(vals),max_individual_log_normalizer_error=max(vals),
                       minimum_box=box,max_abs_mu=max_mu,record_count=len(raw['z']))
        assert max(vals)<1e-8
    a.output.write_text(json.dumps(out,separators=(',',':'))+'\n')


if __name__=='__main__':main()
