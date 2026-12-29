"""Recompute arithmetic and file deltas from compact public projections."""
import csv,json
from pathlib import Path
HERE=Path(__file__).resolve().parent


def require(ok):
    if not ok:raise ValueError('projection mismatch')


def table(path):
    with path.open() as f:
        return {p:(h,int(n)) for h,n,p in csv.reader(f,delimiter='\t')}


def review():
    s=json.loads((HERE/'scope.json').read_bytes())
    v=json.loads((HERE/'numbers.json').read_bytes())
    old=table(HERE.parent/'causal_latest_20261229/hcsn_paths.tsv')
    new=table(HERE/'hcsn_paths.tsv')
    require(len(new)==s['hcsn_paths'] and len({z[0] for z in new.values()})==s['hcsn_blobs'])
    require(all('hcsn' in name.lower() for name in new) and sum(z[1] for z in new.values())==s['hcsn_bytes'])
    require(not s['last7']['mismatch'] and len(s['last7']['added'])==27 and len(s['dirs'])==23)
    require(next(x[1] for x in s['dirs'] if x[0]=='codex-rs')=='0a492d6f3207afb37e70f2963dc75603cec70870')
    panel={(r['seed'],r['arm']):r for r in v['memory']}
    require(len(panel)==12 and len(v['compared'])==3)
    for (seed,arm),row in panel.items():
        require(row['targets']==v['bigram']['target_bytes']==173278 and row['nll']>v['bigram']['nll_nats_per_byte'])
        require([p[0] for p in row['post']]==[0,32,128,256])
        for x in row['post']:require(sum(x[3:])==128)
        if arm in ['hybrid_fast_slow','duration_spectrum']:
            require(max(row['post'][-1][1:3])<0)
    for r in v['compared']:
        i=r['seed']
        gap=panel[i,'hybrid_fast_slow']['nll']-panel[i,'fast_baseline']['nll']
        require(gap==r['hybrid_minus_fast_nll'] and gap>.01 and not r['nll_degradation_at_most_point_01']
                and not r['long_lag_mean_benefit_positive'])
    a=v['image']
    mse=a['mse']
    require(mse['hcsn_state']['normal']<mse['mlp']['normal']<mse['mean'] and
            a['class8']['hcsn_state']>a['class8']['mlp'])
    return dict(added=len(new.keys()-old.keys()),removed=len(old.keys()-new.keys()),
        changed=sum(new[k]!=old[k] for k in new.keys()&old.keys()),mapped=len(new),
        image_mse_fraction_reduced=1-mse['hcsn_state']['normal']/mse['mlp']['normal'],
        image_dense_mac_ratio=a['mac']['hcsn_state']/a['mac']['mlp'],
        slower_models_with_both_256_deltas_negative=6,
        book_runs_worse_than_bigram=12,reran_training=False)


if __name__=='__main__':print(json.dumps(review(),indent=2))
