"""Create-only JSON/source metadata authoring; no Core/checker/VM execution."""
import ast
import copy
import difflib
import hashlib
import json
import os
from pathlib import Path

ROOT = Path('/workspace/scratch/29c21622cfa1')
OUT = Path('/dev/shm/runtime_hia_q13_split_constants_v2')
OLD = ROOT / 'ndu_text_q13_hia_composed_v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + '\n').encode('utf-8')


def write(name, raw):
    path = OUT / name
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert path.read_bytes() == raw
    return {'path': name, 'bytes': len(raw), 'sha256': sha(raw)}


def op(name, args, out, typ='u64', attrs=None):
    return {'op': name, 'args': args, 'attrs': {} if attrs is None else attrs,
            'out': [{'name': out, 'type': typ}]}


def fn(name, params, ops, result):
    return {'name': name, 'params': params, 'returns': ['u64'], 'effects': [],
            'entry': 'entry', 'blocks': [{'id': 'entry', 'params': copy.deepcopy(params),
                                        'ops': ops, 'term': {'op': 'ret', 'values': [result]}}]}


def counts(document):
    fs = {x['name']: x for x in document['functions']}
    def expanded(name):
        total = calls = 0
        for item in fs[name]['blocks'][0]['ops']:
            if item['op'] == 'call':
                n, c = expanded(item['attrs']['function'])
                total += n
                calls += c + 1
            else:
                total += 1
        return total, calls
    operations = [item for f in fs.values() for item in f['blocks'][0]['ops']]
    n, c = expanded(document['exports'][0])
    return {'functions': len(fs), 'blocks': len(fs),
            'source_operations': len(operations),
            'source_call_sites': sum(x['op'] == 'call' for x in operations),
            'expanded_operations_structural': n, 'expanded_calls_structural': c,
            'max_abi_words': max(len(x['params']) for x in fs.values()),
            'operation_names': sorted(set(x['op'] for x in operations)),
            'official_admission_or_proof_executed': False}


old_raw = (OLD / 'core/text_q13_composed.core.json').read_bytes()
assert len(old_raw) == 11338 and sha(old_raw) == '8098724e7a7fda28df69e5ea7992a3b114ca04706ada0f0f8b4e63d5c685ebff'
old = json.loads(old_raw)
write('provenance/text_q13_composed_v1.core.original.json', old_raw)
helper, entry = copy.deepcopy(old['functions'])
sum_entry = copy.deepcopy(entry)
sum_entry['name'] = 'q13_sum'
prefix = entry['blocks'][0]['ops'][:21]
assert prefix[-1]['out'][0]['name'] == 'total'
sum_entry['blocks'][0]['ops'] = [copy.deepcopy(x) for x in prefix
                                  if x['out'][0]['name'] != 'scale']
sum_entry['blocks'][0]['term']['values'] = ['total']
sum_core = {'schema': old['schema'], 'module': 'ndu_q13_split_sum_v2',
            'exports': ['q13_sum'], 'functions': [helper, sum_entry]}
assert sum_core['functions'][0] == old['functions'][0]

hp = [{'name': 'x', 'type': 'u64'}, {'name': 'small', 'type': 'bool'}]
hs = [op('const', [], 'alpha_small', attrs={'value': 21203}),
      op('const', [], 'alpha_full', attrs={'value': 32768}),
      op('int.mul.wrap', ['x', 'alpha_small'], 'small_product'),
      op('int.mul.wrap', ['x', 'alpha_full'], 'full_product'),
      op('select', ['small', 'small_product', 'full_product'], 'product')]
es = [op('const', [], 'alpha_small', attrs={'value': 21203}),
      op('const', [], 'scale', attrs={'value': 8192}),
      op('compare.eq', ['f1', 'alpha_small'], 'small', 'bool'),
      op('call', ['f0', 'small'], 'scaled_total', attrs={'function': 'q13_alpha_scale'}),
      op('int.mul.wrap', ['f2', 'scale'], 'scaled_base'),
      op('int.add.wrap', ['scaled_total', 'scaled_base'], 'result')]
affine_core = {'schema': old['schema'], 'module': 'ndu_q13_split_affine_v2',
               'exports': ['q13_affine'],
               'functions': [fn('q13_alpha_scale', hp, hs, 'product'),
                             fn('q13_affine', copy.deepcopy(entry['params']), es, 'result')]}

core_pins = {}
for role, document in [('sum', sum_core), ('affine', affine_core)]:
    raw = encoded(document)
    core_pins[role] = write('core/q13_' + role + '.core.json', raw)
    delta = ''.join(difflib.unified_diff(old_raw.decode().splitlines(True),
                                        raw.decode().splitlines(True),
                                        fromfile='v1/text_q13_composed.core.json',
                                        tofile='v2/q13_' + role + '.core.json'))
    write('diffs/COMPOSED_TO_' + role.upper() + '.patch', delta.encode())

