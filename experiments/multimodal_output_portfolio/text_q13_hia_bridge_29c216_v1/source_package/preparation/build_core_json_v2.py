"""Author/inspect JSON structure only; no Core execution or HIA invocation."""
from pathlib import Path
import ast
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = Path('/workspace/scratch/29c21622cfa1/root_text_q24_hia_feasibility_v1')

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def save(rel, raw):
    p = ROOT / rel
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != raw:
        raise IOError('source JSON full readback')
    return {'path': rel, **pin(raw)}

def jsave(rel, x):
    return save(rel, (json.dumps(x, sort_keys=True, indent=2) + '\n').encode())

def main():
    returned = json.loads((UPSTREAM / 'SCALAR_CALL_TEST_SOURCE_GITHUB.original.json').read_bytes())['response']['structuredContent']
    if returned['encoding'] != 'utf-8' or returned['sha'] != '4866c6ae5c44f92da3b24ecc9a486ca6bea429c4':
        raise ValueError('actual upstream response encoding/identity')
    witness = returned['content'].encode()
    blob = hashlib.sha1(b'blob ' + str(len(witness)).encode() + b'\0' + witness).hexdigest()
    if blob != '4866c6ae5c44f92da3b24ecc9a486ca6bea429c4':
        raise ValueError('exact upstream export-schema witness')
    tree = ast.parse(witness)
    witnesses = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and k.value == 'exports' and isinstance(v, ast.List):
                    if all(isinstance(x, ast.Constant) and type(x.value) is str for x in v.elts):
                        witnesses.append({'line': n.lineno, 'exports': [x.value for x in v.elts]})
    if not any(x['exports'] == ['fn0'] for x in witnesses) or not any(x['exports'] == ['entry'] for x in witnesses):
        raise ValueError('explicit export string-list examples missing')
    witness_pin = save('read_documents/EXPORT_TEST_SOURCE.upstream.original.py.txt', witness)
    catalog_raw = (ROOT / 'read_documents/CORE_V9_OPCODE_CATALOG.original.json').read_bytes()
    catalog = json.loads(catalog_raw)
    if pin(catalog_raw)['sha256'] != '695cf9e33444915c8e83d2d5f8af4c7da367c1c1c6d82a0d9be379a0748407d1':
        raise ValueError('actual Core v9 opcode bytes')
    opspec = {x['name']: x for x in catalog['instructions']}
    plan = json.loads((ROOT / 'read_documents/BRIDGE_OPERATION_PLAN.original.json').read_bytes())
    functions = []
    for original in plan['functions']:
        name = 'text_q13' if original['name'] == 'main' else original['name']
        ops = []
        for op in original['ops']:
            attrs = {'value': op['literal']} if op['op'] == 'const' else {'function': op['callee']} if op['op'] == 'call' else {}
            ops.append({'op': op['op'], 'args': op['args'], 'out': [{'name': op['name'], 'type': op['out_type']}], 'attrs': attrs})
        functions.append({'name': name, 'params': original['params'], 'returns': [original['result_type']],
            'effects': ['trap'], 'entry': 'entry', 'blocks': [{'id': 'entry', 'params': original['params'],
                'ops': ops, 'term': {'op': 'ret', 'values': [original['term']['value']]}}]})
    core = {'schema': 'hepta.hia.program.v9', 'module': 'ndu_text_q13_v1', 'exports': ['text_q13'], 'functions': functions}
    signatures = {x['name']: x for x in functions}
    checks, counts, shifts = [], {}, []
    for fn in functions:
        block = fn['blocks'][0]
        if fn['params'] != block['params'] or fn['entry'] != block['id'] or fn['effects'] != ['trap']:
            raise ValueError('exact entry params/effect shape')
        env = {x['name']: x['type'] for x in fn['params']}
        constants, required = {}, set()
        for i, op in enumerate(block['ops']):
            spec = opspec[op['op']]
            if set(op['attrs']) != set(spec['attributes']) or len(op['out']) != 1:
                raise ValueError('exact opcode attributes/result arity')
            types = [env[a] for a in op['args']]
            out = op['out'][0]
            if out['name'] in env:
                raise ValueError('unique SSA result')
            if op['op'] == 'const':
                if types or out['type'] != 'u64' or type(op['attrs']['value']) is not int or not 0 <= op['attrs']['value'] < 1 << 64:
                    raise ValueError('u64 literal')
                constants[out['name']] = op['attrs']['value']
            elif op['op'] == 'call':
                callee = signatures[op['attrs']['function']]
                if fn['name'] != 'text_q13' or callee['name'] != 'sum4' or types != [p['type'] for p in callee['params']] or [out['type']] != callee['returns']:
                    raise ValueError('fixed acyclic call signature')
                required.update(callee['effects'])
            elif op['op'] == 'select':
                if types != ['bool', 'u64', 'u64'] or out['type'] != 'u64':
                    raise ValueError('select order/type')
            elif op['op'] == 'compare.ne':
                if types != ['u64', 'u64'] or out['type'] != 'bool':
                    raise ValueError('compare type')
            else:
                if types != ['u64', 'u64'] or out['type'] != 'u64':
                    raise ValueError('binary unsigned opcode type')
            if op['op'] == 'int.shr.checked':
                shift = constants.get(op['args'][1])
                if type(shift) is not int or not 0 <= shift < 64:
                    raise ValueError('fixed shift amount')
                shifts.append({'function': fn['name'], 'op_index': i, 'shift': shift})
            required.update(spec['effects'])
            env[out['name']] = out['type']
            checks.append({'function': fn['name'], 'index': i, 'opcode': op['op'], 'static_signature_passed': True})
        if required != set(fn['effects']) or [env[x] for x in block['term']['values']] != fn['returns']:
            raise ValueError('complete effect or return signature')
        counts[fn['name']] = len(block['ops'])
    calls = sum(o['op'] == 'call' for f in functions for o in f['blocks'][0]['ops'])
    expanded = counts['text_q13'] + calls * counts['sum4']
    if counts != {'sum4': 37, 'text_q13': 26} or sum(counts.values()) != 63 or calls != 4 or expanded != 174:
        raise ValueError('fixed source/expanded counts')
    core_pin = jsave('core/text_q13.core.json', core)
    jsave('core/STATIC_CORE_STRUCTURE.json', {'schema': 'ndu.text-q13-hia.static-core-structure.v1',
        'core': core_pin, 'opcode_catalog': pin(catalog_raw), 'source_ops': 63, 'function_ops': counts,
        'source_calls': calls, 'expanded_including_call_sites': expanded, 'expanded_calls_replaced': 170,
        'functions': 2, 'blocks': 2, 'export': 'text_q13', 'max_arguments': 6,
        'unsigned_u64_and_bool_only': True, 'effects_each': ['trap'], 'constant_shifts': shifts,
        'signature_checks': checks, 'export_schema_witness': {'file': witness_pin, 'upstream_git_blob': blob, 'examples': witnesses},
        'official_Core_admission_called': False, 'Core_or_quantizer_execution': 0,
        'HIA_scalar_call_proof_obtained': False, 'native_execution_admission_obtained': False,
        'witness_is_not_asserted_identical_to_installed_checker_source': True})
    print(json.dumps({'core': core_pin, 'source_operations': 63, 'expanded_operations': expanded, 'candidate_execution': 0}))

if __name__ == '__main__':
    main()
