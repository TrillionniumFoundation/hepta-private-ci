"""Once-only sequential local audits of frozen a01..a19. Never calls a provider."""
from collections import Counter
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import migration_common_ordered as m
import verify_local_ordered as v
from prechild_failure_boundary import verify as verify_prechild_failure


def bounds():
    resource.setrlimit(resource.RLIMIT_CPU, (90, 91))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))


def used_bytes():
    return m.owned_bytes()


def child(row, original, official):
    job, payload, _identity = v.prepared_slot(row, original, official)
    m.need(not (job / 'CHILD_START.json').exists() and not (job / 'CHILD_END.json').exists(),
           'new explicitly named local slot only')
    argv = ['/usr/bin/timeout', '--signal=KILL', '60s', '/usr/bin/python3',
            '-I', '-B', str(job / 'bootstrap.py'), str(job / 'code.py')]
    start_record = dict(local_execution_id=row['local_execution_id'], scientific_batch_id=row['scientific_batch_id'],
        argv=argv, cwd=str(job / 'work'), time=time.time(), before_inputs_verified=True, retry_count=0,
        parent_pid=os.getpid(), official_provider_execute_called=False,
        local_source_and_input_checks_do_not_claim_cloud_authentication=True)
    start_pin = m.create(job / 'CHILD_START.json', m.jb(start_record))
    wall, cpu = time.monotonic(), time.process_time()
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    timed_out = False
    with (job / 'stdout.log').open('xb') as stdout, (job / 'stderr.log').open('xb') as stderr:
        process = subprocess.Popen(argv, cwd=job / 'work', stdin=subprocess.DEVNULL,
                                   stdout=stdout, stderr=stderr, start_new_session=True)
        pid_pin = m.create(job / 'CHILD_PID.json', m.jb(dict(local_execution_id=row['local_execution_id'],
                 supervisor_pid=process.pid, process_group_id=process.pid, start=start_pin,
                 observed_at=time.time())))
        try:
            code = process.wait(timeout=65)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            code = process.wait(timeout=5)
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    try:
        os.killpg(process.pid, 0)
        group_absent = False
    except ProcessLookupError:
        group_absent = True
    after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = dict(local_execution_id=row['local_execution_id'], start=start_pin,
        pid_record=pid_pin,
        supervisor_pid=process.pid, process_returned=True, returncode=code,
        parent_timeout_guard_triggered=timed_out, process_group_absent_after_wait=group_absent,
        wall_seconds=time.monotonic()-wall, parent_CPU_seconds=time.process_time()-cpu,
        waited_children_user_CPU_delta=after_usage.ru_utime-before_usage.ru_utime,
        waited_children_system_CPU_delta=after_usage.ru_stime-before_usage.ru_stime,
        stdout=m.pin(m.read(job / 'stdout.log', 4 << 20)),
        stderr=m.pin(m.read(job / 'stderr.log', 4 << 20)),
        private_inputs_unchanged_after_child=False, limits_are_not_measured_total_CPU=True)
    m.create(job / 'CHILD_WAIT.json', m.jb(record))
    if code == 0 and not timed_out and group_absent:
        official.verify_inputs(payload, job / 'inputs')
        v.prepared_slot(row, original, official)
        record['private_inputs_unchanged_after_child'] = True
        record['after_attestation'] = m.create(job / 'AFTER_ATTESTATION.json',
            official.canonical(official.attestation(payload, job / 'inputs', after=True)))
        record['resources'] = m.pin(m.read(job / 'work' / official.RESOURCE_ATTESTATION, 65536))
        record['result'] = m.pin(m.read(job / 'work' / 'FIXED_C_RESULT.zip', 4 << 20))
    m.create(job / 'CHILD_END.json', m.jb(record))
    m.need(code == 0 and not timed_out and group_absent and record['private_inputs_unchanged_after_child'],
           'local child failure/unknown stops remaining slots without retry')
    return record