evidence_path = ROOT / 'root_q13_hia_composed_service_v1/NATIVE_EVIDENCE_00.complete.json'
evidence_raw = evidence_path.read_bytes()
assert len(evidence_raw) == 32782 and sha(evidence_raw) == '0ba8b3a59b3781f96706455a794cadd07fafe6a9247cacf2a29311a4e009972f'
evidence_pin = write('provenance/NATIVE_EVIDENCE_00.complete.original.json', evidence_raw)
evidence = json.loads(evidence_raw)
assert evidence['outcome'] == 'unknown' and evidence['proof_binding']['status'] == 'unknown'
checker_raw = (OLD / 'upstream/hia_safe_core.deployed_identity.py').read_bytes()
assert sha(checker_raw) == 'fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78'
assert evidence['validation']['checker']['source_identity']['hia_safe_core.py'] == sha(checker_raw)
checker_pin = write('provenance/hia_safe_core.deployed_identity.original.py', checker_raw)
alpha_raw = (ROOT / 'runtime_hia_q13_native_unknown_review_v1/ALL_752_ALPHA_SAVED_WORDS.json').read_bytes()
assert sha(alpha_raw) == '42709ad13d21f83b8026d8ff34af68c7cc0650b4bb30ee3038e3f4c3727ec467'
alpha_pin = write('provenance/ALL_752_ALPHA_SAVED_WORDS.original.json', alpha_raw)
alpha = json.loads(alpha_raw)
assert len(alpha['classes']) == 752 and alpha['counts'] == {'21203': 4, '32768': 748}

policy = {'schema': 'ndu.q13.split.closed-call-policy.v2',
          'cores': core_pins,
          'entry_signature': ['u64', 'u64', 'u64', 'u64', 'u64', 'bool'],
          'roles': {
              'sum': {'entry': 'q13_sum', 'mode_required': False,
                      'alpha_restriction': None, 'calls': 3760, 'batches': list(range(20))},
              'affine': {'entry': 'q13_affine', 'mode_required': True,
                         'alpha_argument_index': 1, 'alpha_u64_decimal_allowed': ['21203', '32768'],
                         'calls': 752, 'batches': list(range(20, 24))}},
          'caller_rejection': 'source/call_domain.py:admit_case and admit_workload; required before any submission',
          'outside_domain': 'rejected without mutation or dispatch; no coercion, default alpha, or proof claim',
          'core_all_input_proof_obligation': 'unchanged official all-input proof of each new Core against its exact ELF; does not prove old/new equivalence outside the declared call domain',
          'native_current_status': 'not_registered_not_proved_not_evaluated',
          'native_actual_returns': 0,
          'batch_case_count': 188, 'contexts': 24, 'calls': 4512, 'classes': 752,
          'composition_edges': 3760, 'global_case_formula': '6*class_index+step',
          'sum_route': 'divmod(5*class_index+step,188), step in 0..4',
          'affine_route': '(20+class_index//188,class_index%188), step=5',
          'reader_join': '(batch,case_in_batch) through full MAP to retained global_case; never batch*188+case_in_batch',
          'workload_schema': 'hepta.hia.agent.workload.v1',
          'u64_transport': 'original Python JSON decimal integer bytes, passed as raw/base64; MAP and actual normalized receipts use canonical decimal strings',
          'old_alpha_inventory': alpha_pin, 'old_unknown_evidence': evidence_pin,
          'official_validation_profile': evidence['proof_binding']['profile'],
          'official_service_profile': evidence['service_profile'],
          'official_artifact_profile': evidence['profile'],
          'old_native_seconds_limit': 60,
          'profile_checker': checker_pin,
          'source_static_counts': {'old': counts(old), 'sum': counts(sum_core), 'affine': counts(affine_core)}}
write('CALL_DOMAIN.json', encoded(policy))
source = (OUT / 'source/call_domain.py').read_bytes()
tree = ast.parse(source, filename='source/call_domain.py')
compile(tree, 'source/call_domain.py', 'exec')
report = {'schema': 'ndu.q13.split.source-static.v2', 'passed': True,
          'scope': 'JSON source structure, original identities, one AST/compile-only; no source import or candidate execution',
          'cores': core_pins, 'counts': policy['source_static_counts'],
          'signed_helper_object_exact': sum_core['functions'][0] == old['functions'][0],
          'sum_prefix_exact_except_unused_scale': True,
          'known_allowed_operations_source': checker_pin,
          'call_domain_ast': {'path': 'source/call_domain.py', 'bytes': len(source), 'sha256': sha(source)},
          'source_function_calls': 0, 'Core_calls': 0, 'native_calls': 0,
          'compiler_or_checker_admission': False}
write('authoring/STATIC_REPORT.json', encoded(report))
print(json.dumps({'cores': core_pins, 'counts': policy['source_static_counts'],
                  'ast_only': True}, sort_keys=True))
