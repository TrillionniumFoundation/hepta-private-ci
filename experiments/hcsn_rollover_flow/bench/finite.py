"""Follow-up on the same digit splits using the finite-maturity HX table."""
import run
import csv
import json
import numpy as np
from hx_table import inspect
from encoder import checks

MODES = ('hx_raw', 'hx_fixed', 'hx_safe', 'hx_no_run', 'hx_loss')

if __name__ == '__main__':
    protocol = {risk: inspect(risk) for risk in ('first_passage','shortfall')}
    protocol['max_abs_error_float64'] = checks(MODES)
    print(protocol, flush=True)
    (run.ROOT/'finite.json').write_text(json.dumps(protocol,indent=2)+'\n')
    rows = []
    for seed in run.SEEDS:
        for mode in np.random.default_rng(seed).permutation(MODES):
            row = run.trial(seed,str(mode))
            print(seed, mode, round(row['fit_s'],3), round(row['clean_acc'],4),
                  round(row['noise_acc'],4), round(row['missing_acc'],4), flush=True)
            rows.append(row)
    with (run.ROOT/'finite.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
