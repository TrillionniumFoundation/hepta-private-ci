"""Verify this published evidence archive without private model access."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / 'MANIFEST.json').read_text())
    for item in manifest['files']:
        path = root / item['path']
        assert path.is_relative_to(root)
        data = path.read_bytes()
        assert len(data) == item['bytes']
        assert hashlib.sha256(data).hexdigest() == item['sha256']
    result = json.loads((root / 'l1/output/RESULT.json').read_text())
    lower = Fraction(result['lower_bound'])
    upper = Fraction(result['primal_upper_bound'])
    assert result['actual_candidate_feasible']
    assert not result['internal_2delta_primal_feasible']
    assert upper - lower == Fraction(result['gap_upper_bound'])
    assert 0 <= upper - lower <= Fraction(1, 1000)
    probe = json.loads((root / 'dependency/output/RESULT.json').read_text())
    assert probe['passed'] and probe['native_replay_calls'] == 10
    assert probe['trace_rows'] == 80
    assert probe['source_inputs_and_binary_unchanged']
    for row in probe['rows']:
        if row['variant'] in ('raw_reset_annotations', 'ignored_annotations_erased'):
            assert row['rows_equal_baseline']
        elif row['variant'] == 'wait_bias_positive_control':
            assert row['wait_score_rows_changed'] == 8
        elif row['variant'] == 'transition_mixture_positive_control':
            assert row['mass_rows_changed'] > 0
    print(json.dumps({'archive_files_verified': len(manifest['files']),
                      'published_bound_consistent': True,
                      'private_model_replay_performed': False}))


if __name__ == '__main__':
    main()
