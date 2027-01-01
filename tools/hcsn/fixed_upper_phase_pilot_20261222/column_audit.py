"""Exact constant-column and stable-correlation addendum; saved arrays only."""
import json
from pathlib import Path
import numpy as np
import analysis_common as common

OLD_REPORT_SHA = '0d9824ee866f71a8839335dd33d9654ea8d4fc878982b2b699999901a8dfcd0a'


def describe(features):
    constant = np.ptp(features, axis=0) == 0
    translated = features-features[0]
    centered = translated-translated.mean(axis=0)
    energy = np.sum(centered*centered, axis=0)
    products = centered.T@centered
    correlation = [[None if constant[i] or constant[j] or energy[i]*energy[j] == 0 else
        float(np.clip(products[i,j]/np.sqrt(energy[i]*energy[j]),-1.,1.))
        for j in range(6)] for i in range(6)]
    return dict(exactly_constant_columns=np.flatnonzero(constant).tolist(),
        raw_min_to_max_span=np.ptp(features,axis=0).tolist(),
        correlation=correlation,coordinate_pairs=[[0,1],[2,3],[4,5]],
        coordinate_pair_correlations=[correlation[2*i][2*i+1] for i in range(3)],
        method='ptp==0 detects exact binary64 constants; covariance uses a common translated origin before centering')


def main():
    old_path = common.HERE/'results'/'SAVED_PHASE_DIAGNOSTICS.json'
    raw = old_path.read_bytes()
    if common.sha(raw)!=OLD_REPORT_SHA:
        raise ValueError('original diagnostic evidence changed')
    old = common.base.strict_json(raw)
    old_by_seed = {entry['seed']:entry for entry in old['seeds']}
    rows, differences = [],[]
    for seed in common.SEEDS:
        saved = common.load_seed(seed)
        row = dict(seed=seed,artifact_sha256=saved['artifact_sha256'],feature_designs={})
        for source in ('phase_initial','phase_joint','reservoir'):
            for split in ('fit','development'):
                tag = source+'_'+split
                revised = describe(saved['outputs'][tag+'_features'])
                revised['pair_meaning'] = ('within-cell Call/Risk' if source.startswith('phase') else
                                           'arbitrary reservoir coordinate pairs, not Call/Risk channels')
                previous = old_by_seed[seed]['feature_designs'][tag]
                old_constants = previous['exactly_constant_columns']
                if old_constants!=revised['exactly_constant_columns']:
                    differences.append(dict(seed=seed,source=tag,old_columns=old_constants,
                        corrected_columns=revised['exactly_constant_columns']))
                row['feature_designs'][tag] = revised
        rows.append(row)
    fixture = np.tile(np.array([0.,.233,1.,2.,3.,4.]),(128,1))
    fixture[:,4] = np.linspace(0.,1.,128)
    described = describe(fixture)
    selfcheck = (described['exactly_constant_columns']==[0,1,2,3,5] and
                 all(described['correlation'][1][j] is None for j in range(6)))
    report = dict(schema='hepta.hcsn.fixed-H.phase-column-diagnostic-addendum.v1',
        original_report_sha256=OLD_REPORT_SHA,script_sha256=common.sha(Path(__file__).read_bytes()),
        identity=common.common_identity(),seeds=rows,corrected_constant_field_entries=differences,
        synthetic_constant_check_passed=selfcheck,
        scope='Corrects only exact-constant labels and covariance handling/labels. No SVD, CE, state, gradient or training result is replaced.',
        work=dict(real_saved_array_reads=5,synthetic_array_checks=1,neural_forward=0,neural_reverse=0,
                  optimizer_calls=0,parameter_updates=0))
    path = common.HERE/'results'/'COLUMN_DIAGNOSTIC_ADDENDUM.json'
    with path.open('x') as target:
        json.dump(report,target,indent=2,sort_keys=True,allow_nan=False)
        target.write('\n')
    print(json.dumps(dict(passed=selfcheck,changed_entries=len(differences),
                         sha256=common.sha(path.read_bytes()),bytes=path.stat().st_size)))
    if not selfcheck:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
