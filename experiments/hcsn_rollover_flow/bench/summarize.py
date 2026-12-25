"""Recompute model and paired differences from checked-in seed-level files."""
from pathlib import Path
import csv
import numpy as np

ROOT = Path(__file__).resolve().parent
FILES = ('trials.csv','finite.csv','contract.csv','delay.csv')
METRICS = ('clean_acc','noise_acc','missing_acc','clean_ce','fit_s','inference_ms_per_batch')


def load():
    runs = {}
    for fname in FILES:
        with (ROOT/fname).open() as f:
            for row in csv.DictReader(f):
                key = (row['mode'],int(row['seed']))
                assert key not in runs
                runs[key] = row
    modes = sorted({mode for mode,seed in runs})
    seeds = sorted({seed for mode,seed in runs})
    assert len(modes) == 17 and len(seeds) == 5
    out = {}
    for mode in modes:
        arr = np.array([[float(runs[mode,seed][key]) for key in METRICS] for seed in seeds])
        assert np.all(np.isfinite(arr))
        out[mode] = arr
    return out


if __name__ == '__main__':
    runs = load()
    with (ROOT/'summary.csv').open('w',newline='') as f:
        w = csv.writer(f)
        w.writerow(['mode']+[k+'_'+agg for k in METRICS for agg in ('mean','sd')])
        for key, arr in runs.items():
            stats = np.stack((arr.mean(0),arr.std(0,ddof=1)),axis=1)
            w.writerow([key] + list(stats.flatten()))
            print(key, ' '.join(f'{a*100:.2f} ± {s*100:.2f}' for a,s in stats[:3]),
                  ' '.join(f'{a:.3f}' for a,s in stats[3:]))
    with (ROOT/'deltas.csv').open('w',newline='') as f:
        w = csv.writer(f)
        w.writerow(['candidate','reference','metric','mean_difference_pp','sample_sd_pp',
                    'min_difference_pp','max_difference_pp','wins','ties','losses'])
        for key in ('hcsn','hx_raw','hx_safe','hx_contract','hx_loss','delay_hx'):
            for reference in runs:
                if key == reference:
                    continue
                d = (runs[key] - runs[reference])*100
                for i,col in enumerate(METRICS[:3]):
                    x = d[:,i]
                    w.writerow([key, reference, col,x.mean(),x.std(ddof=1),x.min(),x.max(),
                                sum(x>0),sum(x==0),sum(x<0)])
