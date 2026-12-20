import difflib
import hashlib
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
count = 0


def check(ok, label):
    global count
    count += 1
    if not ok:
        raise AssertionError(label)


def verify(row, path=None):
    p = Path(path or row['path'])
    b = p.read_bytes()
    check(len(b) == row['bytes'], str(p) + ' bytes')
    check(hashlib.sha256(b).hexdigest() == row['sha256'], str(p) + ' SHA256')
    check(hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() == row['git_blob'], str(p) + ' Git identity')
    return b


delivery = json.loads((BASE / 'DELIVERY.json').read_text())
for r in delivery['files']:
    verify(r, BASE / r['name'])
check(len(delivery['files']) == 13, 'whole payload')
process = json.loads((BASE / 'PROCESS.json').read_text())
spec = json.loads(verify(process['input']))
source = verify(spec['source']).decode()
index = json.loads(verify(spec['input_index']))
inputs = index['inputs']
check(len(inputs) == 49, 'complete external index')
for r in inputs.values():
    verify(r)
check(sum(r['bytes'] for r in inputs.values()) == 4897033, 'input bytes')
check(len((BASE / 'INPUT.json').read_bytes()) <= 16384, 'original stdin cap')
check(not Path(spec['output']).exists(), 'science has not created output namespace')
old_input = json.loads(Path(inputs['current_strict_input']['path']).read_text())
check(len(old_input['inputs']) == 27, 'original external index')
check(all(inputs[k] == v for k, v in old_input['inputs'].items()), 'all 27 original inputs unchanged')
old_source = Path(inputs['current_strict_source']['path']).read_text()
expected_diff = ''.join(difflib.unified_diff(old_source.splitlines(True), source.splitlines(True),
    fromfile='continuous_policy_shared90_strict_real_v1/certify_heads.py',
    tofile='continuous_policy_shared90_endpoint_repair_strict_real_v1/certify_repair_heads.py'))
check(expected_diff == (BASE / 'SOURCE.diff').read_text(), 'full reviewed diff exactly reconstructs new source')


def blocks(text):
    lines = text.splitlines(True)
    out = {}
    for i, line in enumerate(lines):
        m = re.match(r'^def (\w+)\(', line)
        if not m:
            continue
        end = i + 1
        while end < len(lines) and (not lines[end].strip() or lines[end][0].isspace()):
            end += 1
        out[m[1]] = ''.join(lines[i:end]).rstrip()
    return out


old_blocks, new_blocks = blocks(old_source), blocks(source)
same = [name for name, body in old_blocks.items() if new_blocks.get(name) == body]
check(len(old_blocks) == 27 and len(same) == 22, '22 unchanged literal function bodies')
for name in ['work', 'limits', 'catalogue', 'nearest_cell', 'projected115', 'domain90']:
    check(name in same, 'preserved ' + name)
check('from __future__' not in source, 'repository Python convention')
budget = json.loads((BASE / 'WORK_BUDGET.json').read_text())
check(budget['work_cpu_seconds'] == 25 and budget['work_wall_seconds'] == 40, 'original work budgets')
check(budget['address_space_bytes'] == 536870912 and budget['max_total_output_bytes'] == 4194304, 'original memory/output caps')
check(spec['expected_counts'] == budget['expected_kernel_counts'], 'kernel work')
check(spec['auxiliary_expected_counts'] == budget['auxiliary_expected_counts'], 'auxiliary work')
check(spec['provenance_expected_counts'] == budget['provenance_expected_counts'], 'complete bounded provenance work')
out = {
    'schema': 'hepta.root.endpoint-repair-strict-preflight.v1',
    'normal': True, 'checks': count, 'source': spec['source'],
    'input': process['input'], 'input_index': spec['input_index'],
    'external_inputs': 49, 'external_input_bytes': 4897033,
    'unchanged_literal_function_bodies': same,
    'full_diff_read_chunks': ['da7006', '2e509f', '584e53', '2b557c'],
    'header_read_chunk': '849523', 'contract_read_chunk': '116eb7',
    'science_executed': False, 'new_science_namespace_absent': True,
    'earlier_agent_metadata_session_36546': 'UNKNOWN after executor recovery; never treated as science or replayed',
}
(BASE / 'ROOT_PREFLIGHT.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(out, ensure_ascii=False))
