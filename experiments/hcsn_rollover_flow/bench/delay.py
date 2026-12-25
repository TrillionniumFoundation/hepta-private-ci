"""Move U to a one-step delayed input projection to preserve contraction."""
import run
from encoder import checks
import numpy as np
import csv
import json

MODES = ('delay_hx','delay_fixed','delay_no_run','delay_tanh')

if __name__ == '__main__':
    report = dict(max_abs_error_float64=checks(MODES), modes=MODES)
    print(report,flush=True)
    (run.ROOT/'delay.json').write_text(json.dumps(report,indent=2)+'\n')
    rows = []
    for seed in run.SEEDS:
        for mode in np.random.default_rng(seed).permutation(MODES):
            row = run.trial(seed,str(mode))
            print(seed, mode, round(row['fit_s'],3), round(row['clean_acc'],4),
                  round(row['noise_acc'],4), round(row['missing_acc'],4), flush=True)
            rows.append(row)
    with (run.ROOT/'delay.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
