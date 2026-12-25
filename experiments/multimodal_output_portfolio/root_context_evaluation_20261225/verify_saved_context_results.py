"""Read-only high-precision result audit; does not execute a model."""
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import sys
import numpy as np


def check(root):
    result_dir = root / 'second_execution/results'
    result = json.loads((result_dir / 'RESULT.json').read_bytes())
    records = json.loads((result_dir / 'PATH_LAWS.json').read_bytes())
    manifest = json.loads((result_dir / 'RESULT_MANIFEST.json').read_bytes())
    for name, identity in manifest.items():
        raw = (result_dir / name).read_bytes()
        assert len(raw) == identity['bytes'] and hashlib.sha256(raw).hexdigest() == identity['sha256']
    original = root.parent / 'weighted_root_control_20261225/results/local_public_synthetic_v1/RETAINED_ARRAYS.npz'
    if not original.exists():
        original = root.parent / 'code_audit/weighted_root_control_20261225/results/local_public_synthetic_v1/RETAINED_ARRAYS.npz'
    with np.load(original, allow_pickle=False) as source, np.load(result_dir / 'RETAINED_ARRAYS.npz', allow_pickle=False) as retained:
        for model in ('baseline', 'candidate_2'):
            for name in source.files:
                if name.startswith(model + '_parameter_'):
                    assert np.array_equal(source[name], retained[name]), name
        inputs = retained['observed']
        assert inputs.shape == (64, 64) and len({row.tobytes() for row in inputs}) == 64
        assert not any(np.array_equal(a, b) for a in inputs for b in source['observed'])
    moments, values, mass_errors, work_values = {}, {}, {}, {}
    with localcontext() as context:
        context.prec = 90
        D = Decimal.from_float
        for model, rows in records.items():
            assert len(rows) == 64 * 21
            context_values, context_work, errors = [], [], []
            for i in range(64):
                subset = [row for row in rows if row['context'] == i]
                assert len(subset) == 21
                assert all(row['work_units'] == 4 + 18 * row['depth'] for row in subset)
                mass = [D(row['log_mass']).exp() for row in subset]
                errors.append(abs(sum(mass) - 1))
                context_values.append(sum(m * (-4 * D(row['external_net_terminal_ce'])).exp() for m, row in zip(mass, subset)))
                context_work.append(sum(m * row['work_units'] for m, row in zip(mass, subset)))
            moments[model] = context_values
            values[model] = -(sum(context_values) / 64).ln() / 4
            work_values[model] = sum(context_work) / 64
            mass_errors[model] = max(errors)
            assert abs(values[model] - D(result['models'][model]['independent_external_ce'])) < Decimal('3e-15')
            assert abs(work_values[model] - D(result['models'][model]['metrics']['mean_physical_work'])) < Decimal('2e-12')
        differences = [a - b for a, b in zip(moments['candidate_2'], moments['baseline'])]
        observed_count = sum(d < 0 for d in differences)
        assert observed_count == result['paired_population_moment_check']['contexts_with_lower_candidate_moment']
        assert not result['paired_population_moment_check']['noninferiority_supported']
        output = {'passed': True, 'scope': 'read-only saved outputs; no forward, reverse, or data regeneration',
                  'precision': 90, 'verified_result_files': len(manifest), 'unchanged_model_blocks': 18,
                  'contexts': 64, 'paths_per_model': 1344, 'lower_candidate_moment_contexts': observed_count,
                  'external_ce': {k: str(v) for k, v in values.items()},
                  'ce_gain': str(values['candidate_2'] - values['baseline']),
                  'maximum_path_mass_error': {k: str(v) for k, v in mass_errors.items()},
                  'mean_work': {k: str(v) for k, v in work_values.items()},
                  'population_noninferiority_supported': False,
                  'result_sha256': hashlib.sha256((result_dir / 'RESULT.json').read_bytes()).hexdigest()}
    return output


if __name__ == '__main__':
    print(json.dumps(check(Path(sys.argv[1]).resolve()), indent=2))
