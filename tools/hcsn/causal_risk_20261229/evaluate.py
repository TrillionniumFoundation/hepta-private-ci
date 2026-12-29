"""Offline CPU-only replay of fixed failure filters. No outside actions."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'causal_stem_20261229'
sys.path.insert(0, str(BASE))
from native import Native
from stem import Stem, check
from policy import controls, native_filter, oracle

RATIOS = (1, 5, 20)
FROZEN = 'e65f4993c7b124ff8d1b8554d63d9e2aeeb65241a140d21b5cd787c2ae380273'


def check_inputs():
    manifest = (HERE / 'FREEZE.sha256').read_bytes()
    check(sha256(manifest).hexdigest() == FROZEN, 'freeze record differs')
    for line in manifest.decode().splitlines():
        digest, filename = line.split('  ', 1)
        check(sha256((HERE/filename).read_bytes()).hexdigest() == digest,
              'frozen file mismatch: ' + filename)


def source():
    raw = (HERE/'public_panel.json').read_bytes()
    check(sha256(raw).hexdigest() == 'd211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771', 'panel changed')
    rows = json.loads(raw)
    old = {name: json.loads((BASE/(name+'.json')).read_bytes()) for name in ('panel','reserve')}
    ids = {name:{e[1] for r in panel for e in r['events']} for name,panel in old.items()}
    previous = sum(old.values(),[])
    old_repos = {x['repo'] for x in previous}
    old_flows = {(x['repo'],x['workflow']) for x in previous}
    occurrences = Counter(i for row in rows for i in row['run_ids'])
    included, dropped = [], []
    for row in rows:
        runs, labels, stamps = row['run_ids'], row['y'], row['t']
        check(len(runs) == len(labels) == len(stamps) and set(labels) <= {0,1}
              and all(a<b for a,b in zip(stamps,stamps[1:])), 'invalid timeline')
        overlaps = {name: sorted(stream.intersection(runs)) for name,stream in ids.items()}
        dup = [i for i in runs if occurrences[i] > 1]
        if any(overlaps.values()) or dup or len(runs) < 9:
            dropped.append(dict(repo=row['repo'], workflow=row['workflow'], n=len(runs),
                                duplicate=dup, overlap=overlaps))
        else:
            included.append(row)
    check(bool(included), 'empty qualifying history')
    kept_ids = {i for r in included for i in r['run_ids']}
    repos = {r['repo'] for r in included}
    flows = {(r['repo'],r['workflow']) for r in included}
    check(len(flows)==len(included) and kept_ids.isdisjoint(set.union(*ids.values())), 'residual overlap')
    report = dict(raw_sha256=sha256(raw).hexdigest(), raw_flows=len(rows), raw_runs=len(occurrences),
                  previous_ids={k:len(v) for k,v in ids.items()},
                  raw_overlap={name:len(set(occurrences)&v) for name,v in ids.items()},
                  dropped=dropped, kept_runs=len(kept_ids), kept_repos=sorted(repos),
                  kept_flows=len(flows), common_repos=sorted(repos & old_repos),
                  common_flows=sorted(flows & old_flows),
                  common_ids=sorted(kept_ids & set.union(*ids.values())))
    return included, report


def dense(obs, valid, op):
    root = BASE/'results/0.1B'
    first, second = [Stem.load(root/p) for p in ('weights.npz','ci_prior.npz')]
    check(first.preset == second.preset == '0.1B' and first.gain == second.gain
          and np.array_equal(first.book, second.book)
          and np.flatnonzero(np.any(first.head != second.head, axis=1)).tolist()==[8],
          'incompatible pair')
    x = np.zeros((*obs.shape,32),np.float32)
    x[:,:,0] = np.where(valid, 1-2*obs, 0)
    h, _ = first.run(x, native=op)
    a, b = [1.-s.predict(h)[:,:,2,0].astype(float) for s in (first,second)]
    return dict(dense=a, dense_prior=b), float(abs(b[valid]-(.75*a[valid]+.025)).max())


def differences(delta):
    # Exact two-sided sign statistic on non-tie repositories.
    win, lose = int(np.sum(delta < -1e-10)), int(np.sum(delta > 1e-10))
    n = win+lose
    tails = sum(math.comb(n,i) for i in range(min(win,lose)+1))
    loo = (delta.sum()-delta)/(len(delta)-1) if len(delta)>1 else None
    return dict(mean=float(delta.mean()), wins=win, losses=lose, ties=len(delta)-n,
                sign_p=min(1.,2*tails/(2**n)),
                leave_one_out=None if loo is None else [float(loo.min()),float(loo.max())])


def scores(rows, observed, pred, selected):
    valid = np.array([r['repo'] in selected for r in rows])
    repos = sorted(set(selected))
    repo_index = np.array([r['repo'] for r in rows])
    lengths = np.array([len(r['y'])-8 for r in rows])
    mask = (np.arange(observed.shape[1])[None,:] < lengths[:,None]) & valid[:,None]
    labels = observed[mask].astype(bool)
    n, fails = len(labels), int(labels.sum())
    def average(metric):
        per_flow = np.where(mask, metric, 0).sum(axis=1)/lengths
        return np.array([per_flow[repo_index == repo].mean() for repo in repos])
    raw, table = {}, {}
    choices = {**pred, 'always_alarm':np.ones_like(observed), 'never_alarm':np.zeros_like(observed)}
    for name, values in choices.items():
        check(values.shape==observed.shape and np.isfinite(values[mask]).all(), 'invalid forecast')
        risk = np.clip(values, 0, 1)
        err = (risk-observed)**2
        raw[name] = {'brier':average(err)}
        row = dict(brier=float(raw[name]['brier'].mean()), pooled_brier=float(err[mask].mean()),
                   outside=int(np.count_nonzero(values[mask]!=risk[mask])), costs={})
        for ratio in RATIOS:
            alarm = (ratio+1)*risk >= 1
            fp = alarm & (observed==0)
            fn = ~alarm & (observed==1)
            cost = fp+ratio*fn
            a = int(fp[mask].sum())
            b = int(fn[mask].sum())
            values_by_repo = average(cost)
            raw[name]['cost_'+str(ratio)] = values_by_repo
            row['costs'][str(ratio)] = dict(fp=a, fn=b, tp=fails-b, tn=n-fails-a,
                    pooled_fpr=a/(n-fails) if n>fails else None,
                    pooled_fnr=b/fails if fails else None,
                    pooled_units=a+ratio*b, macro=float(values_by_repo.mean()))
        table[name] = row
    paired = {name:{key:differences(raw['burst'][key]-v) for key,v in metrics.items()}
              for name,metrics in raw.items() if name!='burst'}
    per_repo = {r:{name:{k:float(v[i]) for k,v in metrics.items()} for name,metrics in raw.items()}
                for i,r in enumerate(repos)}
    return dict(n=n, failures=fails, successes=n-fails, repos=len(repos), flows=int(valid.sum()),
                methods=table, paired=paired, by_repo=per_repo)


def run(destination):
    check_inputs()
    rows, overlap = source()
    out = Path(destination)
    out.mkdir(parents=True, exist_ok=False)
    max_t = max(len(r['y']) for r in rows)
    failure = np.zeros((len(rows),max_t), np.int32)
    valid = np.zeros((len(rows),max_t-1),bool)
    for i,row in enumerate(rows):
        n = len(row['y'])
        failure[i,:n] = 1-np.array(row['y'])
        valid[i,:n-1] = True
    observed = failure[:,:-1]
    oracle_prob = oracle(observed)
    pred = controls(observed)
    with TemporaryDirectory() as tmp:
        op = Native(tmp)
        start = perf_counter()
        burst, single, info = native_filter(observed,op)
        filter_seconds = perf_counter()-start
        quant = abs(burst-oracle_prob)[valid]
        filter_native = op.report.copy()
        pred.update(burst=burst,single=single,oracle=oracle_prob)
        print('native candidate completed', len(quant), 'valid input keys', flush=True)
        start = perf_counter()
        new, bypass = dense(observed, valid, op)
        dense_seconds = perf_counter()-start
        pred.update(new)
        native = op.report.copy()
    mask = valid[:,7:]
    labels = failure[:,8:]
    shifted = {name:p[:,7:] for name,p in pred.items()}
    full = scores(rows, labels, shifted, overlap['kept_repos'])
    held = sorted(set(overlap['kept_repos'])-set(overlap['common_repos']))
    unseen = ('identical_to_full' if held==overlap['kept_repos'] else
              scores(rows, labels, shifted, held) if held else None)
    exact = {str(k):int((((k+1)*burst[:,7:]>=1)!=((k+1)*oracle_prob[:,7:]>=1))[mask].sum())
             for k in RATIOS}
    # Each record is aligned by run ID. Exclude all padding.
    id_vec = np.array([item for r in rows for item in r['run_ids'][8:]],dtype=np.int64)
    np.savez_compressed(out/'forecasts.npz', run_id=id_vec, failure=labels[mask],
                        **{key:v[mask] for key,v in shifted.items()})
    result = dict(overlap=overlap, freeze=FROZEN, filter=info, native_filter=filter_native,
        native_combined=native,
        timings_seconds_with_padding=dict(dense_with_load_and_two_heads=dense_seconds,
                                         burst_with_compilation_of_coefficients=filter_seconds),
        quantization=dict(max_abs=float(quant.max()),mean_abs=float(quant.mean()),
                          decision_disagreements=exact),
        dense_prior_max_bypass_error=bypass, protocol_brier_start=8,
        python=sys.version.split()[0], numpy=np.__version__, threads=os.getenv('OPENBLAS_NUM_THREADS'),
        rows_including_padding=int(observed.size), right_padding=int((~valid).sum()),
        full=full, unseen_repositories=unseen,
        artifacts={p.name:sha256(p.read_bytes()).hexdigest() for p in
                   [Path(__file__),out/'forecasts.npz']})
    with (out/'evaluation.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print({k: [round(m['brier'],6),round(m['costs']['5']['macro'],6)]
           for k,m in full['methods'].items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('destination')
    run(parser.parse_args().destination)
