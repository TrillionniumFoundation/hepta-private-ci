"""Read-only independent recalculation on the original Linux evidence."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def verify(base):
    rr = base/'ndu-rr-constrained-training-b388-ai395-v2'
    main = base/'ndu-joint-gate-main-f5db-ai395-v1'
    results = rr/'analysis/RESULTS.json'
    assert sha(results) == 'd0e9cd50d26b2160c8dac7cea32c6df76627c265fab4c8f94a8ff7fbe799f566'
    s = read(results)
    arrays = rr/'analysis/ALL_ENDPOINTS_AND_BOOTSTRAP.npz'
    assert sha(arrays) == s['array_file_sha256']
    assert sha(rr/'freeze/FROZEN.json') == s['freeze_sha256']
    assert sha(rr/'selection/SELECTION.json') == s['selection_sha256']
    selected = s['FIT_chosen_candidate']
    frozen = read(rr/'freeze/FROZEN.json')['endpoints'][selected]['model_sha256']
    assert read(rr/'selection/SELECTION.json')['chosen_model_sha256'] == frozen
    with np.load(arrays, allow_pickle=False) as f:
        x = {name:f[f'endpoint{i:02d}'] for i,name in enumerate(s['all_endpoint_order'])}
        draws = f['bootstrap_indices']
    assert len(x) == 9 and all(t.shape==(15,8,4) and np.isfinite(t).all() for t in x.values())
    assert len(s['all101_jobs']) == len(set(r['job_id'] for r in s['all101_jobs'])) == 101
    assert len(s['all64_nominal_paired_comparisons']) == 64
    assert s['actual_population_counts']['optimizer_step'] == 960
    means = {}
    for r in s['all_nine_confirmation_means']:
        name = r['endpoint']
        means[name] = x[name].mean(axis=(0,1))
        np.testing.assert_allclose(means[name], [r['means'][k] for k in s['metrics']], atol=1e-13, rtol=0)
    intervals = {}
    for c in s['all64_nominal_paired_comparisons']:
        j = s['metrics'].index(c['metric'])
        diff = (x[c['left']]-x[c['right']])[:,:,j]
        vals = diff[np.arange(15)[None,:,None], draws].mean(axis=(1,2))
        ci = np.quantile(vals,[.025,.975])
        np.testing.assert_allclose(ci, c['nominal_percentile95_interval'], atol=1e-13, rtol=0)
        assert abs(diff.mean()-c['mean_left_minus_right']) < 1e-13
        if c['left']==selected and c['right']=='ancestor':
            intervals[c['metric']] = [float(diff.mean()), *ci.tolist()]
    assert len(intervals) == 4
    assert read(main/'NATIVE_TERMINAL.json')['exit_code'] == 0
    marker = read(main/'output/PUBLISHABLE_RESULT.json')
    assert marker['accepted'] and marker['selected_immutable_model_sha256'] == frozen
    assert marker['result_sha256'] == sha(main/'output/RESULTS.json')
    assert marker['inventory_sha256'] == sha(main/'output/ALL_FILES.json')
    assert not (main/'output/FAILED.json').exists()
    assert read(main/'independent-readback-v1/INDEPENDENT_READBACK.json')['final_marker_checked'] == marker
    print(json.dumps(dict(metrics=s['metrics'], means={k:v.tolist() for k,v in means.items()},
            pairs_checked=64, selected=selected, chosen_minus_ancestor=intervals,
            model=frozen, rr_result_sha256=sha(results), array_sha256=sha(arrays),
            gate_accepted=marker['accepted'], gate_sha256=marker['result_sha256'],
            gate_inventory_sha256=marker['inventory_sha256']), sort_keys=True))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit("assertions required")
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'HeptaRuntimeTasks')
