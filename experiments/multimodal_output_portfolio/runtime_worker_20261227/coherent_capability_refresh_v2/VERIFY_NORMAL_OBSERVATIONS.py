"""Verify four saved readonly operator observations; never call a service."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
BIND = ROOT.parent / 'repo_audit_colab_current_binding_v1'
CHECKS = []


def identity(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def tool(path):
    value = json.loads(path.read_text())
    if value.get('isError'):
        raise ValueError('saved tool error: ' + str(path))
    result = value.get('structuredContent')
    if result is not None:
        return result
    rows = [c['text'] for c in value['content'] if c.get('type') == 'text']
    if len(rows) != 1:
        raise ValueError('one original text result required')
    return json.loads(rows[0])


def need(name, actual, expected=True):
    CHECKS.append(dict(name=name, actual=actual, expected=expected, passed=actual == expected))


rows = []
fixed = [
    ('colab', ROOT / 'colab', 'stdout.original.json', '1a2b6d5df3c-d253-3c70b'),
    ('kaggle', ROOT / 'kaggle', 'stdout.original.json', '1a2b6d5ef18-d253-3c70c'),
    ('inventory', BIND / 'inventory', 'stdout.original.txt', '1a2b6da86ac-d253-3c7a5'),
    ('manage_help', BIND / 'manage_help', 'stdout.original.txt', '1a2b6da8ec2-d253-3c7ac'),
]
for role, folder, stdout_file, job in fixed:
    request = json.loads((folder / 'REQUEST.json').read_text())
    start = tool(folder / 'START.tool.json')
    status = tool(folder / 'STATUS.tool.json')
    logs = tool(folder / 'LOGS.tool.json')
    need(role + '.start_job', start['job']['id'], job)
    need(role + '.status_job', status['job_id'], job)
    need(role + '.logs_job', logs['job_id'], job)
    for k in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
        need(role + '.exact_request.' + k, start['job'][k], request[k])
    need(role + '.state', status['state'], 'succeeded')
    need(role + '.exit', status['exit_code'], 0)
    for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        need(role + '.' + k, status[k])
    for k in ('automatic_retry', 'cancelled', 'timed_out'):
        need(role + '.' + k, status[k], False)
    for stream in ('stdout', 'stderr'):
        entry = logs[stream]
        raw = bytes.fromhex(entry['bytes_hex'])
        need(role + '.' + stream + '.offset', entry['offset'], 0)
        need(role + '.' + stream + '.eof', entry['eof'])
        for k in ('size', 'next_offset'):
            need(role + '.' + stream + '.' + k, entry[k], len(raw))
        for k in ('seen', 'stored'):
            need(role + '.' + stream + '.normal_' + k, status['log_bytes'][stream][k], len(raw))
        need(role + '.' + stream + '.synced', status['log_synced'][stream])
        need(role + '.' + stream + '.not_truncated', status['log_truncated'][stream], False)
        need(role + '.' + stream + '.no_error', status['log_errors'][stream], None)
        if stream == 'stdout':
            need(role + '.stdout_exact_original', raw == (folder / stdout_file).read_bytes())
        else:
            need(role + '.stderr_empty', len(raw), 0)
    rows.append(dict(role=role, job_id=job, request=request, request_digest=start['job']['request_digest'],
        normal=dict(state=status['state'], exit_code=status['exit_code'], complete=status['output_complete'],
            durable=status['output_durable'], log_bytes=status['log_bytes']),
        originals=[identity(folder / n) for n in ('REQUEST.json', 'START.tool.json', 'STATUS.tool.json', 'LOGS.tool.json', stdout_file)]))

colab = json.loads((ROOT / 'colab/stdout.original.json').read_text())['result']['candidates'][0]
kaggle = json.loads((ROOT / 'kaggle/stdout.original.json').read_text())['result']['candidates'][0]
inventory = json.loads((BIND / 'inventory/stdout.original.txt').read_text())
need('colab.account', colab['account'], 'qiqian')
need('colab.authenticated', colab['authenticated'])
need('colab.initial_blocker', colab['blockers'], ['EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING'])
need('colab.initial_runtime_count', colab['active_runtime_count'], 1)
need('colab.T4_eligible', colab['resource']['eligible'])
need('colab.ready', colab['ready'], False)
need('kaggle.account', kaggle['account'], 'qiqian')
need('kaggle.blocker', kaggle['blockers'], ['HTTP_ERROR'])
need('kaggle.ready', kaggle['ready'], False)
need('inventory.later_no_runtime', inventory['assignments']['runtimes'], [])
need('inventory.count', inventory['consumption']['assignments_count'], 0)
need('inventory.T4_standard_eligible', any(x['accelerator'] == 'T4' and x['shape'] == 'STANDARD' and x['eligible'] for x in inventory['eligibility']['runtime_specs']))
result = dict(schema='repo-audit.saved-readonly-cloud-observations.v1',
    passed=all(c['passed'] for c in CHECKS), check_count=len(CHECKS), checks=CHECKS, observations=rows,
    interpretation=dict(colab_initial_observed_at=colab['observed_at'],
        colab_inventory_observed_at=inventory['observed_at'],
        runtime_identity_available_for_safe_binding=False,
        cause_of_assignment_change='UNKNOWN; no inference from the two observations',
        existing_runtime_binding_performed=False, allocation_performed=False,
        account_switches=0, credential_body_reads=0, scientific_calls=0,
        future_allocation_guaranteed=False),
    limitations=['Readonly current observations, not a training launch or native environment qualification.',
        'Raw operator inventory includes account metadata; this summary omits email and contains no credentials.'])
out = ROOT / 'NORMAL_OBSERVATION_REVIEW.json'
with out.open('x') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
    f.write('\n')
print(json.dumps(dict(passed=result['passed'], checks=len(CHECKS), result=identity(out), failures=[c for c in CHECKS if not c['passed']])))
