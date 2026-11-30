"""Leave one training donor out and reselect every admissible positive variance face."""
import argparse
import gzip
import itertools
import json
import math
from pathlib import Path

import numpy as np
from force_fit import arrays,stack
from full_price_force import attach,basis,module,optimize,score_price,select


def read(root,prefix,role=None):
    name='price_waveform_manifest.json' if prefix else 'waveform_manifest.json'
    archive='price_statistics.json.gz' if prefix else 'sufficient_statistics.json.gz'
    manifest=json.loads((root/name).read_text())
    with gzip.open(root/archive,'rt') as f:stats=dict(json.load(f))
    return {str(r['donor']):stats[r['specimen']] for r in manifest['records']
            if r['selected'] and (role is None or r['role']==role)}


def main():
    ap=argparse.ArgumentParser()
    for name in ['root','pricing','pde-component','output']:ap.add_argument('--'+name,type=Path,required=True)
    arg=ap.parse_args();root=arg.root
    pde=module('delete1_finance',arg.pde_component)
    tab=basis(pde,pde.reference(arg.pricing))
    train=read(root,False,'train');held=read(root,True)
    baseline=json.loads((root/'price_scores.json').read_text())
    faces=[list(i) for n in [1,2,3] for i in itertools.combinations(range(3),n)]
    out={}
    for h in [1,2,5]:
        g={d:arrays(v[str(h)]) for d,v in train.items()}
        evaluation={d:attach(arrays(v[str(h)]),tab) for d,v in held.items()}
        runs={}
        for removed in g:
            t=attach(stack([a for d,a in g.items() if d!=removed]),tab)
            best=[optimize(t,h,f,False,tab) for f in faces]
            arms={k:select(best,allow) for k,allow in [('full',{0,1,2}),('drop_E',{0,2}),('drop_P',{0,1})]}
            scored={k:np.array([score_price(a,h,m)['nll'] for a in evaluation.values()])
                    for k,m in arms.items()}
            runs[removed]=dict(full=arms['full'],drop_E=arms['drop_E'],drop_P=arms['drop_P'],
                              mean_full_minus={k:float(np.mean(scored['full']-scored[k]))
                                               for k in ['drop_E','drop_P']})
        wt=np.array([z['full']['weights_constant_E_P'] for z in runs.values()])
        summary=dict(
            positive_in_12=(wt>0).sum(0).tolist(),both_positive=int(((wt[:,1]>0)&(wt[:,2]>0)).sum()),
            weight_min=wt.min(0).tolist(),weight_median=np.median(wt,axis=0).tolist(),
            weight_max=wt.max(0).tolist())
        for key in ['drop_E','drop_P']:
            values={d:r['mean_full_minus'][key] for d,r in runs.items()}
            initial=baseline[str(h)]['paired'][key]['mean']
            obs=np.array([v['full']['nll']-v[key]['nll'] for v in baseline[str(h)]['by_donor'].values()])
            summary[key]=dict(min=min(values.values()),max=max(values.values()),median=float(np.median(list(values.values()))),
                              largest_shift_excluded_donor=max(values,key=lambda d:abs(values[d]-initial)),
                              pilot_donor_sd=float(obs.std(ddof=1)),hypothetical_n_halfwidth_001=math.ceil((1.96*obs.std(ddof=1)/.01)**2))
        out[str(h)]=dict(summary=summary,by_excluded_training_donor=runs)
        print(h,summary,flush=True)
    arg.output.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':main()
