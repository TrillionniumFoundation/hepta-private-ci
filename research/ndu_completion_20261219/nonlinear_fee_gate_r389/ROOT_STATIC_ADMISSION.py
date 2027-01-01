from pathlib import Path
from fractions import Fraction
import ast
import difflib
import hashlib
import json

ROOT = Path('/workspace/scratch/282018167c22')
HERE = ROOT / 'r388_saved_fee_gate8_source_v1'

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def oid(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def package(path, expected):
    raw = path.read_bytes()
    assert (len(raw), pin(raw)['sha256'], oid(raw)) == expected
    rows = json.loads(raw)['files']; names = set()
    for row in rows:
        assert row['name'] not in names
        names.add(row['name'])
        data = row['text'].encode()
        assert pin(data) == {k: row[k] for k in ('bytes', 'sha256')}
        assert (path.parent / row['name']).read_bytes() == data
    return raw, {r['name']: r['text'].encode() for r in rows}

base_raw, base = package(ROOT / 'r386_nonlinear_fee_gate_source_v1/PACKAGE.complete.json',
    (269248, 'eede41a999720df23318d4f4b8a2f65929c87e30b832c43b5cb47a398ea862fa',
     '83cde8ec89ba4a55b751356a30cefee9999a9a9b'))
physical_raw, physical = package(HERE / 'PACKAGE.complete.json',
    (1980378, 'd81e550e019ded3ba3abd84cb87e102be0ec2180fa590011373681c2dfcbf3dc',
     'ef96b5cbae3a3b5f17ac42bc520d55915aa0079b'))
assert (len(base), len(physical)) == (30, 29)
modules = ['exact_fee_gate_adapter.py', 'nonlinear_fee_gate.py',
           'nonlinear_fee_gate_saved.py', 'qualify_saved_fee_gate8.py']
for name in modules:
    assert base[name] == physical['source/' + name]
    ast.parse(base[name], filename=name)
parent = ROOT / 'r388_nonlinear_source_v2'
old_owner = (parent / 'RUN_OWNER.py').read_bytes()
new_owner = physical['RUN_OWNER.py']
assert physical['before/RUN_OWNER.py'] == old_owner
assert physical['RUN_ONCE.py'] == physical['before/RUN_ONCE.py'] == (parent / 'RUN_ONCE.py').read_bytes()
old_ast, new_ast = ast.parse(old_owner), ast.parse(new_owner)
def top_map(tree):
    return {n.name: ast.dump(n, include_attributes=False) for n in tree.body if isinstance(n, ast.FunctionDef)}
before_funcs, after_funcs = top_map(old_ast), top_map(new_ast)
assert set(before_funcs) == set(after_funcs)
assert [k for k in before_funcs if before_funcs[k] != after_funcs[k]] == ['main']
def filtered(tree):
    result = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name == 'main':
            continue
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            continue
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ('INPUT_CAP', 'RESULT_CAP', 'INPUT_NAMES') for t in n.targets):
            continue
        result.append(ast.dump(n, include_attributes=False))
    return result
assert filtered(old_ast) == filtered(new_ast)
expected_diff = ''.join(difflib.unified_diff(old_owner.decode().splitlines(True), new_owner.decode().splitlines(True),
    fromfile='before/RUN_OWNER.py', tofile='after/RUN_OWNER.py'))
assert expected_diff.encode() == physical['diffs/RUN_OWNER.py.patch']
freeze_raw = physical['RUN_FREEZE.json']; freeze = json.loads(freeze_raw)
assert pin(freeze_raw) == {'bytes': 3237, 'sha256': 'f7ae918df547418ba3ae90d55deed3e7d1640f791dc3728fbdc019b9b83cd847'}
assert freeze['limits'] == (json.loads((parent / 'RUN_FREEZE.json').read_text())['limits'] | {'free_disk_floor': 268435456})
assert len(freeze['files']) == 8 and len(freeze['inputs']) == 3
for name, expected_pin in (freeze['files'] | freeze['inputs']).items():
    assert pin(physical[name]) == expected_pin
