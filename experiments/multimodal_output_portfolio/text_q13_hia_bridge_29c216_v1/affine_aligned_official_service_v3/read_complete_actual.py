"""Read retained official first-batch returns; never execute Core or native code."""
from pathlib import Path
import gzip
import hashlib
import json

ROOT = Path('/workspace/scratch/29c21622cfa1')
HERE = ROOT / 'root_q13_hia_affine_aligned_service_v3'


def read(name):
    return json.loads((HERE / name).read_text())


def main():
    pins = {
        'MEASUREMENTS.complete.json': 'ae72f445978dc34fb1b69ad6bc4ccd7ddb7f5bcb469ea1dd48a971a46aa61474',
        'FULL_COST_LEDGER.complete.json': '2f7b1b377c21e03a3b51af574e026a0067d9dd9c6807a1c56c954a3962cc862c',
        'NATIVE_EVIDENCE.complete.json': '7cb5225cb01d6f3756aaeddbfe48d2fe1561892ab93d860d0526a4d66ecee6b0',
        'EVALUATION_RECEIPT.complete.json': 'eaf3fb30ee56be78525ca31f308467b04e0e696ef33555e1d7a4ea8845492e30',
    }
    for name, expected in pins.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected
    measurement, costs, proof, receipt = (read(n) for n in pins)
    workload_path = ROOT / 'runtime_hia_q13_affine_terminal_alignment_v3/workload/WORKLOAD_20.original.json'
    workload_raw = workload_path.read_bytes()
    assert hashlib.sha256(workload_raw).hexdigest() == '61608c4ffb4413e67a1fa13566a51a59db3ce469ce419f2c719b4ff37c944724'
    workload = json.loads(workload_raw)
    mapping = json.loads((ROOT / 'runtime_hia_q13_split_constants_v2/first_workloads/WORKLOAD_20.MAP.json').read_text())
    assert len(workload['cases']) == len(mapping) == len(measurement['observations']) == 188
    assert workload['repetitions'] == 1 and workload['warmup_iterations'] == 0
    assert measurement['planned_cases'] == 188 and measurement['planned_workload_complete'] is True
    assert measurement['outcome'] == receipt['outcome'] == 'unchanged'
    assert receipt['report_complete'] is receipt['termination_confirmed'] is True
    assert receipt['adopted'] is False and receipt['net_optimization_benefit_proved'] is False
    assert receipt['baseline_artifact'] == receipt['candidate_artifact'] == measurement['baseline_artifact'] == measurement['candidate_artifact']
    assert proof['outcome'] == 'proved' and proof['deadline_met'] is True
    validation = proof['validation']
    assert validation['complete'] is validation['ok'] is True
    assert len(validation['obligations']) == 5
    assert all(x['result'] == x['expected'] and x['reason_unknown'] is None for x in validation['obligations'])
    assert validation['subject']['final_image_sha256'] == receipt['candidate_artifact']['sha256']
    assert validation['subject']['core_sha256'] == receipt['candidate_core_sha256']
    assert measurement['context'] == receipt['context'] == costs['context']
    assert costs['entries_truncated'] is False and costs['failed_attempts_retained'] is True
    assert costs['external_costs_complete'] is costs['full_search_cost_complete'] is costs['net_optimization_benefit_proved'] is False
    assert all(x is None for x in costs['external_costs'].values())
    values = []
    for i, (case, address, observed) in enumerate(zip(workload['cases'], mapping, measurement['observations'], strict=True)):
        assert observed['index'] == i == address['case_in_batch']
        assert case['function'] == observed['function'] == address['function'] == 'q13_affine'
        assert address['batch'] == 20 and address['role'] == 'affine' and address['step'] == 5
        assert address['global_case'] == 6 * address['class_index'] + 5
        assert case['arguments'] == observed['arguments']
        args = observed['arguments']
        assert len(args) == 6 and all(type(x) is int and 0 <= x < 2**64 for x in args[:5])
        assert type(args[5]) is bool and args[5] is address['mode_boolean'] is True
        assert args[1] in (21203, 32768)
        assert [str(x) for x in args[:5]] == address['arguments_decimal_strings']
        expected = case['expected']
        assert expected['status'] == 'returned' and len(expected['values']) == 1
        assert str(expected['values'][0]) == address['expected_u64_decimal_string']
        record = {'index': i, 'global_case': address['global_case'], 'class_index': address['class_index'],
                  'input_words': address['arguments_decimal_strings'], 'native_actual_words': {}}
        for label in ('baseline', 'candidate'):
            native = observed[label + '_native']
            vm = observed[label + '_vm']
            assert native['status'] == vm['status'] == 'returned' and native['mismatch'] is False
            assert native['values'] == vm['values'] == expected['values']
            assert all(type(x) is int and 0 <= x < 2**64 for x in native['values'])
            assert native == measurement['native_runs'][label]['normal']['report']['observations'][i]
            assert vm['ledger']['values'] == vm['values']
            assert vm['ledger']['program_sha256'] == receipt['candidate_core_sha256']
            record['native_actual_words'][label] = [str(x) for x in native['values']]
        values.append(record)
    child_summaries = {}
    for label in ('baseline', 'candidate'):
        normal = measurement['native_runs'][label]['normal']
        report = normal['report']
        assert normal['started'] is normal['termination_confirmed'] is True and normal['returncode'] == 0
        assert report['complete'] is True and report['completed_cases'] == report['planned_cases'] == report['measured_calls'] == 188
        assert report['warmup'] == 0 and report['repetitions'] == 1
        assert report['artifact_sha256'] == receipt['candidate_artifact']['sha256']
        assert not measurement['native_runs'][label]['traps']
        child_summaries[label] = {'calls': report['measured_calls'], 'process_returncode': normal['returncode'],
                                 'native_ns_including_FFI': report['total_native_ns'], 'wall_ns': normal['wall_ns']}
    normal_streams = {}
    for label, expected in (('PROOF', 8709), ('EVAL', 1866)):
        status = read(label + '_NORMAL_STATUS_READ_RETURN.original.json')
        logs = read(label + '_NORMAL_LOGS_READ_RETURN.original.json')
        assert status['state'] == 'succeeded' and status['exit_code'] == 0
        assert status['output_complete'] is status['output_durable'] is True
        assert status['job_id'] == logs['job_id']
        sizes = []
        for stream_name, size in (('stdout', expected), ('stderr', 0)):
            stream = logs[stream_name]
            raw = bytes.fromhex(stream['bytes_hex'])
            assert raw == stream['text'].encode() and len(raw) == stream['size'] == stream['next_offset'] == size
            assert stream['offset'] == 0 and stream['eof'] is True
            sizes.append(size)
        normal_streams[label] = {'job_id': status['job_id'], 'streams': sizes, 'exit_code': 0}
    compressed = []
    for name in ('MEASUREMENTS.complete.json', 'FULL_COST_LEDGER.complete.json'):
        raw = (HERE / name).read_bytes()
        packed = gzip.compress(raw, compresslevel=9, mtime=0)
        assert gzip.decompress(packed) == raw
        with (HERE / (name + '.gz')).open('xb') as stream:
            stream.write(packed)
        compressed.append({'original': name, 'original_bytes': len(raw), 'original_sha256': hashlib.sha256(raw).hexdigest(),
                           'gzip': name + '.gz', 'gzip_bytes': len(packed), 'gzip_sha256': hashlib.sha256(packed).hexdigest()})
    actual_raw = (json.dumps(values, indent=2) + '\n').encode()
    with (HERE / 'ACTUAL_CASE_RETURN_WORDS.json').open('xb') as stream:
        stream.write(actual_raw)
    result = {'schema': 'ndu.q13.affine-v3.root-complete-readback.v1', 'status': 'PASS',
              'unique_frozen_cases': 188, 'actual_native_calls': 376, 'finite_reference_calls': 376,
              'all_native_and_reference_words_equal_original_frozen_expected': True,
              'exact_integer_transport_not_JS_Number': True, 'explicit_role_MAP_preserved': True,
              'cross_role_composition_edges_verified': False,
              'whole_24_context_4512_case_qualification_complete': False,
              'official_proof_outcome': proof['outcome'], 'official_obligations_satisfied': 5,
              'proof_elapsed_seconds': validation['elapsed_seconds'], 'proof_profile_unchanged': True,
              'native_children_reported': child_summaries, 'normal_complete_streams': normal_streams,
              'full_cost_ledger_entries': len(costs['entries']),
              'cost_entries_bound_to_this_context': sum(x['context_id'] == receipt['context']['id'] for x in costs['entries']),
              'unattributed_entries_not_claimed_as_this_candidate': True,
              'external_costs_complete': False, 'net_optimization_benefit_proved': False,
              'adopted': False, 'first_bad_baseline_native_request_rejection_preserved': True,
              'artifact_pins': pins, 'lossless_compressed_originals': compressed,
              'new_scientific_calls_in_readback': 0}
    with (HERE / 'ROOT_COMPLETE_READBACK.json').open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
