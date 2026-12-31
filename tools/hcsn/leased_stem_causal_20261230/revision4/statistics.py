"""All eighteen independent replicas; twelve predeclared comparisons."""
import math
import numpy as np


def summarize(records):
    methods, contrasts = {}, {}
    for split in ('test_id','test_shift'):
        panel = sorted((r for r in records if r['split'] == split), key=lambda r:r['replica'])
        if [r['replica'] for r in panel] != list(range(18)):
            raise ValueError('all eighteen replicas must be retained')
        methods[split] = {name:{metric:float(np.mean([r['methods'][name][metric] for r in panel]))
            for metric in ('mse','action_cost','hindsight_regret','nonzero_action_fraction')} for name in panel[0]['methods']}
        for comparator in ('legacy_stem','legacy_diff','selected_bounded_modes_stateless'):
            for metric, margin in (('mse',.01),('action_cost',.005)):
                values = np.array([r['methods'][comparator][metric]-r['methods']['bounded_modes'][metric] for r in panel])
                mean, se = float(values.mean()), float(values.std(ddof=1)/np.sqrt(18))
                count = int(np.sum(values > margin))
                p = sum(math.comb(18,k) for k in range(count,19))/2**18
                contrasts[split+':'+comparator+':'+metric] = dict(values=values.tolist(),mean=mean,
                    approximate_95_percent_t_interval=[mean-2.10981557783*se,mean+2.10981557783*se],
                    above_margin_replicas=count,practical_margin=margin,one_sided_sign_p=p,
                    bonferroni_alpha=.05/12,passes=p < .05/12 and mean > margin,
                    interpretation='Sign probability across training replicas; not a population-mean or research-wide selection theorem')
    return dict(methods=methods,primary_contrasts=contrasts,gates_passed=sum(v['passes'] for v in contrasts.values()),
        all_twelve_gates_pass=all(v['passes'] for v in contrasts.values()),training_replicas=18,test_episodes=4608)
