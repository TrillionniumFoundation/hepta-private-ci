"""Rebuild admission only from original CLI outputs and all fetched bytes.

Called by the authenticated private controller. Pure consistency is not a
provider signature; source custody and CLI provenance are checked by its owner.
"""
import json
from pathlib import Path

import controller_io as C

IDENTITY = ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')
PACK_NAMES = ('WEIGHTS.zip', 'CAUSAL.zip', 'OBSERVATIONS.zip')
DECLARED = tuple('science/' + n for n in PACK_NAMES) + (
    'science/PACKS.json', 'owner/OWNED_LAUNCH.json', 'owner/OWNED_FINAL.json')
ALL = DECLARED + ('INPUT_RECEIPT.json', 'stdout', 'stderr')


def official_canonical(value):
    # Exact Runtime244 remote_runner.atomic_json encoding: UTF8, no final LF.
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def identity(value):
    return {k: value[k] for k in IDENTITY}


def successful_status(value, job):
    cloud = value.get('cloud_receipt') or {}
    if (any(value.get(k) != job[k] or cloud.get(k) != job[k] for k in IDENTITY)
            or value.get('code_sha256') != job['code_sha256']
            or value.get('state') != 'succeeded' or cloud.get('state') != 'succeeded'
            or type(value.get('submit_attempts')) is not int or value['submit_attempts'] != 1
            or type(cloud.get('exit_code')) is not int or cloud['exit_code'] != 0
            or value.get('local_only_cancel') is not False
            or value.get('cloud_execution_stopped') is not True
            or cloud.get('cloud_execution_stopped') is not True
            or cloud.get('cloud_process_group_alive') is not False
            or value.get('cloud_observation') != 'fresh' or value.get('refresh_error')):
        raise ValueError('original complete successful formal terminal required')


def manifest_bytes(status):
    value = dict(identity(status), entries=status['artifacts'], errors=[])
    raw = official_canonical(value)
    expected = status['cloud_receipt']
    if (len(raw) != expected['artifact_manifest_size']
            or C.pin(raw)['sha256'] != expected['artifact_manifest_sha256']):
        raise ValueError('cannot reconstruct exact original canonical artifact manifest')
    return raw


def verify_owner(raw_launch, raw_final, expected, helpers):
    PA = helpers['parent_admission']
    launch, owner = C.strict_json(raw_launch), C.strict_json(raw_final)
    if (launch.get('schema') != 'hepta-scalenet-worker-launch-v1'
            or launch.get('request_sha256') != expected['owner_request_sha256']
            or launch.get('phase') != expected['phase'] or launch.get('arm') != expected['arm']
            or launch.get('protocol_sha256') != expected['science']['protocol_sha256']
            or launch.get('source_closure_sha256') != expected['science']['source_closure_sha256']
            or launch.get('runtime') != expected['runtime']
            or any(launch.get(k) != expected[k] for k in ('entry_pin','config_pin','python_executable_pin'))
            or launch.get('supervisor_source_sha256') != expected['runtime']['supervisor_source_sha256']
            or launch.get('limits') != PA.LIMITS):
        raise ValueError('actual original phase/arm/source/request owner launch')
    if (owner.get('schema') != 'hepta-scalenet-worker-final-v1'
            or owner.get('launch_pin') != C.pin(raw_launch)
            or owner.get('request_sha256') != expected['owner_request_sha256']
            or owner.get('status') != 'SUCCEEDED' or owner.get('worker_started') is not True
            or type(owner.get('worker_exit_code')) is not int or owner['worker_exit_code'] != 0
            or owner.get('worker_signal') is not None or owner.get('worker_reaped') is not True
            or owner.get('cleanup_certain') is not True or owner.get('scientific_cost_complete') is not True
            or owner.get('same_official_process_group') is not True
            or owner.get('unexpected_descendants') != [] or owner.get('errors') != []):
        raise ValueError('original worker nonzero/UNKNOWN/uncertain cleanup forbids continuation')
    cpu, wall = PA.number(owner['scientific_cpu_seconds']), PA.number(owner['scientific_wall_seconds'])
    rows = owner['waited_usage']
    if (len(rows) != 1 or rows[0]['pid'] != owner['worker_pid']
            or cpu != sum(PA.number(x['user_cpu_seconds'])+PA.number(x['system_cpu_seconds']) for x in rows)
            or cpu != owner['waited_cpu_seconds'] or cpu > 3000 or wall > 3300):
        raise ValueError('complete actual wait4 cost within the frozen worker limits')
    return owner


