"""Metadata-only action-label correction; never import the audited algorithms."""
from pathlib import Path
import ast
import difflib
import hashlib
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'schur_box_pair_bound_v1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def rawput(name, raw):
    with (ROOT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(name, value):
    rawput(name, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())


def main():
    if any((p / name).exists() for p in (OLD, ROOT) for name in ('RUN_INTENT.json', 'run')):
        raise ValueError('this revision is only before any execution')
    old_freeze_raw = (OLD / 'SOURCE_FREEZE.json').read_bytes()
    assert pin(old_freeze_raw)['sha256'] == 'c06b3ee60fb57d329e7e166bbf56ce600a57380376e1c42c7d011b29663c463d'
    old_freeze = json.loads(old_freeze_raw)
    for name, expected in old_freeze['files'].items():
        assert pin((OLD / name).read_bytes()) == expected
    unchanged = ['box_core.py', 'qualification.py', 'driver.py', 'io_utils.py',
                 'MATHEMATICS.zh.md', 'IO_REUSE.json', 'SUPERVISOR_REUSE.json',
                 'SOURCE_MAP.json', 'INPUT.private.zip']
    for name in unchanged:
        rawput(name, (OLD / name).read_bytes())
    changes = {}
    for name in ['PROTOCOL_SPEC.json', 'PROTOCOL.json']:
        previous = (OLD / name).read_bytes()
        value = json.loads(previous)
        assert value['request_id'] == 'wsp25-7b12-schur-box-pair-v1'
        assert value['input_semantics']['action_order'] == ['STOP', 'READ', 'REPAIR', 'WAIT', 'SUBMIT_0', 'SUBMIT_1']
        value['request_id'] = 'wsp25-7b12-schur-box-pair-v2'
        value['input_semantics']['action_order'] = ['STOP', 'WAIT', 'READ', 'REPAIR', 'SUBMIT_0', 'SUBMIT_1']
        put(name, value)
        changes[name] = {'before': pin(previous), 'after': pin((ROOT / name).read_bytes()),
                         'changed_JSON_paths': ['request_id', 'input_semantics.action_order']}
    previous = (OLD / 'run_once.py').read_bytes()
    old_text = previous.decode()
    assert old_text.count('wsp25-7b12-schur-box-pair-v1') == 1
    new_text = old_text.replace('wsp25-7b12-schur-box-pair-v1', 'wsp25-7b12-schur-box-pair-v2')
    rawput('run_once.py', new_text.encode())
    changes['run_once.py'] = {'before': pin(previous), 'after': pin(new_text.encode()),
                             'only_literal_change': 'unique request identity v1 to v2'}
    rawput('RUNNER_IDENTITY_DIFF.txt', ''.join(difflib.unified_diff(
        old_text.splitlines(True), new_text.splitlines(True), 'v1/run_once.py', 'v2/run_once.py')).encode())
    rawput('PREVIOUS_SOURCE_FREEZE.json', old_freeze_raw)
    revision = {'schema': 'hepta-Schur-box-pair-preexecution-label-revision-v2',
                'reason': 'Actual joint_task action order is STOP,WAIT,READ,REPAIR,SUBMIT_0,SUBMIT_1; v1 incorrectly rotated only the three labels.',
                'previous_frozen_source': pin(old_freeze_raw),
                'previous_source_preserved_and_unexecuted': True,
                'new_request_identity': 'wsp25-7b12-schur-box-pair-v2',
                'unchanged_bytes': {name: pin((ROOT / name).read_bytes()) for name in unchanged},
                'changes': changes,
                'preparation_program': 'prepare_revision.py replaces metadata-only prepare.py; no qualification, core, driver, resource or scientific input change.',
                'supervisor_reuse': 'Inherited SUPERVISOR_REUSE describes v1; apply the separately recorded single request literal change to obtain v2.',
                'actual_synthetic_algebra_Actor_DP_gradient_calls': [0] * 5}
    put('REVISION.json', revision)
    names = unchanged + ['PROTOCOL_SPEC.json', 'PROTOCOL.json', 'run_once.py',
                         'prepare_revision.py', 'RUNNER_IDENTITY_DIFF.txt',
                         'PREVIOUS_SOURCE_FREEZE.json', 'REVISION.json']
    for name in names:
        if name.endswith('.py'):
            ast.parse((ROOT / name).read_text())
    freeze = {'schema': 'hepta-Schur-box-pair-source-freeze-v2',
              'files': {name: pin((ROOT / name).read_bytes()) for name in names},
              'scientific_algorithms_imported_or_executed_during_preparation': False,
              'synthetic_and_actual_algebra_runs': 0}
    put('SOURCE_FREEZE.json', freeze)
    archive_name = 'Hepta_Schur_Box_Pair_Bound_Source_v2_20261225_7b12.private.zip'
    with (ROOT / archive_name).open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name in names + ['SOURCE_FREEZE.json']:
                archive.writestr(name, (ROOT / name).read_bytes())
        stream.flush()
        os.fsync(stream.fileno())
    with zipfile.ZipFile(ROOT / archive_name) as archive:
        assert len(archive.namelist()) == len(names) + 1
        for name in names + ['SOURCE_FREEZE.json']:
            assert archive.read(name) == (ROOT / name).read_bytes()
    receipt = {'schema': 'hepta-preexecution-revision-receipt-v2',
               'source_archive': {'file': archive_name, **pin((ROOT / archive_name).read_bytes())},
               'source_freeze': pin((ROOT / 'SOURCE_FREEZE.json').read_bytes()),
               'protocol': pin((ROOT / 'PROTOCOL.json').read_bytes()),
               'input_archive': pin((ROOT / 'INPUT.private.zip').read_bytes()),
               'new_algebra_model_DP_gradient_calls': [0] * 4}
    put('BUILD_RECEIPT.json', receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
