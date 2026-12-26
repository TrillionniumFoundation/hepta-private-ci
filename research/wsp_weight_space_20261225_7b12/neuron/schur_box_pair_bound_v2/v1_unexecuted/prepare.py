"""Freeze a saved-word audit; never import or run its scientific algorithms."""
from pathlib import Path
import ast
import hashlib
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / 'schur_to_ndu_bound_v1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / name).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(raw)


def main():
    if (ROOT / 'RUN_INTENT.json').exists() or (ROOT / 'run').exists():
        raise ValueError('existing execution is not restartable')
    prior_freeze_raw = (PRIOR / 'SOURCE_FREEZE.json').read_bytes()
    if pin(prior_freeze_raw)['sha256'] != '312f6a64d3bac4c1abd65bb946bd8b785af3a8280995f0ca8032480c16bbfc8a':
        raise ValueError('fixed predecessor source')
    prior_freeze = json.loads(prior_freeze_raw)
    for name, expected in prior_freeze['files'].items():
        if pin((PRIOR / name).read_bytes()) != expected:
            raise ValueError('predecessor file changed')
    execution_raw = (PRIOR / 'EXECUTION_RECEIPT.json').read_bytes()
    execution = json.loads(execution_raw)
    result_raw = (PRIOR / 'run/RESULT.json').read_bytes()
    result = json.loads(result_raw)
    if (execution['scientific_completed'] is not True or execution['returncode'] != 0 or
            execution['artifacts']['run/RESULT.json'] != pin(result_raw) or
            result['completed'] is not True or result['completed_arms'] != 14 or
            result['exact_fixed_lower_certified'] is not True):
        raise ValueError('complete predecessor certificate required')
    old_protocol = json.loads((PRIOR / 'PROTOCOL.json').read_bytes())
    members = {'PRIOR_INPUT.private.zip': (PRIOR / 'INPUT.private.zip').read_bytes(),
               'PRIOR_RESULT.json': result_raw, 'PRIOR_EXECUTION.json': execution_raw,
               'PRIOR_SOURCE_FREEZE.json': prior_freeze_raw}
    with (ROOT / 'INPUT.private.zip').open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, raw in members.items():
                archive.writestr(name, raw)
        stream.flush(); os.fsync(stream.fileno())
    with zipfile.ZipFile(ROOT / 'INPUT.private.zip') as archive:
        for name, raw in members.items():
            if archive.read(name) != raw:
                raise ValueError('input copy changed bytes')
    mapping = {'schema': 'hepta-Schur-box-pair-source-map-v1', 'prior_directory': str(PRIOR),
        'prior_source_freeze': pin(prior_freeze_raw), 'prior_completed_result': pin(result_raw),
        'prior_execution_receipt': pin(execution_raw),
        'unchanged_input_members': {name: pin(raw) for name, raw in members.items()},
        'actual_score_map_source': json.loads((PRIOR / 'SOURCE_MAP.json').read_bytes())['original_head'],
        'enough_saved_data_for_box_pair_audit': True,
        'missing_for_actual_action_acceptance': ['state h','legal-score gaps','F64 dot/exp error bounds'],
        'new_model_or_bound_evaluations': 0, 'old_loose_bound_and_results_modified': False}
    put('SOURCE_MAP.json', mapping)
    protocol = json.loads((ROOT / 'PROTOCOL_SPEC.json').read_bytes())
    protocol.update(arm_order=old_protocol['arm_order'], reference='parent_f64',
                    original_model_raw_sha256=old_protocol['original_model_raw_sha256'],
                    input_members={name: pin(raw) for name, raw in members.items()})
    put('PROTOCOL.json', protocol)
    names = ['box_core.py','qualification.py','driver.py','io_utils.py','run_once.py','prepare.py',
             'MATHEMATICS.zh.md','IO_REUSE.json','SUPERVISOR_REUSE.json','SOURCE_MAP.json',
             'PROTOCOL_SPEC.json','PROTOCOL.json','INPUT.private.zip']
    for name in names:
        if name.endswith('.py'):
            ast.parse((ROOT / name).read_text())
    freeze = {'schema': 'hepta-Schur-box-pair-source-freeze-v1',
              'files': {name: pin((ROOT / name).read_bytes()) for name in names},
              'scientific_algorithms_imported_or_executed_during_preparation': False,
              'synthetic_and_actual_algebra_runs': 0}
    put('SOURCE_FREEZE.json', freeze)
    source_name = 'Hepta_Schur_Box_Pair_Bound_Source_v1_20261225_7b12.private.zip'
    with (ROOT / source_name).open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name in names + ['SOURCE_FREEZE.json']:
                archive.writestr(name, (ROOT / name).read_bytes())
        stream.flush(); os.fsync(stream.fileno())
    receipt = {'schema': 'hepta-preparation-receipt-v1',
               'source_archive': {'file': source_name, **pin((ROOT / source_name).read_bytes())},
               'source_freeze': pin((ROOT / 'SOURCE_FREEZE.json').read_bytes()),
               'protocol': pin((ROOT / 'PROTOCOL.json').read_bytes()),
               'input_archive': pin((ROOT / 'INPUT.private.zip').read_bytes()),
               'new_algebra_model_DP_gradient_calls': [0] * 4}
    put('BUILD_RECEIPT.json', receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
