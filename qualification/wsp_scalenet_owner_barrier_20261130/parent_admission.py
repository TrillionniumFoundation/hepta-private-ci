"""Consistency checks for a controller-authenticated two-parent admission.

This module cannot authenticate a provider or a caller. The trusted controller
must verify original official responses and complete local fetched files before
committing the exact admission SHA in the submitted Phase B code/config.
"""
import hashlib
import json
import math

ARMS = ('full', 'noprice')
IDENTITY = ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')
PACK_NAMES = ('WEIGHTS.zip', 'CAUSAL.zip', 'OBSERVATIONS.zip')
ARTIFACTS = tuple('science/' + n for n in PACK_NAMES) + (
    'science/PACKS.json', 'owner/OWNED_LAUNCH.json',
    'owner/OWNED_FINAL.json', 'INPUT_RECEIPT.json', 'stdout', 'stderr')
LIMITS = dict(soft_cpu_seconds=3000, hard_cpu_seconds=3300,
              hard_wall_seconds=3300, provider_wall_seconds=3600)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def digest(value):
    return pin(canonical(value))['sha256']


def input_digest(items):
    # Runtime244 hepta_colab.canonical; valid input fields are ASCII/int only.
    raw = json.dumps(items, ensure_ascii=False, sort_keys=True,
                     separators=(',', ':'), allow_nan=False).encode('utf-8')
    return pin(raw)['sha256']


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate JSON key')
            out[key] = value
        return out
    def constant(value):
        raise ValueError('nonfinite JSON constant: ' + value)
    result = json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    canonical(result)  # Also rejects overflowed finite-looking JSON numbers.
    return result


