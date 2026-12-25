"""Bound one new TRAIN-only diagnostic with the reviewed process-group owner."""

import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import types

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219')
SOURCE = ROOT / 'physical_q_diagnostic_bundle_v1'
OUTPUT = ROOT / 'physical_q_diagnostic_run_v1'
SUPERVISION = ROOT / 'physical_q_diagnostic_supervision_v1'
TRANSPORT = ROOT / 'physical_transport_bundle_v3/supervise.py'
TRANSPORT_SHA = 'ac31344f71e1df82aa8c2568d79cdb7e550f4f8c7e9e0f23ae4ddbd53cb52857'
MANIFEST_SHA = 'd56032dca1f5b1b8566ca884508995fcbed5f62adb627dc24df06a5af0a91ae8'
ENTRY_SHA = '9c1538f4ff5e3850aed6b8e881ceee67d9cfdb7dc941b769d3c0d3ef17ca2c79'
PYTHON_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
TRAIN = '/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/TRAINING_OBSERVATIONS.npz'


def checked_bytes(path, expected, limit=262144):
    path = Path(path)
    if not path.is_absolute() or not path.is_file() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('regular non-symlink source required')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('source identity changed: ' + path.name)
    return raw


def main():
    os.umask(0o077)
    started, cpu = time.monotonic(), time.process_time()
    checked_bytes(Path('/usr/bin/python3.14'), PYTHON_SHA, 134217728)
    manifest = json.loads(checked_bytes(SOURCE / 'SOURCE_FREEZE.json', MANIFEST_SHA))
    if set(manifest['files']) != {'diagnose_q.py', 'PROTOCOL.json'}:
        raise ValueError('unexpected diagnostic source set')
    for name, expected in manifest['files'].items():
        checked_bytes(SOURCE / name, expected)
    raw = checked_bytes(TRANSPORT, TRANSPORT_SHA)
    module = types.ModuleType('_pft_q_reviewed_process_owner')
    module.__file__ = str(TRANSPORT)
    sys.modules[module.__name__] = module
    exec(compile(raw, str(TRANSPORT), 'exec'), module.__dict__)
    if OUTPUT.exists():
        raise ValueError('scientific output already exists; no replay')
    SUPERVISION.mkdir(mode=0o700, exist_ok=False)
    binding = {'schema': 'pft.physical-q.outer.v1', 'diagnostic_manifest_sha256': MANIFEST_SHA,
               'transport_supervisor_sha256': TRANSPORT_SHA, 'automatic_retry': False,
               'scientific_output': str(OUTPUT), 'pid': os.getpid()}
    module.write_new(SUPERVISION / 'STARTED.json', module.canonical(binding))
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, module.request_stop)
    ledger = module.Ledger(SUPERVISION, started)
    bounds = {'cleanup_reserve_seconds': 6, 'local_command_file_bytes': 33554432,
              'local_command_output_bytes': 8388608}
    runner = module.CommandRunner(SUPERVISION, ledger, bounds, started + 150)
    argv = module.bootstrap_argv('/usr/bin/python3.14', SOURCE / 'diagnose_q.py', ENTRY_SHA,
        ['--training', TRAIN, '--science-root', str(ROOT / 'physical_owner_bundle_v1'),
         '--source-freeze-sha256', MANIFEST_SHA, '--out', str(OUTPUT)])
    record, status = dict(binding), 2
    try:
        value, receipt = runner.run('fixed_q_diagnostic', argv, binding, 120, 1073741824, 120)
        result = module.regular_bytes(OUTPUT / 'RESULT.json', 4194304)
        scientific = module.parse_json(result)
        module.need(scientific.get('complete') is True and value.get('complete') is True
                    and value.get('result_sha256') == module.sha(result), 'incomplete_diagnostic')
        checked_bytes(TRANSPORT, TRANSPORT_SHA)
        checked_bytes(SOURCE / 'SOURCE_FREEZE.json', MANIFEST_SHA)
        record.update(status='succeeded', command_receipt=receipt,
                      result={'path': str(OUTPUT / 'RESULT.json'), 'bytes': len(result),
                              'sha256': module.sha(result)})
        status = 0
    except BaseException as error:
        receipt = runner.last_receipt
        record.update(status='unknown' if receipt and receipt['state'] == 'unknown' else 'failed',
                      error_type=type(error).__name__, error=str(error), command_receipt=receipt)
    record.update(wall_seconds=time.monotonic() - started,
                  supervisor_cpu_seconds=time.process_time() - cpu,
                  scope='Outer admission and one bounded child; nested command/scientific clocks are not additive.')
    module.write_new(SUPERVISION / 'RESULT.json', module.canonical(record))
    print(json.dumps({'status': record['status'], 'supervision': str(SUPERVISION)}, sort_keys=True))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
