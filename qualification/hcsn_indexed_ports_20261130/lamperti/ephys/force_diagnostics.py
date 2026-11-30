"""Descriptive interior-domain and fixed-variance readouts; primary criteria remain in PROTOCOL."""
import argparse
import gzip
import json
from pathlib import Path
import numpy as np
from force_fit import arrays,scores


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--directory',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    root=args.directory
    manifest=json.loads((root/'waveform_manifest.json').read_text())
    models=json.loads((root/'fitted.json').read_text())
    with gzip.open(root/'sufficient_statistics.json.gz','rt') as f:stats=dict(json.load(f))
    ans={}
    for lag in [1,2,5]:
        bucket={}
        for scope in ['all','interior_5mV_buffer']:
            donors={}
            for d in manifest['records']:
                if not d['selected'] or d['role']!='held':continue
                raw=np.array(stats[d['specimen']][str(lag)])
                x=.25+(raw[:,0]+.5)*.025
                if scope!='all':raw=raw[(x>=.5)&(x<=2.)]
                g=arrays(raw)
                a={kind:scores(g,lag,m)['nll'] for kind,m in models[str(lag)].items()}
                donors[str(d['donor'])]=dict(n=int(raw[:,3].sum()),
                   restriction_vs_free=a['constrained']-a['independent'],
                   prescribed_common_v=a['shared_v_constrained']-a['independent'])
            boot=np.random.default_rng(813069).integers(0,len(donors),size=(4000,len(donors)))
            summary={}
            for key in ['restriction_vs_free','prescribed_common_v']:
                vals=np.array([v[key] for v in donors.values()])
                summary[key]=dict(mean=float(vals.mean()),ci95=np.quantile(vals[boot].mean(1),[.025,.975]).tolist())
            bucket[scope]=dict(by_donor=donors,summary=summary,n=sum(d['n'] for d in donors.values()))
        ans[str(lag)]=bucket
    args.output.write_text(json.dumps(ans,allow_nan=False,separators=(',',':'))+'\n')
    print([(h,x['interior_5mV_buffer']['summary'],x['interior_5mV_buffer']['n']) for h,x in ans.items()])


if __name__=='__main__':
    main()
