"""Test a globally contractive recurrent encoder and the lock-in counterexample."""
import run
import numpy as np
from scipy.optimize import brentq
from encoder import checks
from hx_table import lookup, inspect
import json
import csv

RADIUS = .04


def project_columns(p, radius=RADIUS):
    """Euclidean projection of each column onto an l1 ball."""
    u = np.abs(p)
    s = np.sort(u, axis=0)[::-1]
    offset = (np.cumsum(s,axis=0,dtype=np.float64) - radius) / np.arange(1,p.shape[0]+1)[:,None]
    t = np.maximum(offset.max(axis=0), 0.)
    p[...] = np.sign(p) * np.maximum(0.,u-t)


def constrain(model):
    for i in ('0','1'):
        project_columns(model.p['recur'+i], RADIUS - 1e-7)


def lock():
    def balance(x):
        a,b,_,_ = lookup(np.array(x), 'first_passage')
        return .90 + .12/.55*a - .24/.20*b - x
    roots = []
    for lo, hi in [(-.4,0.), (0.,.90), (.90,1.5)]:
        x = brentq(balance,lo,hi)
        a,b,da,db = lookup(np.array(x), 'first_passage')
        jac = np.array([[.45+.12*da, -.12*da], [.24*db,.80-.24*db]])
        roots.append(dict(margin=x, spectral_radius=float(np.max(np.abs(np.linalg.eigvals(jac))))))
    return roots


def bound():
    stats = inspect('first_passage')
    a,b = stats['max_abs_dA'],stats['max_abs_dB']
    h = a+b+.25
    return max(.45+.24*a+2*RADIUS*h,.8+.08*b)


if __name__ == '__main__':
    report = dict(roots=lock(),cell_bound=bound(),radius=RADIUS,
                  max_abs_error_float64=checks(('hx_contract',)))
    assert report['cell_bound'] < 1.
    print(report,flush=True)
    rows = []
    for seed in run.SEEDS:
        row = run.trial(seed,'hx_contract',constraint=constrain)
        assert row['max_column_l1'] <= RADIUS
        print(seed,row['clean_acc'],row['noise_acc'],row['missing_acc'],flush=True)
        rows.append(row)
    with (run.ROOT/'contract.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (run.ROOT/'contract.json').write_text(json.dumps(report,indent=2)+'\n')
