"""Post-hoc Brier comparisons. Resample repositories, not individual windows."""
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
SIZES = ('compact','0.1B','0.5B','1B')


def compare(p,q):
    # Lower is better. Includes constant tails and ties.
    assert p.keys()==q.keys()
    d = np.array([p[k]-q[k] for k in sorted(p)])
    indices = np.random.default_rng(829011).integers(len(d),size=(20000,len(d)))
    means = d[indices].mean(1)
    return dict(n=len(d),effect=float(d.mean()),wins=int((d<0).sum()),losses=int((d>0).sum()),
                worst=float(d.max()),best=float(d.min()),ci95=np.quantile(means,[.025,.975]).tolist())


def run(size):
    folder=ROOT/'results'/size
    original = json.loads((folder/'panel.json').read_text())['by_repo']
    transfer = json.loads((folder/'transfer.json').read_text())['all']['scores']
    def series(name):
        return {r:v[name] for r,v in original.items()}
    data = np.load(folder/'panel.npz',allow_pickle=False)
    y=data['truth']
    original_stats={}
    for name in ('model','persistence','compact','laplace'):
        v=data[name][:,7:]
        original_stats[name]=dict(missed=int(((v>=.5)&(y==0)).sum()),
             false_alarm=int(((v<.5)&(y==1)).sum()))
    return dict(first_panel={k:compare(series('model'),series(k))
                             for k in ('persistence','compact','laplace')},
                counts=original_stats,
                second_panel={k:compare(transfer['assigned']['by'], transfer[k]['by'])
                              for k in ('parent','compact_assigned','prior','persistence','laplace')})


if __name__=='__main__':
    print(json.dumps({s:run(s) for s in SIZES},indent=2,allow_nan=False))
