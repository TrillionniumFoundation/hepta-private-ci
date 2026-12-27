"""Final source/JSON ABI inspection only; no candidate import or function call."""
import ast
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SOURCE = HERE / 'consumer_source/frozen_source'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def tool(raw):
    value = json.loads(raw)
    if 'content' in value:
        if value.get('isError'):
            raise ValueError('Tool error')
        value = value.get('structuredContent') or json.loads(value['content'][0]['text'])
    return value


def main():
    checks = []

    def check(label, result):
        checks.append({'label': label, 'passed': bool(result)})
        if not result:
            raise ValueError(label)

    mf_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    files = json.loads(mf_raw)['files']
    check('247_source_members_within_inherited256', len(files) == 247 and len(files) <= 256)
    for name, expected in files.items():
        check('member:' + name, pin((SOURCE / name).read_bytes()) == expected)
    policy = json.loads((SOURCE / 'WINDOW_RECOVERY_ACCEPTANCE.json').read_bytes())
    for label, value in policy['normals'].items():
        raw = {key: (SOURCE / record['name']).read_bytes() for key, record in value['records'].items()}
        request = json.loads(raw['request'])
        start, status, logs = (tool(raw[key]) for key in ('start', 'status', 'logs'))
        check(label + ':complete_identity', start['job']['id'] == status['job_id'] == logs['job_id'] == value['job_id']
              and request['idempotency_key'] == value['normal_key'] and request == value['request'])
        check(label + ':successful_terminal', status['state'] == 'succeeded' and status['exit_code'] == 0
              and start['launch']['ok'] is True)
        check(label + ':request_start', all(start['job'][key] == request[key]
              for key in ('host', 'executable', 'args', 'cwd', 'idempotency_key')))
        check(label + ':complete_flags', all(status[key] is True
              for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
              and all(status[key] is False for key in ('automatic_retry', 'timed_out', 'cancelled')))
        for stream in ('stdout', 'stderr'):
            item = logs[stream]
            body = bytes.fromhex(item['bytes_hex'])
            check(label + ':stream:' + stream, item['offset'] == 0 and item['eof'] is True
                  and item['next_offset'] == item['size'] == len(body) and item['text'].encode() == body
                  and status['log_bytes'][stream] == {'seen': len(body), 'stored': len(body)}
                  and status['log_errors'][stream] is None and status['log_synced'][stream] is True
                  and status['log_truncated'][stream] is False)
    producer = ast.parse((SOURCE / 'dependencies/window_recovery/source/recovery_lineage.py').read_bytes())
    consumer = ast.parse((SOURCE / 'source/n7_recovered_windows.py').read_bytes())
    producer_fn = next(x for x in producer.body if isinstance(x, ast.FunctionDef) and x.name == 'admit_recovery')
    returned = next(x.value for x in ast.walk(producer_fn) if isinstance(x, ast.Return) and isinstance(x.value, ast.Dict))
    expected = next(x.value for x in ast.walk(consumer) if isinstance(x, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == 'expected_admission' for t in x.targets))
    keyset = lambda node: {x.value for x in node.keys if isinstance(x, ast.Constant)}
    check('recovery_admission_exact_key_ABI', keyset(returned) == keyset(expected))
    readback = ast.parse((SOURCE / 'dependencies/window_recovery/source/pp_readback.py').read_bytes())
    readback_fn = next(x for x in readback.body if isinstance(x, ast.FunctionDef) and x.name == 'verify_window')
    return_tuple = next(x.value for x in ast.walk(readback_fn)
                        if isinstance(x, ast.Return) and isinstance(x.value, ast.Tuple))
    check('seven_check_field_ABI', keyset(return_tuple.elts[1]) == {
        'all_typed_captures', 'codec_request_return_pairs', 'observed_payloads', 'target_payloads',
        'operator_retained_private_bytes_read', 'new_model_decoder_target_source_calls'})
    source_plan = json.loads((SOURCE / 'PLAN.json').read_bytes())
    old_plan = json.loads((BASE / 'root_n7_cpu_port_v1/candidate_v2/frozen_source/PLAN.json').read_bytes())
    for stage in source_plan['stages']:
        a, b = dict(source_plan['stages'][stage]), dict(old_plan['stages'][stage])
        a.pop('normal_key'); b.pop('normal_key')
        check('same_stage_budget:' + stage, a == b)
    cpu_root = BASE / 'root_n7_select_actual_v1/cpu28_actual'
    cpu = json.loads((cpu_root / 'CPU_PROFILE_RECEIPT.json').read_bytes())
    check('CPU_failure_remains_failure', cpu['passed'] is False and cpu['scientific_archive'] is None
          and cpu['process']['child_exit_code'] is None and cpu['process']['error']['type'] == 'FileNotFoundError')
    staging = json.loads((cpu_root / 'PUBLIC_STAGING_RESULT.json').read_bytes())
    collect = json.loads((cpu_root / 'COLLECT_ADMISSION.json').read_bytes())
    phase = policy['phases']['collect']
    check('existing_collect_admission_same_archive', {k: collect['archive'][k] for k in ('bytes', 'sha256')} == phase['archive'])
    check('existing_collect_admission_same_source_after', collect['source_after'] == {
        'source_manifest_sha256': policy['recovery_source_sha256'],
        'files': json.loads((SOURCE / 'dependencies/window_recovery/SOURCE_MANIFEST.json').read_bytes())['files'],
        'unchanged': True})
    check('existing_staging28_not_encoder_success', staging['passed'] is True and staging['model_forward_calls'] == 0
          and staging['private_target_payloads_transferred'] == 0
          and len([name for name in staging['files'] if name.startswith('observed/')]) == 28)
    check('same_actual_staging_plan', staging['preparation_plan_identity'] == json.loads(
        (SOURCE / policy['plan']['name']).read_bytes())['identity'])
    result = {'schema': 'repo-audit.n7-recovery-source-ABI-inspection.v1', 'passed_in_stated_scope': True,
              'source_manifest': pin(mf_raw), 'checks': checks,
              'candidate_functions_imported_or_called': 0, 'new_science_or_fixture_runs': 0,
              'runtime_source_amendment_candidate_not_yet_executed': True,
              'full_collect_runtime_gate_remains_to_be_exercised_by_authorized_consumer': True,
              'CPU_actual_success_still_missing': True}
    raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    path = HERE / 'SOURCE_ABI_REVIEW.json'
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    check('report_complete_readback', path.read_bytes() == raw)
    print(json.dumps({'report': pin(raw), 'saved_checks': len(result['checks']) - 1,
                      'candidate_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
