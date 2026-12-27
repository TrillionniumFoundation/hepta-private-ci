"""Author JSON and audit source structure only. Never evaluate or lower a Core.

This script is not an HIA proof, an interpreter, or a workload execution.
It copies the exact already-saved workload; it computes no expected value.
"""
from pathlib import Path
import ast
import copy
import difflib
import hashlib
import json
import os


BASE = Path('/workspace/scratch/29c21622cfa1')
OLD = BASE / 'runtime_hia_q13_split_constants_v2'
OUT = BASE / 'runtime_hia_q13_affine_terminal_alignment_v3'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def retain(name, data):
    p = OUT / name
    with p.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    assert p.read_bytes() == data
    return {'path': name, 'bytes': len(data), 'sha256': sha(data)}


def op(name, args, out, typ='u64', attrs=None):
    return {'op': name, 'args': args, 'attrs': {} if attrs is None else attrs,
            'out': [{'name': out, 'type': typ}]}


def build():
    old_bytes = (OLD / 'core/q13_affine.core.json').read_bytes()
    assert sha(old_bytes) == 'b118ba793a7ff6e5a5c02fa9669d6720cdd91bc1c6b1d17bf6811c14197e3e8f'
    old = json.loads(old_bytes)
    new = copy.deepcopy(old)
    new['module'] = 'ndu_q13_affine_terminal_alignment_v3'
    helper, entry = new['functions']
    helper['name'] = 'q13_affine_value'
    helper['params'] = [{'name': 'x', 'type': 'u64'},
                        {'name': 'z', 'type': 'u64'},
                        {'name': 'small', 'type': 'bool'}]
    hb = helper['blocks'][0]
    hb['params'] = copy.deepcopy(helper['params'])
    hb['ops'] = [
        op('const', [], 'alpha_small', attrs={'value': 21203}),
        op('const', [], 'alpha_full', attrs={'value': 32768}),
        op('const', [], 'scale', attrs={'value': 8192}),
        op('int.mul.wrap', ['x', 'alpha_small'], 'small_product'),
        op('int.mul.wrap', ['x', 'alpha_full'], 'full_product'),
        op('int.mul.wrap', ['z', 'scale'], 'scaled_base'),
        op('int.add.wrap', ['small_product', 'scaled_base'], 'small_value'),
        op('int.add.wrap', ['full_product', 'scaled_base'], 'full_value'),
        op('select', ['small', 'small_value', 'full_value'], 'value'),
    ]
    hb['term'] = {'op': 'ret', 'values': ['value']}
    eb = entry['blocks'][0]
    eb['ops'] = [
        op('const', [], 'alpha_small', attrs={'value': 21203}),
        op('compare.eq', ['f1', 'alpha_small'], 'small', 'bool'),
        op('call', ['f0', 'f2', 'small'], 'result',
           attrs={'function': 'q13_affine_value'}),
    ]
    assert entry['params'] == old['functions'][1]['params']
    assert eb['params'] == old['functions'][1]['blocks'][0]['params']
    assert eb['term'] == old['functions'][1]['blocks'][0]['term']
    assert new['exports'] == old['exports'] == ['q13_affine']
    assert len(hb['ops']) == 9 and len(eb['ops']) == 3
    assert all(f['effects'] == [] and len(f['blocks']) == 1 for f in new['functions'])
    new_bytes = (json.dumps(new, indent=2, sort_keys=True) + '\n').encode()
    pins = [retain('originals/q13_affine.v2.original.core.json', old_bytes),
            retain('core/q13_affine_aligned.core.json', new_bytes)]
    for source, dest, expected in [
        ('source/call_domain.py', 'source/call_domain.py',
         'e94d61d4537328c43436c576ef58c547fc3f507fdaee08966f3de7d7c8ff950f'),
        ('first_workloads/WORKLOAD_20.v2.json', 'workload/WORKLOAD_20.original.json',
         '61608c4ffb4413e67a1fa13566a51a59db3ce469ce419f2c719b4ff37c944724'),
    ]:
        b = (OLD / source).read_bytes()
        assert sha(b) == expected
        pins.append(retain(dest, b))
    patch = ''.join(difflib.unified_diff(
        old_bytes.decode().splitlines(keepends=True),
        new_bytes.decode().splitlines(keepends=True),
        fromfile='frozen-v2/core/q13_affine.core.json',
        tofile='source-only-v3/core/q13_affine_aligned.core.json'))
    pins.append(retain('SOURCE_DIFF.patch', patch.encode()))
    domain = (OUT / 'source/call_domain.py').read_bytes()
    parsed = ast.parse(domain, filename='source/call_domain.py')
    compile(parsed, 'source/call_domain.py', 'exec')
    compile(ast.parse(Path(__file__).read_bytes(), filename=__file__), __file__, 'exec')
    report = {
        'schema': 'ndu.q13.affine-terminal-alignment.static.v3',
        'status': 'SOURCE_ONLY_NOT_ADMITTED',
        'source_operations': 12, 'expanded_operations': 11,
        'source_call_sites': 1, 'expanded_calls': 1,
        'functions': 2, 'blocks': 2, 'export': 'q13_affine',
        'entry_argument_words': 6, 'core_executions': 0,
        'SMT_executions': 0, 'native_executions': 0,
        'expected_values_computed': 0, 'workload_semantics_changed': False,
        'AST_compile_only': ['source/call_domain.py', 'authoring/make_affine_alignment.py'],
        'domain_source_unchanged': True,
        'raw_core_sha256_is_not_service_canonical_sha256': True,
        'pins': pins,
    }
    retain('STATIC_SOURCE_REPORT.json',
           (json.dumps(report, indent=2, sort_keys=True) + '\n').encode())
    print(json.dumps({'status': report['status'], 'core': pins[1],
                      'source_operations': 12, 'expanded_operations': 11,
                      'Core_SMT_native_executions': 0}))


if __name__ == '__main__':
    build()
