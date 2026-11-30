"""Compare paired time/quality across original source windows and registered checkpoints."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def summarize(raw):
    data=json.loads(raw)
    names=['prices','moments','static','attention']
    seeds=[1801,1807,1811]
    arms=data['arms']
    rng=np.random.default_rng(81306)
    block_ids=rng.integers(0,64,size=(15000,64))
    summaries={}
    for kind in names:
        subset=[arms[f'{kind}-{seed}'] for seed in seeds]
        values=np.array([v['test']['per_window'] for v in subset])
        prices=np.array([arms[f'prices-{seed}']['test']['per_window'] for seed in seeds])
        # Identical input orders and held-out windows are required to pair each arm.
        for seed,v in zip(seeds,subset):
            assert v['train_index_sha256']==arms[f'prices-{seed}']['train_index_sha256']
            assert v['max_reload_difference']<1.e-5
        blocks=(prices-values).mean(0).reshape(64,8).mean(1)
        intervals=np.quantile(blocks[block_ids].mean(1),[.025,.975]).tolist()
        summary={'parameters':subset[0]['parameters'],'test_bpb':float(values.mean()),
                 'seed_test_bpb':[v['test']['bpb'] for v in subset],
                 'mean_fit_s':float(np.mean([v['fit_seconds'] for v in subset])),
                 'price_minus_this_bpb':float((prices-values).mean()),'paired_block_interval':intervals,
                 'mean_recovery_s':float(np.mean([v['reload_seconds'] for v in subset])),
                 'evaluated_targets':values.shape[1]*16}
        summary['first_observed_validation_fit_seconds']={}
        for threshold in [4.25,4.,3.85,3.7,3.6]:
            got=[next((c['fit_seconds'] for c in v['checks'] if c['validation_bpb']<=threshold),None) for v in subset]
            summary['first_observed_validation_fit_seconds'][str(threshold)]={'by_seed':got,'reached':sum(v is not None for v in got),
                'mean_all':float(np.mean(got)) if None not in got else None}
        summaries[kind]=summary
    return dict(device=data['device'],accelerator=data['gpu'],torch=data['torch'],
                sha256=hashlib.sha256(raw).hexdigest(),weight_bundle_sha256=data['weight_bundle_sha256'],
                summaries=summaries)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cpu',type=Path);p.add_argument('rocm',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();result={source:summarize(path.read_bytes()) for source,path in [('cpu',a.cpu),('rocm',a.rocm)]}
    a.out.write_text(json.dumps(result,indent=2)+'\n')
