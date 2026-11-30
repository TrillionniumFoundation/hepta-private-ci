"""Fail closed until the current scientific protocol and GPU profile are frozen."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time

ROOT = Path(__file__).resolve().parent


def exact_file(path, expected, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError('bounded regular complete input')
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
        raise ValueError('input changed during whole read')
    if len(raw) > cap or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('whole input SHA differs')
    return raw


def admit(config):
    if config.get('schema') != 'hepta-scalenet-owned-execution-v1' or config.get('phase') not in ('A', 'B') or config.get('arm') not in ('full', 'noprice'):
        raise ValueError('fixed phase and parent execution')
    raw = exact_file(config['protocol_path'], config['protocol_sha256'], 1 << 20)
    p = json.loads(raw)
    if (p.get('schema') != 'hepta-current-scalenet-owned-study-v1'
            or p.get('status') != 'FROZEN' or type(p.get('science_profile')) is not dict
            or type(p.get('external_runtime_qualification')) is not dict
            or p.get('all_source_and_control_readback_complete') is not True):
        raise ValueError('frozen source closure, numerical smoke and outer runtime qualification required')
    runtime = p['external_runtime_qualification']
    for name in ('whole_input_smoke_sha256', 'gpu_environment_smoke_sha256',
                 'owned_supervisor_source_sha256', 'runtime_source_manifest_sha256'):
        value = runtime.get(name)
        if type(value) is not str or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
            raise ValueError('complete original external runtime qualification: ' + name)
    if runtime.get('actual_smokes_completed') is not True:
        raise ValueError('actual whole-input and GPU smokes required')
    files = p['source_files']
    if not files or 'entry.py' not in files or 'study.py' not in files:
        raise ValueError('complete scientific source closure')
    for name, item in files.items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or str(relative) != name:
            raise ValueError('bounded original source path')
        value = exact_file(ROOT / relative, item['sha256'], 1 << 20)
        if len(value) != item['bytes']:
            raise ValueError('whole scientific source extent')
    if p.get('phase_limits') != dict(soft_cpu_seconds=3000, soft_wall_seconds=3000,
            required_outer_hard_wall_seconds=3300, required_outer_job_seconds=3600):
        raise ValueError('fixed original research-profile budget and cleanup reserve')
    return p


def execute(config):
    whole_cpu, whole_wall = time.process_time(), time.monotonic()
    protocol = admit(config)
    import science_profile
    actual = science_profile.configure_and_read()
    if actual != protocol['science_profile']:
        raise ValueError('actual science profile differs from the independent frozen GPU smoke')
    import owned_io as IO
    import study
    store = IO.Store(config['output_path'])
    store.json('PROTOCOL_USED.json', protocol)
    store.json('NUMERIC_PROFILE.json', actual)
    store.json('EXECUTION_INPUT_PINS.json', dict(phase=config['phase'], arm=config['arm'],
        protocol_sha256=config['protocol_sha256'],
        parents={k: {field: value for field, value in row.items() if field.endswith('_pin')}
                 for k, row in config.get('parents', {}).items()},
        external_owner_and_private_input_transport_verified_here=False))
    budget = IO.Budget(store, 3000, 3000, origins=(whole_cpu, whole_wall))
    instance, result, error = None, None, None
    try:
        budget()
        instance = study.Study(config, protocol, store, budget)
        result = instance.phase_a() if config['phase'] == 'A' else instance.phase_b()
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc)[:512])
        store.event('STUDY_FAILED', dict(error=error, phases=budget.all_work,
            incomplete_or_unresolved_work_is_not_zero=True))
    finally:
        if instance is not None:
            try:
                instance.close()
            except BaseException as exc:
                error = dict(type=type(exc).__name__, message=str(exc)[:512], phase='close')
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report = dict(schema='hepta-scalenet-owned-phase-result-v1',
            status='COMPLETED' if error is None and result is not None else 'FAILED',
            phase=config['phase'], arm=config['arm'], result=result, error=error,
            phases=budget.all_work, artifact_encoding=store.encoding_work,
            entry_cpu_seconds=time.process_time()-whole_cpu,
            entry_wall_seconds=time.monotonic()-whole_wall,
            process_cpu_seconds=usage.ru_utime+usage.ru_stime, peak_rss_kib=usage.ru_maxrss,
            timing_excludes_final_report_and_packaging=True,
            outer_whole_process_ledger_required=True,
            actual_provider_release_or_whole_fetch_verified_here=False,
            fresh_independent_confirmation=False, production_adoption=False)
        store.json('RESULT.json', report)
    packs = []
    for bucket in ('weights', 'causal', 'observations'):
        packs.append(store.pack(bucket))
    packaging_error = None
    try:
        budget()
    except TimeoutError as exc:
        packaging_error = dict(type=type(exc).__name__, phase='whole-entry-through-packaging-budget')
    final = dict(schema='hepta-scalenet-owned-phase-completion-v1',
        status=report['status'] if packaging_error is None else 'FAILED',
        phase=config['phase'], arm=config['arm'],
        packs=packs, entry_through_packaging_cpu_seconds=time.process_time()-whole_cpu,
        entry_through_packaging_wall_seconds=time.monotonic()-whole_wall,
        science_result_pin=IO.pin(store.read('RESULT.json')),
        soft_budget_satisfied=packaging_error is None, packaging_error=packaging_error,
        outer_terminal_process_cleanup_fetch_and_release_required=True,
        parent_completion_is_not_an_external_owner_success_receipt=True,
        production_adoption=False)
    # This receipt lives beside, rather than recursively inside, its three packs.
    store.json('PACKS.json', final)
    # A late failure leaves the original receipt plus the real nonzero terminal
    # process result. The enclosing owner must authenticate that terminal result
    # before allowing a subsequent phase to consume these artifacts.
    try:
        budget()
    except TimeoutError:
        print(json.dumps(dict(status='FAILED', phase=config['phase'], arm=config['arm'],
            reason='final-receipt-budget', original_packs_preserved=True), sort_keys=True))
        return 1
    print(json.dumps(final, sort_keys=True, allow_nan=False))
    return 0 if final['status'] == 'COMPLETED' else 1


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('entry.py OWNED_CONFIG_PATH EXPECTED_CONFIG_SHA256')
    config = json.loads(exact_file(sys.argv[1], sys.argv[2], 1 << 20))
    raise SystemExit(execute(config))
