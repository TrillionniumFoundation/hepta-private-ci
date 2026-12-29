"""Validate original retained HIA bytes and all finite budget observations."""
from pathlib import Path
import collections
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
ARCHIVE_SHA = 'd863d667a0fd18c90b8dfe6d788d48aeb5ac69b18a5e8d5e1472a65470ce557b'
U64_CONTEXT = 'ctx-9551e049811740769ab700446dad99f2'
U128_CONTEXT = 'ctx-f15e15ed216e422ba2ed71ba378bf7ce'


def main():
    archive = ROOT / 'hia-r2-original-evidence.zip'
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read('MANIFEST.json'))
        assert len(z.namelist()) == len(set(z.namelist())) == 50
        documents = []
        for item in manifest['artifacts']:
            data = z.read('artifacts/' + item['sha256'])
            assert hashlib.sha256(data).hexdigest() == item['sha256']
            if item['kind'] not in ('native', 'build-object', 'machine-validation-query'):
                documents.append((item, json.loads(data)))
        assert hashlib.sha256(z.read('export_hia_evidence.py')).hexdigest() == manifest['exporter_sha256']
    review = dict(schema='hepta.r2.hia-original-evidence-review.v1',
        archive_sha256=ARCHIVE_SHA, retained_artifacts=len(manifest['artifacts']),
        retained_request_receipts=len(manifest['requests']),
        all_payload_sha256_verified=True, new_native_execution=False,
        verifier_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        measurements=[], proofs=[], costs=[], evaluations=[])
    for item, doc in documents:
        kind = item['kind']
        if kind == 'measurements':
            context = doc['context']['id']
            expected_cases = 47 if context == U64_CONTEXT else 130
            assert context in (U64_CONTEXT, U128_CONTEXT)
            assert doc['planned_cases'] == len(doc['observations']) == expected_cases
            assert doc['planned_workload_complete'] and doc['outcome'] == 'unchanged'
            assert doc['baseline_artifact'] == doc['candidate_artifact']
            counts = collections.Counter()
            for index, row in enumerate(doc['observations']):
                assert row['index'] == index
                args = row['arguments']
                if context == U64_CONTEXT:
                    budget, delta = args
                    assert 0 <= budget < 2**64 and 0 <= delta < 2**32
                    remaining = budget - delta**2
                    expected_value = remaining
                else:
                    hi, lo, delta, part = args
                    assert all(type(x) is int and 0 <= x < 2**64 for x in (hi, lo, delta))
                    assert type(part) is bool
                    remaining = hi * 2**64 + lo - delta**2
                    expected_value = remaining >> 64 if part else remaining % 2**64
                expected_status = 'trapped' if remaining < 0 else 'returned'
                for key in ('baseline_native', 'candidate_native', 'baseline_vm', 'candidate_vm'):
                    observed = row[key]
                    assert observed['status'] == expected_status, (index, key)
                    assert not observed.get('mismatch', False)
                    if remaining >= 0:
                        assert observed['values'] == [expected_value], (index, key)
                    elif key.endswith('_native'):
                        assert observed['returncode'] == -6
                counts[expected_status] += 1
            review['measurements'].append(dict(context=context, artifact_sha256=item['sha256'],
                finite_cases=expected_cases, statuses=dict(counts),
                all_four_observation_streams_match_independent_integer_oracle=True,
                baseline_and_candidate_are_same_image=True,
                outcome=doc['outcome'], metric=doc['metric'],
                image_bytes=doc['candidate_value'], improvement_ratio=doc['improvement_ratio']))
        elif kind == 'verification-evidence':
            binding = doc.get('proof_binding', {})
            record = dict(artifact_sha256=item['sha256'],
                context=binding.get('subject', {}).get('context', {}).get('id'),
                claim=binding.get('claim'), status=binding.get('status'),
                method=doc.get('method'), reason=doc.get('reason'))
            if doc.get('outcome') == 'proved':
                validation = doc['validation']
                assert validation['complete'] and validation['ok']
                obligations = validation['obligations']
                assert len(obligations) == 5
                assert all(x['result'] == x['expected'] for x in obligations)
                record.update(model_counts=validation['model_counts'],
                    obligations=[{k: v for k, v in x.items() if k in ('name', 'expected', 'result', 'query_sha256')}
                                 for x in obligations],
                    assumptions=validation['assumptions'])
            if binding.get('status') == 'refuted':
                counterexample = doc['obligations'][0]['counterexample']
                delta = int(counterexample['f0.b0.input:delta'])
                budget = int(counterexample['f0.b0.input:remaining'])
                assert budget < delta**2
                record['counterexample'] = counterexample
                record['independent_integer_oracle_requires_abort'] = True
            review['proofs'].append(record)
        elif kind == 'evaluation-receipt':
            assert not doc['adopted'] and doc['report_complete']
            assert doc['termination_confirmed'] and doc['planned_workload_complete']
            review['evaluations'].append({k: doc[k] for k in (
                'context', 'outcome', 'adopted', 'report_complete',
                'termination_confirmed', 'planned_workload_complete',
                'net_optimization_benefit_proved')})
        elif kind == 'cost-ledger':
            context = doc['context']['id']
            own = [e for e in doc['entries'] if e['context_id'] == context]
            unattributed = [e for e in doc['entries'] if e['context_id'] is None]
            assert len(own) + len(unattributed) == len(doc['entries'])
            assert not doc['entries_truncated']
            review['costs'].append(dict(context=context, artifact_sha256=item['sha256'],
                entries=len(doc['entries']), context_scoped_entries=len(own),
                unscoped_service_prefix_entries=len(unattributed),
                context_tool_wall_ns_before_evaluation=doc['context_tool_wall_ns_before_evaluation'],
                evaluation_wall_ns_through_report=doc['evaluation_wall_ns_through_report'],
                native_child_wall_ns=doc['native_child_wall_ns'],
                external_costs_complete=doc['external_costs_complete'],
                full_search_cost_complete=doc['full_search_cost_complete'],
                net_optimization_benefit_proved=doc['net_optimization_benefit_proved'],
                unscoped_prefix_is_not_this_task_cost=True))
    assert len(review['measurements']) == len(review['evaluations']) == len(review['costs']) == 2
    review['all_checks_passed'] = True
    (ROOT / 'HIA_NATIVE_REVIEW.json').write_text(json.dumps(review, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: review[k] for k in ('all_checks_passed', 'retained_artifacts', 'measurements')}, indent=2))


if __name__ == '__main__':
    main()
