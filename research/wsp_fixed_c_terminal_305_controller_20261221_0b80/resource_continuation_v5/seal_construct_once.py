"""Create the original complete receipt index and invoke the frozen seal once.

This is metadata-only. It must not run until all twenty construction batches
have their original complete successful receipts. No evaluation input is read.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v5-20261221')
PREPARED = 'e196de3c6ae7c4aa579f6716918b684d37a9779b6e5b40ba029d343113971122'
SOURCE = '37e2ff4ec03d86f81f29230f83af2e8819dc77d73ca5e3add4f9ea1cca76ae78'


def main():
    os.umask(0o077)
    sys.dont_write_bytecode = True
    source = ROOT / 'source'
    sys.path.insert(0, str(source))
    import controller_common as c
    manifest_raw = c.read(source / 'SOURCE_MANIFEST_FROZEN.json', 1 << 20)
    c.need(c.pin(manifest_raw)['sha256'] == SOURCE, 'original source manifest')
    for row in c.unique(manifest_raw)['files']:
        c.read(source / row['name'], 1 << 20, row)
    prepared_raw = c.read(ROOT / 'construct' / 'PREPARED_INDEX.json', 1 << 20)
    c.need(c.pin(prepared_raw)['sha256'] == PREPARED, 'same rebound construction index')
    prepared = c.unique(prepared_raw)
    c.need(len(prepared['batches']) == 20, 'complete declared batch count')
    batches = []
    for i in range(20):
        origin = Path('/home/qian-qi/wsp0b80-fixedc305-official-dispatch-v3-20261221') if i < 10 else (Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v4-20261221') if i < 17 else ROOT)
        directory = origin / 'control' / f'construct_{i:02d}'
        checked = c.unique(c.read(directory / 'VERIFIED.json', 1 << 20))
        c.need(checked['all_required_original_seal_checks_passed'] is True and
               checked['own_runtime_released'] is True and checked['batch_index'] == i and
               checked['request_id'] == c.task_id('construct', i), 'known original closed batch')
        item_raw = c.read(directory / 'formal_receipts' / 'ITEM.json', 1 << 20,
                          checked['receipt_item'])
        batches.append(c.unique(item_raw))
    receipt_index = dict(schema='fixed-c-formal-receipt-index-v2',
                         event=c.EVENT, phase='construct',
                         prepared_index=c.pin(prepared_raw), batches=batches)
    index_path = ROOT / 'control' / 'CONSTRUCT_RECEIPT_INDEX.json'
    index_pin = c.create(index_path, c.jb(receipt_index))
    argv = ['/bin/sh', str(source / 'launch_controller_once.sh'),
            '--run-dir', str(ROOT / 'control' / 'global_seal_controller_v1'),
            'seal_construct.py', '--master', str(ROOT / 'metadata' / 'DATA_INTERFACE_PLAN.json'),
            '--prepared', str(ROOT / 'construct' / 'PREPARED_INDEX.json'),
            '--receipts', str(index_path), '--output', str(ROOT / 'global_seal')]
    c.create(ROOT / 'control' / 'GLOBAL_SEAL_LAUNCH_START.json', c.jb(dict(
        argv=argv, receipt_index=index_pin, time=time.time(),
        hard_limits_from_frozen_launcher='GNU timeout KILL 90; CPU60/61; AS1GiB',
        independent_law_not_released=True, original_requests_all_closed=True)))
    start, cpu = time.monotonic(), time.process_time()
    try:
        r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        stdout, stderr, exit_code, returned = r.stdout, r.stderr, r.returncode, True
    except subprocess.TimeoutExpired as e:
        stdout, stderr, exit_code, returned = e.stdout or b'', e.stderr or b'', None, False
    out_pin = c.create(ROOT / 'control' / 'GLOBAL_SEAL.stdout', stdout)
    err_pin = c.create(ROOT / 'control' / 'GLOBAL_SEAL.stderr', stderr)
    c.create(ROOT / 'control' / 'GLOBAL_SEAL_LAUNCH_END.json', c.jb(dict(
        exit_code=exit_code, process_returned=returned, complete_stdout_stderr=returned,
        retained_prefix_only=not returned, stdout=out_pin, stderr=err_pin,
        wrapper_wall_seconds=time.monotonic()-start,
        wrapper_CPU_excluding_subprocess=time.process_time()-cpu,
        no_scientific_retry=True)))
    c.need(returned and exit_code == 0, 'original frozen global seal completed')
    seal_raw = c.read(ROOT / 'global_seal' / 'GLOBAL_SEAL.json', 4 << 20)
    seal = c.unique(seal_raw)
    c.need(seal['all_305_cases_sealed'] is True and seal['unknown_jobs'] == []
           and seal['receipt_index'] == index_pin, 'complete original candidate seal')
    print(json.dumps(dict(global_seal=c.pin(seal_raw), cases=305,
                          outcomes=seal['construction_outcomes'],
                          all_305_optimal=seal['all_305_optimal'],
                          audit_not_yet_prepared=True), sort_keys=True))


if __name__ == '__main__':
    main()