def checked_pin(value):
    if (type(value) is not dict or set(value) != {'bytes', 'sha256'}
            or type(value['bytes']) is not int or value['bytes'] < 0
            or type(value['sha256']) is not str or len(value['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in value['sha256'])):
        raise ValueError('complete whole-file commitment')
    return value


def document(value):
    """Original JSON UTF8 bytes, with their exact independently retained pin."""
    if type(value) is not dict or set(value) != {'raw_utf8', 'pin'}:
        raise ValueError('original response bytes required')
    raw = value['raw_utf8'].encode('utf-8')
    if len(raw) > 65536 or pin(raw) != checked_pin(value['pin']):
        raise ValueError('original response extent/hash')
    return strict_json(raw), raw


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError('known finite nonnegative observed cost')
    return value


def _identity(value, expected):
    if any(value.get(key) != expected[key] for key in IDENTITY):
        raise ValueError('original official job identity differs')


def admit(raw, expected_sha256, science, runtime):
    """Run before reading parent packs or preparing any HELD model.

science/runtime and expected_sha256 must come from the pinned B execution
configuration, which the trusted controller binds in the official submission.
They are not accepted from an arbitrary standalone admission file.
"""
    if (type(raw) is not bytes or len(raw) > 131072
            or pin(raw)['sha256'] != expected_sha256):
        raise ValueError('exact controller-committed inline admission')
    value = strict_json(raw)
    if canonical(value) != raw:
        raise ValueError('canonical inline admission bytes')
    if (value.get('schema') != 'hepta-scalenet-parent-admission-v1'
            or value.get('science') != science or value.get('runtime') != runtime
            or set(value.get('parents', {})) != set(ARMS)):
        raise ValueError('exact frozen scientific/runtime family and both parents')
    jobs, payloads, costs = set(), set(), {}
    for arm in ARMS:
        row = value['parents'][arm]
        expected = row['job_identity']
        if (set(expected) != set(IDENTITY)
                or any(type(expected[k]) is not str or not expected[k] for k in IDENTITY)):
            raise ValueError('complete original official job identity')
        status, _ = document(row['status'])
        manifest, manifest_raw = document(row['artifact_manifest'])
        launch, launch_raw = document(row['owner_launch'])
        owner, owner_raw = document(row['owner_final'])
        inputs, input_raw = document(row['input_receipt'])
        _identity(status, expected)
        _identity(manifest, expected)
        _identity(inputs, expected)
        cloud = status.get('cloud_receipt', {})
        _identity(cloud, expected)
        if (status.get('state') != 'succeeded' or type(status.get('submit_attempts')) is not int
                or status['submit_attempts'] != 1 or status.get('local_only_cancel') is not False
                or status.get('code_sha256') != row['code_sha256']
                or status.get('cloud_observation') != 'fresh' or status.get('refresh_error')
                or type(cloud.get('exit_code')) is not int or cloud['exit_code'] != 0
                or cloud.get('state') != 'succeeded'
                or cloud.get('cloud_execution_stopped') is not True
                or cloud.get('cloud_process_group_alive') is not False
                or status.get('cloud_execution_stopped') is not True):
            raise ValueError('original successful terminal observation required')
        if (cloud.get('artifact_manifest_size') != len(manifest_raw)
                or cloud.get('artifact_manifest_sha256') != pin(manifest_raw)['sha256']
                or manifest.get('errors') != [] or set(manifest.get('entries', {})) != set(ARTIFACTS)
                or status.get('artifacts') != manifest['entries']
                or set(row.get('fetches', {})) != set(ARTIFACTS)
                or set(row.get('fetched_file_pins', {})) != set(ARTIFACTS)):
            raise ValueError('complete original artifact manifest and fetch set')
        for name in ARTIFACTS:
            entry = manifest['entries'][name]
            actual = checked_pin(row['fetched_file_pins'][name])
            fetched, _ = document(row['fetches'][name])
            if (actual != dict(bytes=entry['size'], sha256=entry['sha256'])
                    or fetched.get('job_id') != expected['job_id']
                    or fetched.get('artifact') != name or fetched.get('verified') is not True
                    or fetched.get('size') != actual['bytes']
                    or fetched.get('sha256') != actual['sha256']):
                raise ValueError('original whole fetch and independently hashed file: ' + name)
        for name, data in (('owner/OWNED_LAUNCH.json', launch_raw),
                           ('owner/OWNED_FINAL.json', owner_raw), ('INPUT_RECEIPT.json', input_raw)):
            if pin(data) != row['fetched_file_pins'][name]:
                raise ValueError('original fetched owner/input receipt bytes')
        if (inputs.get('schema') != 'hepta-whole-inputs-v1' or inputs.get('complete') is not True
                or inputs.get('phase') != 'before_user_child'
                or inputs.get('user_code_started') is not False
                or inputs.get('inputs_sha256') != status.get('inputs_sha256')
                or input_digest(inputs.get('files')) != inputs.get('inputs_sha256')
                or inputs.get('files') != status.get('inputs')):
            raise ValueError('formal complete whole-input staging before child')
        if (launch.get('schema') != 'hepta-scalenet-worker-launch-v1'
                or launch.get('request_sha256') != row['owner_request_sha256']
                or launch.get('phase') != 'A' or launch.get('arm') != arm
                or launch.get('protocol_sha256') != science['protocol_sha256']
                or launch.get('source_closure_sha256') != science['source_closure_sha256']
                or launch.get('supervisor_source_sha256') != runtime['supervisor_source_sha256']
                or launch.get('runtime') != runtime
                or launch.get('limits') != LIMITS):
            raise ValueError('exact original owner launch/source/request')
        if (owner.get('schema') != 'hepta-scalenet-worker-final-v1'
                or owner.get('launch_pin') != pin(launch_raw)
                or owner.get('request_sha256') != row['owner_request_sha256']
                or owner.get('status') != 'SUCCEEDED' or owner.get('worker_started') is not True
                or type(owner.get('worker_exit_code')) is not int or owner['worker_exit_code'] != 0
                or owner.get('worker_signal') is not None or owner.get('worker_reaped') is not True
                or owner.get('cleanup_certain') is not True
                or owner.get('scientific_cost_complete') is not True
                or owner.get('same_official_process_group') is not True
                or owner.get('unexpected_descendants') != [] or owner.get('errors') != []):
            raise ValueError('successful qualified worker owner with complete waited cost')
        cpu = number(owner['scientific_cpu_seconds'])
        wall = number(owner['scientific_wall_seconds'])
        observed_cpu = sum(number(x['user_cpu_seconds']) + number(x['system_cpu_seconds'])
                           for x in owner['waited_usage'])
        if (cpu != observed_cpu or cpu != owner.get('waited_cpu_seconds')
                or len(owner['waited_usage']) != 1
                or owner['waited_usage'][0]['pid'] != owner.get('worker_pid')):
            raise ValueError('original complete wait4 record and reported cost disagree')
        if cpu > LIMITS['soft_cpu_seconds'] or wall > LIMITS['hard_wall_seconds']:
            raise ValueError('actual complete worker cost exceeds frozen phase bound')
        content = row['content']
        if (content['completion_pin'] != row['fetched_file_pins']['science/PACKS.json']
                or any(content['packs'][n] != row['fetched_file_pins']['science/' + n] for n in PACK_NAMES)
                or content['bindings']['arm'] != arm
                or any(content['bindings'][k] != science[k] for k in science)):
            raise ValueError('external whole artifacts bind the original scientific family')
        costs[arm] = dict(scientific_cpu_seconds=cpu, scientific_wall_seconds=wall,
                         original_owner_final_pin=pin(owner_raw))
        jobs.add(expected['job_id'])
        payloads.add(expected['payload_sha256'])
    if len(jobs) != 2 or len(payloads) != 2:
        raise ValueError('two distinct original Phase A executions')
    return dict(admission=value, admission_sha256=expected_sha256, costs=costs,
                provider_authentication_established_here=False,
                authority_scope='Trusted controller original official observations; local consistency only')


def match_contents(gate, observed_parents, global_dev_barrier_sha256):
    """After existing full-pack/selection verification, before global_dev_gate."""
    value = gate['admission']
    if (set(observed_parents) != set(ARMS)
            or any(observed_parents[k] != value['parents'][k]['content'] for k in ARMS)
            or global_dev_barrier_sha256 != value['global_dev_barrier_sha256']):
        raise ValueError('actual input packs, original candidates or both-parent DEV barrier differ')
    return dict(admission_sha256=gate['admission_sha256'],
                global_dev_barrier_sha256=global_dev_barrier_sha256,
                full_parent_inputs_and_candidates_equal=True,
                provider_authentication_established_here=False)
