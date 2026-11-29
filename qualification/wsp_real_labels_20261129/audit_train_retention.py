"""Training-only audit of actual versus local retention budgets; no edits."""
import json
from pathlib import Path
import time
import numpy as np
import core
from run_study import arrays, save, sha, SEEDS


def main():
    here = Path(__file__).resolve().parent
    protocol = json.loads((here/'ROUND3B_PROTOCOL.json').read_text())
    start = time.perf_counter(); rows = {}
    with np.load(here/'results_v2/SELECTED_HEADS.npz', allow_pickle=False) as bp, \
         np.load(here/'results_v3b/SELECTED_HEADS.npz', allow_pickle=False) as direct:
        for seed in SEEDS:
            data = arrays(seed,'basis.npz',protocol)
            x,t,w = (data[k].astype('float64') for k in ('train','text','W0'))
            y = data['train_y']; new = y < 36
            z,(u,v,an,bn) = core.scores(x,t,w,cache=True)
            p,logp = core.softmax(z),core.logsoftmax(z)
            parent_metrics = core.metrics(z,y); record = {}
            for arm,candidate in [('bp128_function',bp[f'{seed}/bp_full_function']),
                                  ('one_gradient_exact_fisher',direct[f'{seed}/one_gradient_exact_fisher'])]:
                delta = candidate.astype('float64')-w
                actual = core.scores(x,t,candidate.astype('float64'))
                actual_logp = core.logsoftmax(actual)
                da,db = x@delta,t@delta
                du = (da-u*np.sum(da*u,axis=1,keepdims=True))/an
                dv = (db-v*np.sum(db*v,axis=1,keepdims=True))/bn
                j = 12*(du@v.T+u@dv.T)
                variance = np.sum(p*j*j,axis=1)-np.sum(p*j,axis=1)**2
                old_kl = float(np.sum(p[~new]*(logp[~new]-actual_logp[~new]),axis=1).mean())
                old_quadratic = float(.5*variance[~new].mean())
                first = float((np.sum(p[new]*j[new],axis=1)-j[new,y[new]]).mean())
                metrics = core.metrics(actual,y)
                target_delta = metrics['new']['nll']-parent_metrics['new']['nll']
                record[arm] = {'old_teacher_kl_actual':old_kl,
                    'old_fisher_quadratic':old_quadratic,'norm_ratio':float(np.linalg.norm(delta)/np.linalg.norm(w)),
                    'target_nll_delta':target_delta,
                    'retained_nll_delta':metrics['old']['nll']-parent_metrics['old']['nll'],
                    'retained_top1_delta':metrics['old']['top1']-parent_metrics['old']['top1'],
                    'target_linear_prediction':first,'target_quadratic_prediction':first+.5*float(variance[new].mean()),
                    'source_objective_delta':target_delta+old_kl+.001*float(np.sum(delta**2)),
                    'local_source_objective_delta':first+.5*float(variance[new].mean())+old_quadratic+.001*float(np.sum(delta**2))}
            record['bp_to_fixed_budget_ratios'] = {
                'actual_teacher_kl_over_.01':record['bp128_function']['old_teacher_kl_actual']/.01,
                'fisher_quadratic_over_.01':record['bp128_function']['old_fisher_quadratic']/.01}
            rows[str(seed)] = record
    result = {'scope':'post-result TRAIN only, no held arrays and no fitted or selected candidates',
        'parent_already_saw_all72classes':True,'bp_source_objective':'target CE + 1.0 old teacher KL + .001 delta norm squared',
        'bp_head_source':'previously fitted and development-selected 128-update full-head candidates',
        'bp_informed_if_used_to_set_new_budget':True,'new_optimizer_updates':0,
        'full_train_head_score_evaluations':9,'analytic_directional_jvps':6,
        'rows':rows,'wall_s':time.perf_counter()-start,
        'source_sha256':sha(Path(__file__)),
        'bp_heads_sha256':sha(here/'results_v2/SELECTED_HEADS.npz'),
        'fisher_heads_sha256':sha(here/'results_v3b/SELECTED_HEADS.npz')}
    save(here/'results_v3b/TRAIN_RETENTION_AUDIT.json',result)
    print(json.dumps(result,indent=1))


if __name__ == '__main__':
    main()