assert physical['inputs/NONLINEAR_RESULT.original.json'] == (ROOT / 'r388_nonlinear_history_execution_v2/actual_v1/RESULT.json').read_bytes()
assert physical['inputs/ROOT_SAVED_JOIN.original.json'] == (parent / 'ROOT_SAVED_JOIN.json').read_bytes()
assert physical['inputs/SAVED_FIXED8_INPUT.json'] == base['SAVED_FIXED8_INPUT.json']
actual = json.loads(physical['inputs/NONLINEAR_RESULT.original.json'])
accepted = json.loads(physical['inputs/ROOT_SAVED_JOIN.original.json'])
contract = json.loads(physical['inputs/SAVED_FIXED8_INPUT.json'])
assert actual['status'] == accepted['status'] == 'PASS'
assert actual['sources_before'] == actual['sources_after'] == contract['source_pins']
assert actual['interpreter_before'] == actual['interpreter_after'] == contract['interpreter_pin']
assert accepted['actual'] == contract['result_pin'] == pin(physical['inputs/NONLINEAR_RESULT.original.json'])
paper_rows = []
for saved, item in zip(actual['qualification']['cases'][:8], contract['cases'], strict=True):
    gain_pair = saved['candidate_journal']['result']['initial_gain_lower']
    assert gain_pair == saved['candidate_journal']['gain_lower']['root']
    gain = Fraction(int(gain_pair[0]), int(gain_pair[1]))
    setup = saved['input']['problem']['fields'].get('setup')
    if setup is None:
        extra = Fraction(0)
    else:
        upper = setup['fields']['incremental_candidate_cost']['fields']['hi']
        extra = Fraction(int(upper['numerator_hex'], 16), int(upper['denominator_hex'], 16))
    scaled_gain, scaled_extra = gain * (1 << 61), extra * (1 << 61)
    assert scaled_gain.denominator == scaled_extra.denominator == 1
    words = [str(scaled_gain.numerator), '0', str(scaled_extra.numerator)]
    assert words == item['expected_words'] and (gain > extra) is item['expected_decision']
    assert all(0 <= int(word) < 1 << 64 for word in words)
    paper_rows.append({'id': saved['id'], 'words': words, 'decision': gain > extra})
assert sum(r['decision'] for r in paper_rows) == 4
request = json.loads(physical['LOCAL_REQUEST.json'])
launch = json.loads(physical['LAUNCH_REQUEST.json'])
assert request['operation_key'] == freeze['operation_key'] == 'ndu-nonlinear-fee-gate-saved8-282018-r388-v1'
assert request['executable'] == freeze['interpreter']['path']
assert request['argv'] == ['-I', '-S', '-B', freeze['execution_root'] + '/RUN_ONCE.py', pin(freeze_raw)['sha256']]
assert request['execution_root'] == request['cwd'] == launch['workdir'] == freeze['execution_root']
assert set(request['materialization']['files']) == set(freeze['files']) | set(freeze['inputs']) | {'RUN_FREEZE.json'}
assert not Path(request['execution_root']).exists() and not Path(request['fresh_outer_directory']).exists()
interpreter = Path(request['executable'])
with interpreter.open('rb') as stream:
    interpreter_pin = {'bytes': interpreter.stat().st_size, 'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()}
assert interpreter_pin == freeze['interpreter']['pin']
result = {'status': 'ROOT_STATIC_ADMISSION_PASS_NOT_NEW_ACTUAL',
    'complete_source_packet': {'git_blob': oid(base_raw), **pin(base_raw), 'members': 30},
    'complete_physical_packet': {'git_blob': oid(physical_raw), **pin(physical_raw), 'members': 29},
    'runtime_modules_unchanged_and_AST_parsed': modules, 'unchanged_owner_helpers': len(before_funcs) - 1,
    'owner_main_diff_fully_reviewed': True, 'launcher_byte_identical': True,
    'fresh_interpreter_pin': interpreter_pin, 'freeze': pin(freeze_raw),
    'frozen_sources_and_contracts': 8, 'frozen_original_inputs': 3,
    'saved_rational_paper_word_join': paper_rows,
    'candidate_or_qualifier_imports': 0, 'H_risk_isqrt_native_model_provider_calls': 0,
    'input_result_recomputed': False, 'resource_floor_not_waived': True,
    'execution_roots_absent': True, 'scope': 'Fixed eight saved mathematical results only; physical generator, fee calibration and native execution remain separate.'}
(HERE / 'ROOT_STATIC_ADMISSION.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'status': result['status'], 'members_checked': 59, 'paper_rows': paper_rows}))
