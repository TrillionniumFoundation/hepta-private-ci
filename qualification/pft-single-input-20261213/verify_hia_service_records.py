"""Recount saved service records with unbounded Python integers; no native calls."""
import gzip
import hashlib
import json
from pathlib import Path


def digest(b):
    return hashlib.sha256(b).hexdigest()


def oracle(args):
    left, right, bias = map(int, args)
    numerator = left + right + bias * (1 << 24)
    return (-1 if numerator < 0 else 1) * (abs(numerator) // (1 << 24))


def main():
    root = Path(__file__).resolve().parent
    checks = [
        ('hia_q24', 312, '46150cf928227d9f53c72cc93dcc880c9ec3834b8df66cf4d792b7b20de33aa0'),
        ('hia_q24_wide', 12, '67c5330f6cbb1864f78f1d884632bb2cc3f2c0bb7a9926335660e786014cde50')]
    for dirname, n, expected_sha in checks:
        d = root / dirname
        compressed = (d / 'measurements.json.gz').read_bytes()
        raw = gzip.decompress(compressed)
        assert digest(raw) == expected_sha
        m = json.loads(raw)
        w = json.loads((d / 'workload.json').read_text())['cases']
        assert len(w) == len(m['observations']) == m['planned_cases'] == n
        assert m['planned_workload_complete'] is True
        assert m['outcome'] == 'unchanged' and m['improvement_ratio'] == 0
        assert m['baseline_artifact'] == m['candidate_artifact']
        assert m['universal_equivalence_or_native_refinement_proved'] is False
        for i, (case, obs) in enumerate(zip(w, m['observations'])):
            assert obs['index'] == i and obs['function'] == case['function']
            assert obs['arguments'] == case['arguments']
            value = oracle(case['arguments'])
            assert case['expected']['values'] == [value]
            for role in ('baseline_native', 'candidate_native', 'baseline_vm', 'candidate_vm'):
                o = obs[role]
                assert o['status'] == 'returned' and o['values'] == [value]
                assert not o.get('mismatch', False)
                if role.endswith('_vm'):
                    assert o['ledger']['claims']['backend_refinement_proved'] is False
        for role in ('baseline', 'candidate'):
            native = m['native_runs'][role]['normal']
            reference = m['reference_runs'][role]
            for run in (native, reference):
                assert run['returncode'] == 0 and run['termination_confirmed'] is True
                report = run['report']
                assert report['complete'] and report['completed_cases'] == n
                assert len(report['observations']) == n
            assert native['report']['measured_calls'] == n
            assert reference['report']['native_code_executed'] is False
            assert m['native_runs'][role]['traps'] == []
            for i in range(n):
                assert native['report']['observations'][i] == m['observations'][i][role + '_native']
                assert reference['report']['observations'][i] == m['observations'][i][role + '_vm']
        report = {'schema': 'pft-hia-saved-service-verification-v1', 'complete': True,
                  'measurements_sha256': expected_sha, 'measurements_bytes': len(raw),
                  'gzip_sha256': digest(compressed), 'gzip_bytes': len(compressed),
                  'cases': n, 'role_observations_recounted': 4 * n,
                  'oracle': 'unbounded integer numerator, one signed truncation toward zero',
                  'baseline_equals_candidate': True, 'outcome': 'unchanged',
                  'service_runs_report_complete_and_termination_confirmed': True,
                  'native_calls_in_this_verification': 0,
                  'claim_scope': 'Recount of original finite observations, not a fresh execution or universal refinement'}
        if dirname == 'hia_q24_wide':
            records = (d / 'execution_records.json.gz').read_bytes()
            x = json.loads(gzip.decompress(records))
            rows = x['positive']['rows']
            assert len(rows) == 2837
            for row in rows:
                value = oracle(row['arguments'])
                assert int(row['actual']) == int(row['expected']) == value and row['passed']
            summary = json.loads((d / 'execution_summary.json').read_text())
            assert digest(records) == summary['records']['sha256']
            assert len(summary['trap_results']) == 12
            assert all(t['returncode'] == -6 and t['passed'] for t in summary['trap_results'])
            report.update(local_normal_rows_recounted=len(rows), local_trap_receipts_checked=12,
                          local_records_sha256=digest(records))
        (d / 'root_service_verification.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report))


if __name__ == '__main__':
    main()
