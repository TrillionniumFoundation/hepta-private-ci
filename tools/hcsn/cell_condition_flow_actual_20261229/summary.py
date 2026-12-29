"""Post-run summary for the independently verified conditional service replay."""
import json
from pathlib import Path
import sys
from math import fsum

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'cell_condition_flow_20261229'))
import review

ck = review.independent
require = ck.require
RAW = '9767cc745312c9ebfdd50009a84a9a82fdb46f05c38eda30130e86569cbc597a'
FREEZE = '352239e0865a49b45e31697490bbf2e6310606727ecc9a80ca908d8b7a402d2f'
METHODS = ck.METHODS+('raw','refined')
TIE = 3e-11


def comparison(baseline,candidate):
    delta = [x-y for x,y in zip(baseline,candidate,strict=True)]
    return dict(rows=len(delta),mean_loss_change=fsum(delta)/len(delta),
                better=sum(x < -TIE for x in delta),worse=sum(x > TIE for x in delta),
                tied=sum(abs(x)<=TIE for x in delta),worst_loss_change=max(delta))


def aligned(x,name):
    if name=='cold':
        return list(x[24:60])*4
    stride = 61 if name in ('raw','late_only') else 37
    return [x[s*stride+stride-37+i] for s in range(4) for i in range(36)]


def gap(p,g):
    support = max(max(g[0]),fsum(max(0,max(row)) for row in g[1:]))
    dot = fsum(x*y for x,y in zip(ck.flat(p),ck.flat(g),strict=True))
    return support-dot


def run(receipt,*roots):
    raw = ck.read(receipt,RAW)
    d = ck.inputs(*roots)
    result = json.loads(raw)
    transport = ck.doc(review.build.DOC/'TRANSPORT.json')
    r,z = review.unpack(result,transport['zip_sha256'])
    require(r['input_freeze']==FREEZE and transport['freeze_sha256']==FREEZE,'identity')
    metrics = review.verify(r,z,d)
    continuous = {}
    for name,contexts,policies in review.assignments(d):
        if name not in METHODS:
            continue
        g = [gap(q,grad) for q,grad in zip(policies,z[name+'_gradient'],strict=True)]
        losses = aligned(g,name)
        continuous[name] = dict(count=len(g),largest_direct_gap=max(g),development_maximum=max(losses),
                                development_gap_above_005_per_seed=[sum(x>.005 for x in losses[36*s:36*s+36])
                                                                      for s in range(4)])
    paired = {}
    for suffix in ('','_12','_24'):
        values = {k:aligned(z[k+suffix+'_value'],k+suffix) for k in METHODS}
        require(all(len(a)==144 for a in values.values()),'development axes')
        group = dict(physical_value_mean={k:fsum(a)/144 for k,a in values.items()},
                     against_old_refined={k:comparison(values['refined'],a) for k,a in values.items()},
                     against_old_raw={k:comparison(values['raw'],a) for k,a in values.items()})
        if suffix:
            h = (12,24).index(int(suffix[1:]))
            opt = [row[h] for row in d['scores']['oracle_value'][:36]]*4
            group['mean_regret_against_saved_dp'] = {k:comparison(opt,a)['mean_loss_change'] for k,a in values.items()}
        paired[suffix[1:] or 'continuous'] = group
    return dict(schema='hepta.conditional-physical.post-review.v1',
                freeze_commit='3be4820098e370c120bd3a191939c70703c56714',
                receipt_sha256=RAW, input_freeze_sha256=FREEZE, arrays_sha256=r['sha256'],
                physical_run={k:r[k] for k in ('torch','python','scipy','numpy','limit_as','cpu_threads',
                    'rss_kib','setup_seconds','science_seconds','training_steps','updates','cuda_initialized')},
                wrapper=result['run'],saved_arrays=r['arrays'],
                review_summary={k:v for k,v in metrics.items() if k not in ('known_directions','group_max_abs_error')},
                max_actual_autograd_fd_difference=max(t['actual_fd'] for t in metrics['known_directions'].values()),
                continuous=continuous,paired_144_development=paired,paired_tolerance=TIE,
                unique_contexts=61,previously_observed_development_contexts=36,independent_new_contexts=0)


if __name__=='__main__':
    require(len(sys.argv)==5,'summary.py RECEIPT COMPARISON_ROOT ORIGINAL_ROOT PHYSICAL_ROOT')
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
