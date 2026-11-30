"""Equal-dimension hazard contrast, fixed to the four financial drift controls."""
import argparse
import json
from pathlib import Path
import numpy as np
from landmark_fit import cell,metrics,pooled,optimize


def main():
    ap=argparse.ArgumentParser()
    for k in ['train','held','scores','output']:ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args()
    raw=[json.loads(p.read_text()) for p in (a.train,a.held)]
    base=json.loads(a.scores.read_text());out={}
    for th in ('40','45'):
        groups=[]
        for group in raw:
            gg={d:cell(v['rows'][th],int(th),None,None,True) for d,v in group.items() if v['rows'][th]}
            for d in gg.values():d['design']=d['design'][:,:4]
            groups.append(gg)
        tr=pooled(groups[0])
        start=np.zeros(4);start[0]=np.log((tr['weights']@tr['event'])/(tr['weights']@tr['t']))
        fit=optimize(tr,start,True)
        obs={d:metrics(g,np.array(fit['theta']),True) for d,g in groups[1].items()}
        full=base[th]['by_arm']['full']['event_newton']
        draws=np.random.default_rng(813087).integers(0,len(obs),(4000,len(obs)))
        diff={}
        for key in ['joint_nll','binary_nll','brier']:
            v=np.array([full[d][key]-q[key] for d,q in obs.items()])
            diff[key]=dict(full_minus_glm4=float(v.mean()),ci95=np.quantile(v[draws].mean(1),[.025,.975]).tolist(),
                           glm4_macro=float(np.mean([r[key] for r in obs.values()])))
        out[th]=dict(model=fit,held=obs,summary=diff,predicted=sum(q['predicted_events'] for q in obs.values()))
        print(th,diff,out[th]['predicted'],flush=True)
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
