"""Verify the frozen R16 artifact set and recorded decision accounting.

This checks integrity and internal accounting; rerun replay.py to reproduce the
measured computation. It does not treat saved arrays as a mathematical oracle.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

if not __debug__:
    raise RuntimeError('verifier requires assertions; rerun without -O')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = json.loads((HERE / 'manifest.json').read_text())
    for relative, expected in manifest['files'].items():
        if sha(HERE / relative) != expected:
            raise AssertionError(f'artifact digest mismatch: {relative}')
    result = json.loads((HERE / 'results' / 'results.json').read_text())
    metadata = result['metadata']
    assert metadata['protocol_sha256'] == sha(HERE / 'PROTOCOL.md')
    assert metadata['source_sha256'] == sha(HERE / 'residual_guard.py')
    assert metadata['runner_sha256'] == sha(HERE / 'replay.py')
    assert metadata['rows'] == 15607 and metadata['accounts'] == 87
    assert metadata['outputs'] == 27 and metadata['ridge'] == 16
    assert metadata['timing_repeats'] == 1
    assert set(result['widths']) == {'1', '8', '64', '256'}
    total_decisions = total_abstentions = 0
    for width, report in result['widths'].items():
        assert set(report['profiles']) == {'binary64_exact', 'q24_exact'}
        for profile, measured in report['profiles'].items():
            path = HERE / 'results' / f'predictions-{width}-{profile}.npz'
            with np.load(path, allow_pickle=False) as arrays:
                prediction = arrays['predictions']
                proposal = arrays['proposals']
                status = arrays['statuses']
                baseline = arrays['float_resolve']
            assert all(a.shape == (2, 15607) for a in [prediction, proposal, status, baseline])
            assert np.all((status >= 0) & (status <= 3))
            assert np.all((proposal >= 0) & (proposal <= 26))
            assert np.all(prediction[status == 0] == -1)
            assert np.all((prediction[status != 0] >= 0) & (prediction[status != 0] <= 26))
            assert np.all(prediction[status == 2] == 0)
            assert hashlib.sha256(prediction.tobytes()).hexdigest() == measured['prediction_sha256']
            assert hashlib.sha256(proposal.tobytes()).hexdigest() == measured['proposal_sha256']
            assert hashlib.sha256(status.tobytes()).hexdigest() == measured['status_sha256']
            assert measured['accepted_rows'] == int((status != 0).sum())
            assert measured['abstained_rows'] == int((status == 0).sum())
            assert measured['accepted_rows'] + measured['abstained_rows'] == 31214
            assert measured['diagnostic_certified_vs_float_resolve_disagreements'] == int(
                ((prediction != baseline) & (status != 0)).sum())
            assert measured['diagnostic_proposed_vs_float_resolve_disagreements'] == int((proposal != baseline).sum())
            for phase, count in enumerate(measured['counts']):
                assert count['decisions'] == 15607
                assert sum(count.get(k, 0) for k in ['candidate_certified', 'zero_rhs', 'fallback_certified', 'unresolved']) == 15607
                assert count.get('fallback_rows', 0) == count.get('fallback_certified', 0) + count.get('unresolved', 0)
                assert count.get('fallback_calls', 0) <= count.get('fallback_rows', 0)
                for value, key in [(0, 'unresolved'), (1, 'candidate_certified'), (2, 'zero_rhs'), (3, 'fallback_certified')]:
                    assert int((status[phase] == value).sum()) == count.get(key, 0)
                assert np.flatnonzero(status[phase] == 0).tolist() == measured['abstention_ids'][phase]
            assert measured['rebuild_checks'] == 88
            assert measured['cpu_ns'] == sum(measured['phase_cpu_ns'])
            assert measured['cpu_ns'] == sum(measured['cost_ns'].values()) + measured['measured_other_cpu_ns']
            assert measured['cpu_ns'] > 0 and measured['wall_ns'] > 0
            total_decisions += 31214
            total_abstentions += measured['abstained_rows']
    posthoc = json.loads((HERE / 'posthoc_results.json').read_text())
    meta = posthoc['metadata']
    assert meta['original_results_sha256'] == sha(HERE / 'results' / 'results.json')
    assert meta['source_sha256'] == sha(HERE / 'dual_guard.py')
    assert meta['runner_sha256'] == sha(HERE / 'posthoc_refine.py')
    assert meta['protocol_sha256'] == sha(HERE / 'POSTHOC_PROTOCOL.md')
    expected = set()
    for width, report in result['widths'].items():
        for profile, measured in report['profiles'].items():
            for phase in (0, 1):
                expected.update((int(width), profile, 'add' if phase == 0 else 'remove', int(i))
                                for i in measured['abstention_ids'][phase])
    observed = {(c['width'], c['profile'], c['phase'], c['row_id']) for c in posthoc['cases']}
    assert observed == expected and len(posthoc['cases']) == len(expected)
    assert posthoc['original_refusals'] == total_abstentions
    assert posthoc['additionally_certified'] == sum(c['action'] is not None for c in posthoc['cases'])
    assert posthoc['still_unresolved'] == sum(c['action'] is None for c in posthoc['cases'])
    assert posthoc['additionally_certified'] + posthoc['still_unresolved'] == len(expected)
    for width, profiles in posthoc['widths'].items():
        for profile, count in profiles.items():
            cases = [c for c in posthoc['cases'] if c['width'] == int(width) and c['profile'] == profile]
            assert count['attempted'] == count['original_refusals'] == len(cases)
            assert count['original_refusals_reproduced'] == sum(c['original_refusal_reproduced'] for c in cases)
            assert count['additionally_certified'] == sum(c['action'] is not None for c in cases)
            assert count['still_unresolved'] == sum(c['action'] is None for c in cases)
            for case in cases:
                if case['action'] is not None:
                    assert case['original_refusal_reproduced']
                    assert case['action'] == case['refined_proposal']
                    assert 0 <= case['action'] <= 26
    assert posthoc['cpu_ns'] == sum(posthoc['cost_ns'].values()) + posthoc['other_cpu_ns']
    assert posthoc['cpu_ns'] > 0 and posthoc['wall_ns'] > 0
    print(json.dumps(dict(artifacts=len(manifest['files']), replay_combinations=8,
                          recorded_decisions=total_decisions, original_abstentions=total_abstentions,
                          posthoc_additional_certificates=posthoc['additionally_certified'],
                          posthoc_still_unresolved=posthoc['still_unresolved'],
                          result='PASS: digests and recorded accounting'), indent=2))


if __name__ == '__main__':
    main()
