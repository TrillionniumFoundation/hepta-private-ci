"""Root's source-only joins; no candidate imports, execution or target I/O."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path('/tmp/public_cohort_owner_peer_t2l8afk9')
OUT = Path('/tmp/ndu_root_recovery_r338_282018/COHORT_OWNER_ROOT_CHECKS.json')
checks = []


def check(name, condition):
    checks.append({'name': name, 'pass': bool(condition)})


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(name):
    return (BASE / name).read_bytes()


def doc(name):
    return json.loads(read(name))


bundle_raw = read('WORKFLOW_BUNDLE.json')
check('immutable owner pin', pin(bundle_raw) == {'bytes': 3610144,
    'sha256': '17b5ec1f5013f27a424880a867236aae6a48fce1129017fde5aeee972e377d14'})
owner = json.loads(bundle_raw)
members = {m['path']: m for m in owner['members']}
check('38 unique owner members', len(members) == len(owner['members']) == 38)
for name, member in members.items():
    raw = member['content_utf8'].encode('utf-8')
    check('member and disk identity: ' + name,
          pin(raw) == {k: member[k] for k in ('bytes', 'sha256')} and raw == read(name))

cfg, req, payload = doc('WRAPPER_CONFIG.json'), doc('H_REQUEST.public.json'), doc('H_STDIN.source-only.json')
check('request immutable pin', pin(read('H_REQUEST.public.json')) == {'bytes': 337875,
    'sha256': '6f7ee4d98f8b9f738111e14823e8211035056125da391e864e4de74f164ad2c0'})
check('exact stdout request source', req['args'] == ['-B', '-s', '-c', read('OUTER.py').decode()])
check('exact public stdin', req['stdin'].encode() == read('H_STDIN.source-only.json')
      and pin(read('H_STDIN.source-only.json')) == cfg['stdin_pin'])
check('H execution scope', req['host'] == 'rog' and req['cwd'] == '/home/qian-qi'
      and req['executable'] == cfg['python'] and req['env'] == cfg['environment']
      and req['idempotency_key'] == 'ndu-public-cohort-c7fa-282018-v1'
      and cfg['root'] == '/home/qian-qi/ndu-public-cohort-c7fa-282018-v1')
check('H limits', (req['timeout_seconds'], req['memory_max_bytes'], req['cpu_quota_percent'], req['nice'])
      == (1800, 2147483648, 100, 15))
check('single child and new interpreter', cfg['argv'][:5] == [cfg['python'], '-B', '-s', '-m', 'public_cohort.run']
      and cfg['cwd'] == cfg['root'] + '/source'
      and cfg['environment']['PYTHONPATH'] == cfg['cwd'])
candidate = doc('canonical/COHORT_BUNDLE.original.json')
cm = {m['path']: m for m in candidate['members']}
check('original scientific bundle', pin(read('canonical/COHORT_BUNDLE.original.json'))
      == {k: cfg['source_bundle'][k] for k in ('bytes', 'sha256')})
freeze, data = doc('deployment/SOURCE_FREEZE.json'), doc('deployment/DATA_FREEZE.json')
check('source freeze unchanged', read('deployment/SOURCE_FREEZE.json').decode() == cm['SOURCE_FREEZE.json']['content_utf8']
      and pin(read('deployment/SOURCE_FREEZE.json')) == cfg['source_freeze'])
check('data freeze unchanged', read('deployment/DATA_FREEZE.json').decode() == cm['DATA_FREEZE.json']['content_utf8'])
check('all 13 source identities', cfg['source_identity'] == freeze['source_files'] + freeze['dependency_files']
      and len(cfg['source_identity']) == 13)
check('profile and exact counts frozen', cfg['profile'] == freeze['profile']
      and all(cfg['profile']['limits'][k] == v for k, v in cfg['exact_counts'].items()))
check('15 UTF8 deployment objects only', len(payload['files']) == len(cfg['deployment_files']) == 15
      and payload['schema'] == cfg['deployment_schema'])
for row, expected in zip(payload['files'], cfg['deployment_files']):
    relative = Path(row['path'])
    raw = row['content'].encode('utf-8')
    check('bounded source payload: ' + row['path'], not relative.is_absolute() and '..' not in relative.parts
          and row['encoding'] == 'utf-8' and pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}
          and raw == read('deployment/' + row['path'])
          and row['content'] == cm[row['path']]['content_utf8'])
    if row['path'].endswith('.py'):
        ast.parse(raw)

old = doc('original/NATURAL_OUTER_RESULT.original.json')
check('accepted original natural execution', old['complete'] and old['candidate_complete']
      and old['child_returncode'] == 0 and not old['first_error'] and not old['cleanup_errors'])
check('original seven runtime physical identities', cfg['original_runtime_identity'] == old['runtime_before']
      == old['runtime_after'] and len(cfg['original_runtime_identity']) == 7)
old_inputs = {r['path']: r for r in old['source_before']}
check('original full input domain unchanged', old['source_before'] == old['source_after'])
check('sixteen original feature copies', len(cfg['feature_copies']) == len(data['runtime_feature_files']) == 16)
for row, saved in zip(cfg['feature_copies'], data['runtime_feature_files']):
    check('original feature identity: ' + str(row['context']), row['context'] == saved['context']
          and row['source'] == '/home/qian-qi/ndu-natural-fixed-c7fa-282018-v1/inputs/features/' + saved['path']
          and row['path'] == 'inputs/features/' + saved['path']
          and all(row[k] == saved[k] for k in ('bytes', 'sha256'))
          and row['original_identity'] == old_inputs[row['source']])
tree = ast.parse(read('OUTER.py'))
cfg_ast = next(n.value for n in tree.body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == 'CFG' for t in n.targets))
check('rendered CFG exact literal', ast.literal_eval(cfg_ast) == cfg)
old_tree = ast.parse(read('canonical/NATURAL_OUTER.body.py.in'))
new_tree = ast.parse(read('OUTER.body.py.in'))
old_functions = {n.name: ast.dump(n, include_attributes=False) for n in old_tree.body if isinstance(n, ast.FunctionDef)}
new_functions = {n.name: ast.dump(n, include_attributes=False) for n in new_tree.body if isinstance(n, ast.FunctionDef)}
for name in ('canonical', 'strict_json', 'metadata', 'fail', 'checkpoint', 'write_new', 'environment_files', 'run_child'):
    check('inherited function AST unchanged: ' + name, old_functions[name] == new_functions[name])
check('only one Popen call', sum(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
      and n.func.attr == 'Popen' for n in ast.walk(tree)) == 1)
imports = {n.names[0].name.split('.')[0] if isinstance(n, ast.Import) else n.module.split('.')[0]
           for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))}
check('owner stdlib imports only', imports <= {'hashlib', 'json', 'math', 'os', 'pathlib', 'platform',
      'selectors', 'stat', 'subprocess', 'sys', 'time', 'traceback'})
res = doc('OWNER_RESOURCE_RESERVES.json')
check('resource reserve exact joins', res['exact_counts'] == cfg['exact_counts']
      and res['wrapper_read_cap'] == cfg['read_bytes'] and res['wrapper_write_cap'] == cfg['wrapper_write_bytes']
      and res['wrapper_read_bound'] < res['wrapper_read_cap']
      and res['wrapper_write_bound'] < res['wrapper_write_cap']
      and res['candidate_normal_bound'] < res['candidate_normal_cap'])
check('full weight and baseline domain', len(cfg['checkpoints']) == 8
      and sum(x['bytes'] for x in cfg['checkpoints']) == 8071552
      and cfg['baseline_prediction'] == {'name': 'MEAN_FEATURE_BASELINE.f64le', 'bytes': 24576})
check('model counts and no quality threshold', [cfg['exact_counts'][k] for k in
      ('initializations', 'forwards', 'backwards', 'updates')] == [6, 200, 192, 192])
report = {'schema': 'ndu.public-cohort.root-source-review.v1', 'complete': all(c['pass'] for c in checks),
          'checks': checks, 'check_count': len(checks), 'candidate_imports': 0, 'model_entries': 0,
          'reference_entries': 0, 'H_entries': 0, 'owner_source_full_read_lines': 655,
          'owner_delta_full_read_lines': 424, 'source_scope': 'frozen original task; no decoder cache or fold'}
OUT.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n')
print(json.dumps({'complete': report['complete'], 'check_count': len(checks),
                  'failed': [c['name'] for c in checks if not c['pass']], 'report': str(OUT), **pin(OUT.read_bytes())}))
if not report['complete']:
    raise SystemExit(1)
