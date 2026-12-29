"""Reaggregate published DAVIS capture scores. No frame decoding or training."""
from pathlib import Path
from statistics import fmean
import json
import sys
import hashlib

HERE = Path(__file__).resolve().parent
PREFIX = 'research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/results/'


def need(ok):
    if not ok:
        raise ValueError('qualification evidence')


def run(cache):
    index = json.loads((HERE/'PLUS.json').read_bytes())
    def read(key):
        h, n = index[PREFIX+key]
        f = cache / h
        need(not f.is_symlink())
        b = f.read_bytes()
        need(n == len(b) and hashlib.sha1(b'blob %d\0' % n + b).hexdigest() == h)
        return json.loads(b)
    result = read('QUALIFICATION.json')
    need(result['passed'] and result['qualification_passed'] and not result['global_ndu_improvement_claim'])
    scores = result['test']
    caps = sorted(scores['copy_last']['capture_mse'])
    need(len(caps) == 6)
    means = {}
    for key, data in scores.items():
        row = data['capture_mse']
        need(sorted(row) == caps and data['captures'] == len(caps))
        means[key] = fmean(row.values())
        need(abs(means[key]-data['mse']) < 1e-12)
    steps, times, ratios = {}, {}, {}
    for s in ('2993','2995'):
        digests = set()
        for arm in ('hcsn','mlp'):
            key = arm+'_'+s
            rec = read(key+'/TRAINING_RESULT.json')
            need(rec['kind'] == arm and rec['seed'] == int(s) and rec['steps_completed'] == 400)
            q = rec['qualification']
            need(q['passed'] and not q['restored_in_fresh_os_process'] and q['restored_in_fresh_model_object'])
            steps[key] = q['selected_step']
            times[key] = rec['actual_gradient_update_seconds']
            digests.add(rec['batch_sequence_sha256'])
        need(len(digests) == 1)
        ratios[s] = times['hcsn_'+s] / times['mlp_'+s]
    def delta(arm):
        return [fmean(scores[arm+'_'+s]['capture_mse'][k] for s in ('2993','2995')) -
                scores['copy_last']['capture_mse'][k] for k in caps]
    h, m = delta('hcsn'), delta('mlp')
    for arm, values in [('hcsn', h), ('mlp', m)]:
        need(abs(fmean(values)-result['capture_comparisons'][arm]['mean_mse_difference_vs_copy']) < 1e-12)
    return dict(captures=len(caps), mse=means, validation_step=steps, seconds=times,
                hcsn_over_mlp_update_time=ratios, hcsn_vs_copy=fmean(h), mlp_vs_copy=fmean(m),
                hcsn_beats_copy=sum(x < 0 for x in h), mlp_beats_copy=sum(y < 0 for y in m),
                mlp_beats_hcsn=sum(y < x for x, y in zip(h, m, strict=True)))


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2))
