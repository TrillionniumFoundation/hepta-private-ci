"""Sequential official dispatch of already-approved, byte-frozen a00..a19, after the global 305 seal.

No automatic retry, alternate account, source change, or scientific fallback.
Any uncertain/nonzero router call stops the sequence for original-ID recovery.
"""
import argparse
import hashlib
import re
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v5-20261221')
CLI = '/home/qian-qi/.local/bin/hepta-compute'
ACCOUNT = '1fd6411625081413fdab90518e3636ba9e9a830c41208aa895d13a3167f42ca9'
ENTRY = 'ba16e0312973729b9922a543e7c0d06a62a296dd08004181c721398a52b09714'
EXPORT = '0a7b91580f63f17246211abbf8640c6ed71bf95caf61a0b3e7f1df7ea6255ab4'
VERIFY = 'c9af70267442a858536dcd7022592a20791bf76d4fbf50d002bb2a5d72d2b00c'


def need(ok, text):
    if not ok:
        raise ValueError(text)


def pin(b):
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def create(p, b):
    fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    return pin(b)


def encoded(v):
    return (json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def save(p, v):
    return create(p, encoded(v))


def checked(p, expected=None, cap=4 << 20):
    need(p.is_absolute() and p.is_file() and not p.is_symlink(), 'owned regular existing file')
    b = p.read_bytes()
    need(len(b) <= cap and (expected is None or pin(b)['sha256'] == expected), 'file cap/identity')
    return b


def call_once(directory, name, argv, seconds):
    save(directory / (name + '_START.json'), dict(argv=argv, time=time.time(),
                                                timeout_seconds=seconds, retries=0))
    start, cpu = time.monotonic(), time.process_time()
    try:
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=seconds)
        stdout, stderr, exit_code = r.stdout, r.stderr, r.returncode
        state = 'PROCESS_RETURNED'
    except subprocess.TimeoutExpired as e:
        stdout, stderr, exit_code = e.stdout or b'', e.stderr or b'', None
        state = 'UNKNOWN_AFTER_LOCAL_TIMEOUT_STOP_SEQUENCE'
    except BaseException as e:
        save(directory / (name + '_LOCAL_EXCEPTION.json'), dict(type=type(e).__name__,
                                                               original_request_must_be_reconciled=True))
        raise
    out_pin = create(directory / (name + '.stdout'), stdout)
    err_pin = create(directory / (name + '.stderr'), stderr)
    save(directory / (name + '_END.json'), dict(exit_code=exit_code, state=state,
             wall_seconds=time.monotonic()-start, local_driver_cpu_seconds=time.process_time()-cpu,
             local_driver_cpu_excludes_subprocesses=True, stdout=out_pin, stderr=err_pin,
             complete_stdout_stderr=(state == 'PROCESS_RETURNED'),
             retained_output_is_prefix=(state != 'PROCESS_RETURNED'), retries=0))
    need(state == 'PROCESS_RETURNED' and exit_code == 0, name + ' nonzero/unknown; no subsequent batch')
    return stdout


def router(raw):
    doc = json.loads(raw)
    need(doc.get('ok') is True and isinstance(doc.get('result'), dict), 'official router response')
    return doc['result']


def verify_plan(plan, batch):
    need(plan['state'] == 'PLANNED' and plan['request_id'] == batch['request_id'] and
         plan['provider'] == 'colab' and plan['account'] == 'sunfo' and
         plan['account_identity_sha256'] == ACCOUNT and plan['effects'] == {} and
         plan['receipts'] == {}, 'new own-account plan without previous effects')
    need(plan['router_version'] == '0.1.9-private-stage-absence-v1+adoption-v1', 'fixed router release')
    intent = plan['intent']
    need(intent['requested_provider'] == 'colab' and intent['requested_account'] == 'sunfo' and
         intent['accelerator'] == 'cpu' and intent['timeout'] == 60 and
         intent['source_sha256'] == ENTRY and
         intent['colab_private_input_protocol'] == batch['private_protocol'] and
         intent['private_input_manifest_sha256'] == batch['declaration']['sha256'] and
         intent['private_input_files'] == batch['private_inventory'] and
         intent['private_input_total_bytes'] == sum(x['bytes'] for x in batch['private_inventory']) and
         set(intent['artifacts']) == {'FIXED_C_RESULT.zip', 'hepta-input-attestation.json',
                                      'hepta-process-resources.json'}, 'exact approved intent')
    need(plan['provider_request_id'] == plan['provision_key'] ==
         'hc-' + hashlib.sha256(batch['request_id'].encode()).hexdigest()[:40], 'original provider key')
    checked(Path(plan['source']), ENTRY)
    checked(Path(plan['private_input_manifest']), batch['declaration']['sha256'])
    evaluation = plan['evaluation']
    need(evaluation['automatic_account_rotation'] is False and len(evaluation['candidates']) == 1,
         'no rotation or alternate candidate')
    candidate = evaluation['candidates'][0]
    need(candidate['account'] == 'sunfo' and candidate['account_identity_sha256'] == ACCOUNT and
         candidate['ready'] is True and candidate['authenticated'] is True and
         candidate['profile_binding_ready'] is True and candidate['active_runtime_count'] == 0 and
         not candidate['blockers'] and not candidate['allocation_blockers'] and
         candidate['resource']['accelerator'] == 'cpu' and candidate['resource']['eligible'] is True,
         'fresh formal own-runtime availability')
    need(time.time() < plan['lease_until'], 'unexpired immutable plan')


