"""Audit retained receipt bytes only; never execute the mathematical witness."""
from pathlib import Path
from fractions import Fraction
import base64, hashlib, json

ROOT = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()
read = lambda n: json.loads((ROOT / n).read_bytes())


def command(stage, name):
    raw = read(name)
    assert not raw.get('isError')
    page = json.loads(next(x['text'] for x in raw['content'] if x['type'] == 'text'))
    b = bytes.fromhex(page['bytes_hex'])
    assert sha(b) == page['chunk_sha256'] and b.decode() == page['text']
    assert page['offset'] == 0 and page['next_offset'] == len(b)
    assert page['output_complete'] and page['status']['exit_code'] == 0
    assert page['status']['capture_error'] is None
    receipt = json.loads(b)
    assert receipt['exit_code'] == 0 and receipt['stderr'] == ''
    for stream in ('stdout', 'stderr'):
        assert sha(receipt[stream].encode()) == receipt[stream + '_sha256']
    assert receipt['stdout'].encode() == (ROOT / (stage + '_CLI_STDOUT.json')).read_bytes()
    cli = json.loads(receipt['stdout'])
    assert cli['ok'] is True
    return receipt, cli['result']


def main():
    p = read('PROTOCOL_FROZEN.json')
    assert sha((ROOT / 'PROTOCOL_FROZEN.json').read_bytes()) == '207df83487f0bb4892d136bf364b580974b956426f7cf8f820bc71bf5a39733d'
    for name, expected in p['source_code_sha256s'].items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    assert sha((ROOT / 'STATIC_REVIEW_HIA_RUNTIME.json').read_bytes()) == p['static_review_sha256']
    for name, size_key, sha_key in [('WITNESS.private.zip', 'witness_bytes', 'witness_sha256'), ('COLAB_SOURCE.private.py', 'source_bytes', 'source_sha256')]:
        if (ROOT / name).exists():
            b = (ROOT / name).read_bytes()
            assert len(b) == p[size_key] and sha(b) == p[sha_key]
    commands = {}
    for stage, page in [('PLAN', 'PLAN_TERMINAL_REPLY_2.json'), ('EXECUTE', 'EXECUTE_OBSERVATION_1.json'), ('COLLECT', 'COLLECT_OBSERVATION_2.json')]:
        receipt, job = command(stage, page)
        assert job['request_id'] == p['request_id']
        assert job['provider'] == 'colab' and job['account'] == 'qiqian'
        assert job['intent']['source_sha256'] == p['source_sha256']
        assert job['intent']['timeout'] == 180 and job['intent']['accelerator'] == 'cpu'
        commands[stage] = (receipt, job)
    plan, execute, collect = [commands[x][1] for x in ('PLAN', 'EXECUTE', 'COLLECT')]
    assert plan['state'] == 'PLANNED' and not plan['effects']
    assert len({x['digest'] for x in (plan, execute, collect)}) == 1
    assert execute['state'] == 'REMOTE_TERMINAL' and collect['state'] == 'COLLECTED'
    assert execute['adapter_job_id'] == collect['adapter_job_id']
    run = collect['receipts']['run']; bind = collect['receipts']['bind']; release = collect['receipts']['release']
    assert run['state'] == 'succeeded' and run['cloud_execution_stopped'] is True
    assert run['submit_attempts'] == bind['runtime_submit_attempts'] == bind['kernel_submit_attempts'] == 1
    assert run['code_sha256'] == p['source_sha256'] and bind['actual_spec']['accelerator'] == 'NONE'
    assert release['phase'] == 'released' and release['release_submit_attempts'] == 1
    assert run['endpoint'] == bind['endpoint'] == release['endpoint']
    assert run['kernel_id'] == bind['kernel_id'] == release['kernel_id']
    assert collect['lease_until'] == 0 and collect['outputs']['missing_expected_artifacts'] == []
    for stream, pin in collect['outputs']['logs'].items():
        raw = read(stream.upper() + '_TRANSFER.json')
        assert not raw.get('isError')
        t = json.loads(next(x['text'] for x in raw['content'] if x['type'] == 'text'))
        b = base64.b64decode(t['data_base64'], validate=True)
        assert t['offset'] == 0 and t['next_offset'] == len(b) and t['eof']
        assert t['size'] == len(b) == pin['bytes'] and sha(b) == t['chunk_sha256'] == pin['sha256']
        assert b == (ROOT / ('COLAB_' + stream + '.log')).read_bytes() and pin['complete']
    receipt = json.loads((ROOT / 'COLAB_stdout.log').read_bytes())
    assert receipt == read('COLAB_VERIFICATION_RECEIPT.json')
    v = receipt['verification']
    inner = (json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    assert len(inner) == receipt['stdout_bytes'] and sha(inner) == receipt['stdout_sha256']
    assert receipt['passed'] and v['passed'] and all(v['gates'].values())
    assert receipt['exit_code'] == 0 and not receipt['timed_out'] and receipt['verification_attempts'] == 1
    assert receipt['witness_sha256'] == v['witness_sha256'] == p['witness_sha256']
    assert receipt['verifier_sha256'] == p['verifier_sha256']
    assert v['input_hashes'] == {k: x['sha256'] for k, x in p['input_files'].items()}
    assert v['cpu_affinity'] == [receipt['requested_cpu']]
    assert v['rlimit_cpu'] == [120, 120] and v['rlimit_as'] == [536870912, 536870912]
    assert v['rlimit_fsize'] == [131072, 131072] and v['isolated'] == v['no_site'] == 1
    assert receipt['wall_seconds'] <= 180 and not v['numerical_packages_imported']
    for key in ('optimizer_calls', 'model_forward_calls', 'target_backward_calls', 'policy_value_evaluations', 'new_candidates', 'weight_writes'):
        assert v[key] == 0
    assert v['groups'] == 272 and v['score_comparisons'] + v['fixed_B_trust_inequalities'] + v['radius_constraints'] == 1526
    assert all(v['published_exact_matches'].values())
    rational = lambda name: Fraction(*[int(x, 16) for x in v[name]['exact']])
    assert rational('Q_upper_bound') - rational('Q_lower_bound') == rational('Q_optimality_gap') >= 0
    assert v['F32_original_SM_status'] == 'INFEASIBLE_CERTIFIED' and v['F32_original_SM_certified_violation_count'] > 0
    assert not v['F32_original_SM_primal'] and v['F32_stored_H_DM_primal']
    result = {'schema': 'hepta.Q147.colab_retained_receipts_audit.v1', 'passed': True,
        'scope': 'retained byte identities and reported result consistency; no scientific witness executed by this audit',
        'scientific_witness_invocations_by_this_script': 0, 'request_id': p['request_id'],
        'source_sha256': p['source_sha256'], 'provider': 'colab', 'account': 'qiqian',
        'job_id': collect['adapter_job_id'], 'runtime_endpoint': run['endpoint'], 'kernel_id': run['kernel_id'],
        'provider_state': run['state'], 'router_state': collect['state'], 'release_phase': release['phase'],
        'verification_wall_seconds': v['wall_seconds'], 'supervisor_wall_seconds': receipt['wall_seconds'],
        'execute_command_wall_seconds': commands['EXECUTE'][0]['wall_seconds'],
        'maxrss_kib_measured': v['maxrss_kib'], 'F32_original_SM_certified_violation_count': v['F32_original_SM_certified_violation_count'],
        'Q_gap': v['Q_optimality_gap'], 'candidate_adoption_unchanged': 'REJECTED; retain BP4'}
    (ROOT / 'RETAINED_RECEIPTS_AUDIT.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
