"""Paired sequence-encoder study. Run from any directory with python bench/run.py."""
import os
for variable in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[variable] = '1'

import argparse
import csv
import json
import platform
import time
from pathlib import Path
import numpy as np
import sklearn
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from encoder import Encoder, checks

ROOT = Path(__file__).resolve().parent
SEEDS = (13, 29, 47, 71, 101)
MODES = ('lif', 'tanh', 'transformer', 'hcsn', 'fixed', 'no_run', 'no_margin')
EPOCHS, BS, RATE = 32, 64, .005


def digits(seed):
    raw, y = load_digits(return_X_y=True)
    x = raw.astype('f').reshape(-1, 8, 8) / 16
    tr, te = train_test_split(np.arange(len(y)), test_size=.2, stratify=y, random_state=seed)
    rng = np.random.default_rng(seed + 10_000)
    clean = x[te]
    noise = np.clip(clean + rng.normal(0, .20, size=clean.shape).astype('f'), 0, 1)
    missing = clean.copy()
    missing[np.arange(len(te)), rng.integers(8,size=len(te))] = 0.
    return (2*x[tr]-.6, y[tr]), {'clean':2*clean-.6, 'noise':2*noise-.6, 'missing':2*missing-.6}, y[te]


def fit(model, x, y, seed, constraint=None):
    moments = {k: (np.zeros_like(p), np.zeros_like(p)) for k,p in model.p.items()}
    rng = np.random.default_rng(100 * seed)
    step = 0
    start = time.perf_counter()
    if constraint:
        constraint(model)
    for epoch in range(EPOCHS):
        order = rng.permutation(len(y))
        # Cosine decay with 10% floor, identical for all models.
        rate = RATE * (.55 + .45 * np.cos(np.pi * epoch / EPOCHS))
        for i in range(0, len(order), BS):
            step += 1
            ids = order[i:i+BS]
            model.loss(x[ids],y[ids],training=True)
            norm = np.sqrt(sum((g*g).sum() for g in model.g.values()))
            scale = 1. / max(1., norm/5.)
            for k, p in model.p.items():
                g = model.g[k] * scale
                m, v = moments[k]
                m *= .9
                m += .1 * g
                v *= .999
                v += .001 * g * g
                p -= rate * (m/(1-.9**step)) / (np.sqrt(v/(1-.999**step)) + 1e-8)
            if constraint:
                constraint(model)
    return time.perf_counter() - start


def score(model, test, labels):
    row = {}
    for key, x in test.items():
        loss, logits = model.loss(x,labels)
        assert np.isfinite(loss)
        row[key + '_acc'] = float(np.mean(logits.argmax(axis=-1) == labels))
        row[key + '_ce'] = loss
    x = test['clean'][:BS]
    model.forward(x)
    t = []
    for _ in range(30):
        start = time.perf_counter()
        model.forward(x)
        t.append(time.perf_counter() - start)
    row['inference_ms_per_batch'] = np.median(t) * 1000
    return row


def trial(seed, mode, constraint=None):
    train, test, labels = digits(seed)
    model = Encoder(mode,seed)
    sec = fit(model,*train,seed,constraint)
    row = dict(seed=seed,mode=mode,n_train=len(train[1]),n_test=len(labels),
               parameters=sum(p.size for p in model.p.values()),fit_s=sec)
    row.update(score(model,test,labels))
    if constraint:
        row['max_column_l1'] = max(float(np.abs(model.p['recur'+i].astype('d')).sum(axis=0).max()) for i in ('0','1'))
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--quick', action='store_true')
    args = parser.parse_args()
    metadata = dict(numpy=np.__version__,sklearn=sklearn.__version__,python=platform.python_version(),
                    machine=platform.machine(),n_threads=1,epochs=EPOCHS,batch=BS,rate=RATE,
                    max_abs_error_float64=checks(),seeds=SEEDS,modes=MODES)
    print(metadata,flush=True)
    if not args.quick:
        (ROOT/'protocol.json').write_text(json.dumps(metadata,indent=2)+'\n')
    rows = []
    for seed in SEEDS[:1] if args.quick else SEEDS:
        for mode in np.random.default_rng(seed).permutation(MODES):
            row = trial(seed,str(mode))
            print(seed,mode,row['parameters'],round(row['fit_s'],3),round(row['clean_acc'],4),
                  round(row['noise_acc'],4),round(row['missing_acc'],4),flush=True)
            rows.append(row)
    if not args.quick:
        with (ROOT/'trials.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == '__main__':
    main()