def main(a):
    os.umask(0o077)
    base = ROOT / 'control' / 'audit_driver_v1'
    base.mkdir(mode=0o700)
    save(base / 'START.json', dict(schema='fixed-c-sequential-official-driver-v1', first=0, last=19,
          time=time.time(), pid=os.getpid(), no_retries=True, no_alternate_account=True,
          independent_law_only_after_global_seal=True, all305_must_be_sealed=True))
    start, cpu = time.monotonic(), time.process_time()
    current = None
    completed = []
    try:
        need(re.fullmatch('[0-9a-f]{64}', a.prepared_sha256) is not None, 'saved audit index SHA')
        seal_raw = checked(ROOT / 'global_seal' / 'GLOBAL_SEAL.json')
        seal = json.loads(seal_raw)
        need(seal['all_305_cases_sealed'] is True and seal['unknown_jobs'] == []
             and [x['index'] for x in seal['cases']] == list(range(305)), 'global release boundary')
        prepared = json.loads(checked(ROOT / 'audit' / 'PREPARED_INDEX.json', a.prepared_sha256))
        need(prepared['phase'] == 'audit' and prepared['global_seal'] == pin(seal_raw)
             and prepared['exact_case_count'] == 305 and len(prepared['batches']) == 20,
             'same post-seal prepared audit axis')
        checked(ROOT / 'export_formal_receipts_registered_runner_v1.py', EXPORT)
        checked(ROOT / 'verify_audit_batch.py', VERIFY)
        for index in range(20):
            current = index
            if index > 0:
                previous = json.loads(checked(ROOT / 'control' / f'audit_{index-1:02d}' / 'VERIFIED.json'))
                need(previous['batch_index'] == index - 1 and
                     previous['all_required_original_audit_receipt_checks_passed'] is True and
                     previous['own_runtime_released'] is True, 'previous known closed and verified')
            batch = prepared['batches'][index]
            need(batch['batch_index'] == index and batch['request_id'] ==
                 f'wsp0b80-fixedc-305-v2-a{index:02d}', 'fixed request sequence')
            directory = ROOT / 'control' / f'audit_{index:02d}'
            directory.mkdir(mode=0o700)
            declaration = json.loads(checked(Path(batch['declaration_path']), batch['declaration']['sha256']))
            for f in declaration['files']:
                b = checked(Path(f['path']), f['sha256'])
                need(len(b) == f['bytes'], 'unchanged private input before plan')
            plan = router(call_once(directory, 'PLAN', batch['plan_argv'], 90))
            verify_plan(plan, batch)
            save(directory / 'PLAN_VERIFIED.json', dict(all_checks_passed=True,
                 request_id=batch['request_id'], digest=plan['digest'], time=time.time(),
                 private_protocol=batch['private_protocol'], account_identity_sha256=ACCOUNT))
            execution = router(call_once(directory, 'EXECUTE',
                         [CLI, 'execute', '--request-id', batch['request_id']], 240))
            obs = execution['receipts'].get('observation', {})
            need(execution['state'] == 'REMOTE_TERMINAL' and execution['request_id'] == batch['request_id']
                 and execution['digest'] == plan['digest'] and execution['outcome']['compute_succeeded'] is True
                 and obs.get('state') == 'succeeded' and obs.get('submit_attempts') == 1
                 and obs.get('cloud_execution_stopped') is True, 'known formal terminal; stop if unknown')
            collection = router(call_once(directory, 'COLLECT', [CLI, 'collect', '--request-id',
                          batch['request_id'], '--max-bytes', '4194304'], 120))
            need(collection['state'] == 'COLLECTED' and collection['digest'] == plan['digest']
                 and collection['adapter_job_id'] == execution['adapter_job_id']
                 and collection['receipts']['release']['phase'] == 'released'
                 and collection['receipts']['release']['owned_runtime'] is True
                 and collection['receipts']['release']['owned_kernel'] is True,
                 'original collection and owned runtime released')
            receipt = str(Path(collection['outputs']['directory']) / 'router-receipt.json')
            call_once(directory, 'EXPORT', ['/usr/bin/python3', '-I', '-S',
                       str(ROOT / 'export_formal_receipts_registered_runner_v1.py'), '--task-root', str(ROOT),
                       '--router-receipt', receipt, '--phase', 'audit', '--index', str(index)], 30)
            call_once(directory, 'VERIFY', ['/usr/bin/python3', '-I', '-S',
                       str(ROOT / 'verify_audit_batch.py'), '--task-root', str(ROOT),
                       '--index', str(index), '--prepared-sha256', a.prepared_sha256], 30)
            checked_result = json.loads(checked(directory / 'VERIFIED.json'))
            row = dict(index=index, request_id=batch['request_id'],
                       adapter_job_id=collection['adapter_job_id'], state='COLLECTED_AND_VERIFIED',
                       artifact=checked_result['artifact'], outcomes=checked_result['outcomes'],
                       counts=checked_result['original_counts'],
                       science_cpu_before_final_archive=checked_result['original_scientific_cpu_before_final_archive'],
                       elapsed_since_driver_start=time.monotonic()-start)
            save(base / f'BATCH_{index:02d}_COMPLETE.json', row)
            completed.append(row)
            print(json.dumps(row, sort_keys=True), flush=True)
        save(base / 'END.json', dict(complete=True, completed=completed,
             wall_seconds=time.monotonic()-start, driver_cpu_seconds=time.process_time()-cpu,
             aggregate_quality_gate_not_yet_evaluated=True,
             independent_law_released_only_after_global_seal=True))
    except BaseException as e:
        save(base / 'STOPPED.json', dict(complete=False, current_batch=current,
             completed=completed, error_type=type(e).__name__, reason=str(e),
             stop_later_batches=True, original_request_reconciliation_required=True,
             no_retry_performed=True, wall_seconds=time.monotonic()-start))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepared-sha256', required=True)
    main(parser.parse_args())