def phase_content(collected, expected, helpers):
    """Hash and decode all three original packs after complete formal fetching."""
    IO, S = helpers['owned_io'], helpers['selection']
    phase, arm, common = expected['phase'], expected['arm'], expected['science']
    paths, pins = collected['paths'], collected['file_pins']
    completion_raw = C.read(paths['science/PACKS.json'], pins['science/PACKS.json'])
    completion = C.strict_json(completion_raw)
    if (completion.get('schema') != 'hepta-scalenet-owned-phase-completion-v1'
            or completion.get('status') != 'COMPLETED' or completion.get('phase') != phase
            or completion.get('arm') != arm or completion.get('soft_budget_satisfied') is not True):
        raise ValueError('original inner phase completion is incomplete')
    committed = {x['path']: {k:x[k] for k in ('bytes','sha256')} for x in completion['packs']}
    if (len(completion['packs']) != 3 or set(committed) != set(PACK_NAMES)
            or any(committed[n] != pins['science/'+n] for n in PACK_NAMES)):
        raise ValueError('all three original whole fetched packs differ from completion')
    packs = {}
    try:
        for name in PACK_NAMES:
            packs[name] = IO.Pack(paths['science/'+name], pins['science/'+name], name[:-4].lower())
        obs = packs['OBSERVATIONS.zip']
        result_raw = obs.read('RESULT.json')
        result = C.strict_json(result_raw)
        if (completion['science_result_pin'] != C.pin(result_raw)
                or result.get('status') != 'COMPLETED' or result.get('phase') != phase
                or result.get('arm') != arm):
            raise ValueError('whole original science result and packaging do not agree')
        if phase == 'B':
            held = C.strict_json(obs.read('HELD_RESULTS.json'))
            if (obs.read('PARENT_ADMISSION.json') != expected['admission_raw']
                    or held['global_dev_barrier_sha256'] != expected['global_dev_barrier_sha256']
                    or held.get('arm') != arm or held.get('no_post_held_reselection') is not True
                    or set(held['results']) != set(expected['selected_labels']) or len(held['results']) != 23
                    or any(x.get('status') != 'COMPLETED' for x in held['results'].values())
                    or result['result']['selected_held_arms'] != 23):
                raise ValueError('original B results do not bind both A owners and all selected arms')
            return dict(result=result, completion=completion,
                        global_dev_barrier_sha256=held['global_dev_barrier_sha256'])
        seal = C.strict_json(obs.read('ALL_DEV_SEAL.json'))
        binding = dict(common, arm=arm, checkpoint_sha256=expected['checkpoint_sha256'])
        if (seal['bindings'] != binding or seal != S.seal(arm, seal['records'], binding, seal['work'])
                or result['result']['all_dev_seal_sha256'] != S.digest(seal)):
            raise ValueError('original A selection/source/checkpoint binding')
        selected = {label: dict(selected_dev_id=key,
            candidate_sha256=seal['records'][key]['candidate_sha256'],
            metric_sha256=seal['records'][key]['metric_sha256']) for label,key in seal['selected'].items()}
        content = dict(bindings=binding, completion_pin=C.pin(completion_raw), packs=committed,
            result_pin=C.pin(result_raw), all_dev_seal_sha256=S.digest(seal),
            selected_candidate_map_sha256=S.digest(selected))
        return dict(content=content, seal=seal, completion_raw=completion_raw, result=result)
    finally:
        for pack in packs.values():
            pack.close()


def make_admission(parents, science, runtime, helpers):
    """No B code can be built until this full original two-parent chain passes."""
    PA, S = helpers['parent_admission'], helpers['selection']
    barrier = S.global_seal({k:parents[k]['science']['seal'] for k in PA.ARMS})
    value = dict(schema='hepta-scalenet-parent-admission-v1', science=science, runtime=runtime,
        parents={k:parents[k]['admission_row'] for k in PA.ARMS},
        global_dev_barrier_sha256=S.digest(barrier))
    raw = PA.canonical(value)
    gate = PA.admit(raw, C.pin(raw)['sha256'], science, runtime)
    binding = PA.match_contents(gate, {k:parents[k]['science']['content'] for k in PA.ARMS},
                                S.digest(barrier))
    return dict(raw=raw, pin=C.pin(raw), barrier=barrier, binding=binding)
