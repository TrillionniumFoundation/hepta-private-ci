"""Artificial regression only; never opens a model, world, witness or value input."""
from pathlib import Path
from collections import defaultdict
import ast
import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
OLD_SOURCE = Path('/workspace/scratch/4e1fca64878e/fresh5_q147_quantized_lp_preparation_20261220_r1/source')
UPSTREAM = Path('/home/agent/wsp_literature_deliveries_20261220/inherited_inputs/quantization_event_recovered/event/public')


def need(ok, why):
    if not ok:
        raise AssertionError(why)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rejected(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('required rejection absent')


def main():
    started = time.perf_counter()
    need(len(sys.argv) == 2, 'one create-only artificial result path')
    out = Path(sys.argv[1])
    need(out.is_absolute() and not out.exists(), 'new artificial receipt only')
    cases = []
    tree = ast.parse((HERE/'validation_full_gate.py').read_text())
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name) and n.func.id == 'load_context']
    need(len(calls) == 1 and len(calls[0].args) == 4, 'one original source-loader call')
    expression = ast.Expression(copy.deepcopy(calls[0].args[2]))
    code = compile(ast.fix_missing_locations(expression), '<actual-source-pin-projection>', 'eval')
    raw = b'artificial source-byte pin regression\n'
    pin = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
           'locator': 'synthetic provenance only'}
    projected = eval(code, {'__builtins__': {}}, {'saved': {'original_source_pins': {'toy.py': pin}}})
    need(projected == {'toy.py': {k: pin[k] for k in ('bytes', 'sha256')}}, 'actual adapter keeps byte identity')
    cases.append('actual_AST_projection_removes_locator_and_keeps_exact_byte_pin')
    calls[0].args[2] = ast.parse("saved['original_source_pins']", mode='eval').body
    old = ast.parse((OLD_SOURCE/'full_value_gate.py').read_text())
    need(ast.dump(tree, include_attributes=False) == ast.dump(old, include_attributes=False),
         'all original Actor/value behavior unchanged outside projected loader argument')
    cases.append('gate_AST_identical_except_one_metadata_argument')
    # Import only the actual unchanged standard-library I/O helper and limits.
    # No original Actor factory or numerical framework is loaded.
    sys.path.insert(0, str(UPSTREAM))
    spec = importlib.util.spec_from_file_location('original_common_for_artificial_test', UPSTREAM/'common.py')
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    with tempfile.TemporaryDirectory(prefix='wsp_adapter_artificial_') as temp:
        file = Path(temp)/'toy.py'
        file.write_bytes(raw)
        rejected(lambda: common.read(str(file), pin))
        cases.append('actual_original_read_rejects_three_field_pin')
        need(common.read(str(file), projected['toy.py']) == raw, 'actual original reader accepts projection')
        cases.append('actual_original_read_accepts_exact_two_field_projection')
        wrong = dict(projected['toy.py'], sha256='0'*64)
        rejected(lambda: common.read(str(file), wrong))
        cases.append('projection_does_not_weaken_wrong_SHA_rejection')
    from recover_saved_witnesses import restore_membership
    witnesses = [
        {'group_index': 7, 'legal': [0, 1, 2], 'safe_intersection': [1], 'witness': 1,
         'forced_target_or_path': True, 'members': [[0, 0], [1, 0]], 'competitors': [0, 2]},
        {'group_index': 9, 'legal': [0, 2], 'safe_intersection': [0, 2], 'witness': 0,
         'forced_target_or_path': False, 'members': [[0, 1]], 'competitors': []}]
    rows = [{'row_index': i, 'group_index': 7, 'witness': 1, 'competitor': a}
            for i, a in enumerate((0, 2))]
    def restore(ws=witnesses, rs=rows, forced=None):
        return restore_membership(ws, rs, [2, 1], {7: 1} if forced is None else forced, defaultdict(int))
    result = restore()
    need(result['membership'] == {(0, 0): 7, (1, 0): 7, (0, 1): 9}
         and result['groups'][7]['forced'] == 1 and result['groups'][9]['forced'] is None,
         'saved toy membership and forced action restored exactly')
    cases.append('saved_membership_partition_and_forced_metadata_restored')
    bad = copy.deepcopy(witnesses); bad[1]['members'].append([0, 0])
    rejected(lambda: restore(bad))
    cases.append('duplicate_saved_membership_rejected')
    bad = copy.deepcopy(witnesses); bad[0]['members'].pop()
    rejected(lambda: restore(bad))
    cases.append('missing_saved_membership_rejected')
    rejected(lambda: restore(rs=list(reversed(rows))))
    cases.append('saved_comparison_order_mismatch_rejected')
    rejected(lambda: restore(forced={7: 2}))
    cases.append('forced_target_metadata_change_rejected')
    bad = copy.deepcopy(witnesses); bad[0]['members'][0] = [2, 0]
    rejected(lambda: restore(bad))
    cases.append('out_of_domain_saved_member_rejected')
    need(not any(n == 'numpy' or n.startswith('numpy.') or n == 'scipy' or n.startswith('scipy.')
                 for n in sys.modules), 'no numerical framework import in artificial regression')
    source_paths = {'validation_full_gate.py': HERE/'validation_full_gate.py',
                    'recover_saved_witnesses.py': HERE/'recover_saved_witnesses.py',
                    'test_saved_adapter.py': Path(__file__).resolve(),
                    'upstream/common.py': UPSTREAM/'common.py',
                    'upstream/limits.py': UPSTREAM/'limits.py'}
    receipt = {'schema': 'wsp.fixed-point-validation.artificial-adapter.v1', 'status': 'PASSED',
               'scientific_calls': 0, 'artificial_cases': len(cases), 'cases': cases,
               'actual_worlds_models_witnesses_or_values_read': 0,
               'numerical_framework_imports': 0, 'original_Actor_factory_calls': 0,
               'sources': {k: sha(v) for k, v in source_paths.items()},
               'wall_seconds_before_receipt': time.perf_counter()-started}
    data = (json.dumps(receipt, sort_keys=True, separators=(',', ':'))+'\n').encode()
    with out.open('xb') as f:
        f.write(data)
    need(out.read_bytes() == data, 'artificial receipt exact readback')
    print(json.dumps({'status': receipt['status'], 'artificial_cases': len(cases),
                      'scientific_calls': 0, 'bytes': len(data), 'sha256': sha(out)}, sort_keys=True))


if __name__ == '__main__':
    main()
