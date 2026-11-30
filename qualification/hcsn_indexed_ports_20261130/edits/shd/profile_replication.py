"""Run one exact-gradient official comparison or grouped held-speaker folds; all predictions are retained."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
from forward_sensitivity import gradient,subject_panel
from profile_control import run
from tangent_followup import reverse_gradient
from tangent import features,fit_head


def official(root,bank,out):
    torch.set_num_threads(1);report={}
    for arm,methods in [('prices',('forward','reverse')),('moments',('reverse','forward'))]:
        x,_,y,_,_,_,table,obs,mix=subject_panel(root,bank,arm,None)
        rng=np.random.default_rng(81306);xs=x[:64];ys=y[:64];p=mix+rng.normal(0,.01,mix.shape)
        f=features(xs,p,table,obs);mu=f.mean(0);sd=np.maximum(f.std(0),1e-5);w,b=fit_head(f,ys,mu,sd)
        gf=gradient(xs,ys,p,table,obs,mu,sd,w,b,f);gr=reverse_gradient(xs,ys,p,table,obs,mu,sd,w,b)
        diff=np.linalg.norm(gf-gr)/np.linalg.norm(gr)
        assert diff<1e-9
        for m in methods:run(root,bank,arm,m,None,out)
        key='tprof_'+arm+'_';F=json.loads((out/(key+'forward_official.json')).read_text());R=json.loads((out/(key+'reverse_official.json')).read_text())
        pf=np.load(out/(key+'forward_official_pred.npz'));pr=np.load(out/(key+'reverse_official_pred.npz'))
        changes={k:int(np.count_nonzero(pf[k]!=pr[k])) for k in pf}
        report[arm]={'gradient_relative_l2':float(diff),'gradient_max_abs':float(np.max(abs(gf-gr))),
            'individual_held_decision_changes':changes,'modes':{m:{'rows':d['rows'],'per_cycle_gradient_seconds':[v['gradient_seconds'] for v in d['history']]} for m,d in [('forward',F),('reverse',R)]}}
    (out/'official_profile_summary.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('bank',type=Path);p.add_argument('out',type=Path)
    p.add_argument('speakers',nargs='*',type=int);q=p.parse_args();q.out.mkdir(exist_ok=True)
    if not q.speakers:official(q.root,q.bank,q.out)
    else:
        for s in q.speakers:
            for a in ('prices','moments'):run(q.root,q.bank,a,'forward',s,q.out)
