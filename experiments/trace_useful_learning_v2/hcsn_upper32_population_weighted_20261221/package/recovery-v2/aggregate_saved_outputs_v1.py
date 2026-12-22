#!/usr/bin/env python3
"""Report-only aggregation of saved arrays, including protocol section 5 L2 ratios."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summary(values):
    x = np.asarray([v for v in values if v is not None], dtype=np.float64)
    assert np.all(np.isfinite(x))
    return dict(defined=len(x), undefined=len(values)-len(x), minimum=float(x.min()),
                median=float(np.median(x)), mean=float(x.mean()),
                p95=float(np.quantile(x, .95)), maximum=float(x.max())) if x.size else dict(defined=0, undefined=len(values))


def ratio(a, b):
    return float(a/b) if b > 0 else None


def main():
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    freeze = json.loads((ROOT/'AGGREGATION_FREEZE.json').read_bytes())
    for item in freeze['inputs']:
        p = Path(item['path'])
        assert p.is_file() and p.stat().st_size == item['bytes'] and digest(p) == item['sha256']
    out = ROOT/'saved-output-aggregation-v1'
    out.mkdir(exist_ok=False)
    with np.load(freeze['original_npz'], allow_pickle=False) as z:
        original = {k:z[k] for k in ['feature_bounds','actual_feature_error','budget','samples']}
    with np.load(freeze['improved_npz'], allow_pickle=False) as z:
        improved = z['new_feature_bounds']
    rows=[]
    for i in range(8):
        with np.load(ROOT/f'execution-v2/candidate_{i:02}.npz',allow_pickle=False) as z:
            cap=z['feature_bounds'][2]; upper=z['upper_U'][2]
        for n in range(32):
            a=original['actual_feature_error'][i,n]
            inf=float(np.max(cap[n])); l2=float(np.linalg.norm(cap[n]))
            old=original['feature_bounds'][i,2,n]; prior=improved[i,2,n]
            row=dict(candidate=i,position=n,sample=int(original['samples'][n]),
                cap_inf=inf,cap_l2=l2,actual_feature_error_inf=float(np.max(np.abs(a))),
                actual_feature_error_l2=float(np.linalg.norm(a)),
                cap_to_original_inf=ratio(inf,float(np.max(old))),
                cap_to_improved_inf=ratio(inf,float(np.max(prior))),
                cap_to_original_l2=ratio(l2,float(np.linalg.norm(old))),
                cap_to_improved_l2=ratio(l2,float(np.linalg.norm(prior))),
                saved_U=float(upper[n]),saved_budget=float(original['budget'][n]),
                U_to_positive_budget=ratio(float(upper[n]),float(original['budget'][n])))
            rows.append(row)
    assert len(rows)==256
    with (out/'PAIRED_COMPARISONS.jsonl').open('x') as f:
        for row in rows:f.write(json.dumps(row,allow_nan=False)+'\n')
    keys=['cap_inf','cap_l2','actual_feature_error_inf','actual_feature_error_l2',
          'cap_to_original_inf','cap_to_improved_inf','cap_to_original_l2',
          'cap_to_improved_l2','U_to_positive_budget']
    result=dict(scope='Saved-output report aggregation only; no transition, recurrence, model, head, or solver calls.',
        rows=len(rows),metrics={key:summary([r[key] for r in rows]) for key in keys},
        positive_budget_rows=sum(r['saved_budget']>0 for r in rows),
        wall_seconds=time.perf_counter()-start_wall,cpu_seconds=time.process_time()-start_cpu,
        cost_scope='Aggregation main only, after imports; not total task or subprocess cost.',
        freeze_sha256=digest(ROOT/'AGGREGATION_FREEZE.json'))
    with (out/'SUMMARY.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(result))


if __name__=='__main__':
    main()