def main():
    bounds()
    os.umask(0o077)
    start, cpu = time.monotonic(), time.process_time()
    protocol, protocol_raw, ready = m.frozen_protocol()
    boundary = verify_prechild_failure(m, protocol, ready)
    run = m.ROOT / 'control' / 'run_ordered_once'
    m.mkdir(run)
    m.create(run / 'START.json', m.jb(dict(event=m.EVENT, protocol=m.pin(protocol_raw),
             pid=os.getpid(), time=time.time(), no_provider_calls=True, no_retry=True)))
    m.create(run / 'PRECHILD_BOUNDARY_VERIFIED.json', m.jb(boundary))
    completed, current = [], None
    try:
        c, official, manifest, _manifest_raw = m.load_originals()
        from seal_construct import verify_job
        prepared_raw = m.read(m.ROOT / 'metadata' / 'ORIGINAL_AUDIT_PREPARED.json', 1 << 20, m.PREPARED_SHA)
        prepared = m.unique(prepared_raw)
        seal_raw = m.read(m.ROOT / 'metadata' / 'GLOBAL_SEAL.json', 4 << 20, m.SEAL_SHA)
        seal = m.unique(seal_raw)
        m.need(seal['all_305_cases_sealed'] is True and seal['unknown_jobs'] == [] and
               [x['index'] for x in seal['cases']] == list(range(305)), 'unchanged complete candidate seal')
        m.verify_retirement(m.read(m.ROOT / 'metadata' / 'A01_FINAL_ROUTER_RECORD.json', 65536))
        stopped = m.unique(m.read(m.ROOT / 'metadata' / 'ORIGINAL_DRIVER_STOPPED.json', 65536))
        m.need(stopped['current_batch'] == 1 and stopped['stop_later_batches'] is True and
               [x['index'] for x in stopped['completed']] == [0], 'original provider chain stopped at a01')
        for index in range(2, 20):
            m.need(not (m.OLD_ROOT / 'control' / ('audit_%02d' % index)).exists(),
                   'original later provider slots remain unstarted')
        old_item = m.unique(m.read(m.ROOT / 'metadata' / 'A00_RECEIPT_ITEM.json', 65536))
        old_verified = m.unique(m.read(m.ROOT / 'metadata' / 'A00_VERIFIED.json', 65536))
        old_raw, _docs, old_binding = verify_job(old_item, prepared['batches'][0], manifest, 'audit')
        m.need(old_verified['artifact'] == m.pin(old_raw['result']) and
               old_verified['all_required_original_audit_receipt_checks_passed'] is True and
               old_verified['own_runtime_released'] is True, 'a00 nine-role bytes retained without reexecution')
        m.create(run / 'LEGACY_A00_REUSE.json', m.jb(dict(binding=old_binding,
                 artifact=m.pin(old_raw['result']), new_scientific_calls=0)))
        _metadata, cases = c.load_master(m.ROOT / 'metadata' / 'DATA_INTERFACE_PLAN.json')
        for row in ready['batches']:
            current = row['batch_index']
            m.need(time.monotonic()-start + 75 < 1200 and time.process_time()-cpu < 80,
                   'reserve before starting another independent child')
            m.need(used_bytes() + (18 << 20) <= 320 << 20, 'reserve next batch plus final metadata/aggregate')
            record = child(row, prepared['batches'][current], official)
            raw, report, decoded, binding = v.result_bytes(row, prepared['batches'][current],
                cases[current*16:min(305, (current+1)*16)], seal, manifest, c, official)
            result = dict(batch_index=current, local_execution_id=row['local_execution_id'],
                scientific_batch_id=row['scientific_batch_id'], artifact=m.pin(raw), binding=binding,
                cases=len(decoded), outcomes=dict(Counter(value['outcome'] for _, value, _ in decoded)),
                counts=report['counts'], original_source_cpu_before_final_archive=report['cpu_seconds_before_final_archive'],
                original_source_wall_before_final_archive=report['wall_seconds_before_final_archive'],
                actual_local_child_cost=record, aggregate_quality_gate_not_evaluated=True)
            result_pin = m.create(Path(row['directory']) / 'VERIFIED.json', m.jb(result))
            completed.append(dict(batch_index=current, path=str(Path(row['directory']) / 'VERIFIED.json'),
                                  **result_pin))
            m.create(run / ('BATCH_%02d_COMPLETE.json' % current), m.jb(result))
            print(m.jb(dict(batch_index=current, local_execution_id=row['local_execution_id'],
                            cases=len(decoded), outcomes=result['outcomes'], artifact=m.pin(raw))).decode(), end='', flush=True)
        final_bytes = used_bytes()
        m.need([x['batch_index'] for x in completed] == list(range(1, 20)) and
               time.monotonic()-start < 1200 and final_bytes + (6 << 20) <= 320 << 20,
               'all 19 slots completed within parent wall and final-output reserve')
        m.create(run / 'END.json', m.jb(dict(complete=True, event=m.EVENT, protocol=m.pin(protocol_raw),
            completed=completed, cases=289, reused_a00_cases=16, source_inputs_unchanged=True,
            parent_wall_seconds_before_END=time.monotonic()-start,
            parent_CPU_seconds_before_END=time.process_time()-cpu, owned_directory_bytes_before_END=final_bytes,
            outer_H_durable_success_still_required=True, aggregate_quality_gate_not_evaluated=True)))
    except BaseException as exc:
        m.create(run / 'STOPPED.json', m.jb(dict(complete=False, current_batch=current,
            completed=completed, error_type=type(exc).__name__, error=str(exc)[:2048],
            no_retry=True, no_provider_calls=True, subsequent_slots_stopped=True,
            wall_seconds=time.monotonic()-start)))
        raise


if __name__ == '__main__':
    main()
