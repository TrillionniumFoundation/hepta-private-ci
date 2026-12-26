"""Summarize sealed retrospective stopping audits; no optimizer or model calls."""
from pathlib import Path
from fractions import Fraction
from datetime import datetime, timezone
import csv
import hashlib
import json
import time


def rational(x):
    return Fraction(int(x['numerator']), int(x['denominator']))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    start = time.process_time()
    wall = time.perf_counter()
    own = Path(__file__).resolve().parent
    parent = own.parent
    names = ['diagnosis_matched_stop_v1', 'diagnosis_matched_quantized_stop_v1',
             'diagnosis_matched_projection_error_v1']
    reports = []
    identities = []
    for name in names:
        folder = parent / name
        freeze = json.loads((folder / 'EXECUTION_FREEZE.json').read_text())
        for row in freeze['files']:
            assert digest(folder / row['path']) == row['sha256']
        report = json.loads((folder / 'RESULT.json').read_text())
        assert report['new_optimizer_updates'] == report['new_model_calls'] == 0
        assert len(report['records']) == 6
        reports.append(report)
        identities.append({'folder': name, 'result_SHA256': digest(folder / 'RESULT.json'),
                           'freeze_SHA256': digest(folder / 'EXECUTION_FREEZE.json'),
                           'at_utc': report['at_utc'], 'CPU_seconds': report['CPU_seconds'],
                           'wall_seconds': report['wall_seconds']})
    scalar, quantized, projection = reports
    records = []
    for a, b, c in zip(*(r['records'] for r in reports)):
        assert (a['case'], a['domain']) == (b['case'], b['domain']) == (c['case'], c['domain'])
        bound = a['direct_answer_independent_bound']
        assert not b['direct_solution_read'] and not b['direct_optimal_multiplier_read']
        assert b['cells']['all_editable_cells_proved']
        assert not c['proposal_kernel_errors_included']
        assert a['earliest_certified_stop'] is None and a['counterfactual_saved_updates'] is None
        records.append({
            'case': a['case'], 'domain': a['domain'], 'existing_step': 1024,
            'continuous_gap_upper': float(rational(bound['bound'])),
            'radius_slack_term': float(rational(bound['radius_slack_term'])),
            'stationarity_term': float(rational(bound['stationarity_term'])),
            'distance_upper_approx': b['distance_upper_float'],
            'strict_F32_margin_after_two_F64_roundings': float(rational(b['cells']['minimum_margin_after_two_F64_roundings'])),
            'all_editable_cells_proved': True,
            'projection_only_accumulated_component_upper_approx': c['projection_only_accumulated_component_approx'],
            'total_F64_trajectory_error_bound_claimed': False,
            'earliest_certified_stop': None, 'counterfactual_saved_updates': None,
            'candidate_head_SHA256': b['candidate_head_SHA256'],
        })
    reviews = []
    for path in sorted((parent / 'diagnosis_matched_stopping_review_v1').glob('*.json')):
        reviews.append({'file': path.name, 'bytes': path.stat().st_size, 'SHA256': digest(path)})
    result = {
        'schema': 'hepta.wsp.stopping_addendum_summary.v1',
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'prior_published_commit': '6ef3fd2293772f93f3978711d4a3821199a37785',
        'prior_manifest_SHA256': '7cbe2a287117aac0d16c8807ccbbc1bd4e06479636b889ccee095dad10297771',
        'records': records, 'audits': identities, 'independent_reviews': reviews,
        'new_optimizer_updates': 0, 'new_direct_solves': 0, 'new_model_calls': 0,
        'new_test_array_reads': 0, 'new_exact_final_vector_gradient_evaluations': 6,
        'new_exact_Gram_N_rebuilds_in_quantized_audit': 3,
        'sum_audit_CPU_seconds': sum(r['CPU_seconds'] for r in reports),
        'sum_audit_wall_seconds': sum(r['wall_seconds'] for r in reports),
        'threshold_chosen': None, 'cadence_chosen': None,
        'earlier_stop_or_speedup_claimed': False,
        'scope': 'Six retained final states of the fixed-feature continuous-ball problem and their quantified relationship to its unique optimum and stated F64/F32 rounding cells. No discrete-F32 optimum, new model quality, historical hardware rounding-mode proof, or production authority.',
        'summary_CPU_seconds': time.process_time() - start,
        'summary_wall_seconds': time.perf_counter() - wall,
    }
    out = own / 'SUMMARY.json'
    assert not out.exists()
    out.write_text(json.dumps(result, indent=2) + '\n')
    with (own / 'SUMMARY.csv').open('x', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(json.dumps({'records': len(records), 'proved_cells': len(records),
                      'new_optimizer_updates': 0, 'new_model_calls': 0,
                      'sum_audit_CPU_seconds': result['sum_audit_CPU_seconds'],
                      'summary_SHA256': digest(out), 'summary_CPU_seconds': result['summary_CPU_seconds']}))


if __name__ == '__main__':
    main()
