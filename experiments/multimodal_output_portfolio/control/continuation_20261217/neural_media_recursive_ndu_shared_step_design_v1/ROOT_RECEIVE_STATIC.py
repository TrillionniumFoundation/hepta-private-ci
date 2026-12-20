import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
checks = 0

def need(ok, why):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(why)

def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}

raw = (ROOT / 'DELIVERY.json').read_bytes()
need(identity(raw) == {'bytes': 13670, 'sha256': '84d5470465b4db3943016ff8c02c8989c3fe11728b798ea63f0b07fcfa1fcd41', 'git_blob': 'd459ddb3964dc2d7c609bc07b48460bc25fcc99d'}, 'exact frozen delivery')
delivery = json.loads(raw)
response = json.loads((ROOT / 'ROOT_GIT_DELIVERY.json').read_text())
need(response['isError'] is False, 'normal Git full fetch')
need(response['structuredContent']['content'].encode() == raw, 'complete immutable delivery bytes')
need(len(delivery['files']) == 19 and delivery['payload_bytes'] == 1007423, 'complete payload inventory')
total = 0
for name, pin in delivery['files'].items():
    path = ROOT / name
    need(path.resolve().parent == ROOT and not path.is_symlink(), 'direct normal artifact')
    body = path.read_bytes()
    need(identity(body) == {key: pin[key] for key in ('bytes', 'sha256', 'git_blob')}, 'full payload identity ' + name)
    total += len(body)
need(total == 1007423, 'complete payload byte sum')
spec = json.loads((ROOT / 'INPUT.json').read_bytes())
process = json.loads((ROOT / 'PROCESS.json').read_bytes())
budget = json.loads((ROOT / 'WORK_BUDGET.json').read_bytes())
need(spec['budget'] == budget['budget'] and spec['menu'] == budget['menu'], 'fixed same work contract')
need(identity((ROOT / 'INPUT.json').read_bytes()) == {k: process['input'][k] for k in ('bytes', 'sha256', 'git_blob')}, 'scientific argv input identity')
need(process['scientific_command']['args'] == ['-I', '-B', '-u', spec['sources']['run_full_theta_pair.py']['path'], '--input', spec['task_root'] + '/INPUT.json', '--input-sha256', process['input']['sha256']], 'exact one scientific invocation')
need(set(spec['sources']) == {p for p in delivery['files'] if p.endswith('.py')}, 'all ten pinned source dependencies')
for name, pin in spec['sources'].items():
    need(pin['path'] == spec['task_root'] + '/source/' + name, 'source destination')
    need({k: pin[k] for k in ('bytes', 'sha256', 'git_blob')} == identity((ROOT / name).read_bytes()), 'source bytepin')
need(len(set(spec['train_ids'] + spec['eval_ids'])) == 16, 'disjoint participants')
need(spec['menu']['parameter_words'] == 827123 and spec['menu']['steps_per_arm'] == 1 and spec['menu']['Torch_VJP_calls'] == 16, 'shared full parameter one-step design')
need(process['required_normal_work']['actual_context_trees'] == 80 and process['required_normal_work']['cold_context_byte_matches'] == 32, 'fixed actual and cold work')
need(not (ROOT / 'actual_one').exists(), 'no local new scientific output')
result = {'normal_static_reception': True, 'checks': checks, 'payloads': 19, 'payload_bytes': total,
          'delivery_git_blob': 'd459ddb3964dc2d7c609bc07b48460bc25fcc99d',
          'ROOT_full_read': ['shared_ndu_step.py', 'actual_ndu_assessment.py', 'run_full_theta_pair.py', 'THEORY_ZH.md', 'README_ZH.md', 'RECEPTION_PLAN.md', 'INPUT.json', 'PROCESS.json', 'WORK_BUDGET.json'],
          'source_imports_or_scientific_execution': False, 'peer_pending_at_this_record': True,
          'actual_run_pending': True, 'global_optimization_or_training_success_claimed': False}
(ROOT / 'ROOT_STATIC_REVIEW.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
