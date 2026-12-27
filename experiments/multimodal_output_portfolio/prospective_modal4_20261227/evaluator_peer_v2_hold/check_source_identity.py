"""Independent byte/AST checks only. Never imports or executes a candidate."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/29c21622cfa1')
SOURCE = BASE / 'ndu_modal4_prospective_evaluator_v2'
OUT = Path(__file__).resolve().parent
CHECKS = []

def pin(path):
    b = path.read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def check(label, condition):
    CHECKS.append({'name': label, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(label)

def load(path):
    return json.loads(path.read_bytes())

def manifest(root, filename, expected_sha, count):
    path = root / filename
    check(str(path) + ':manifest_sha', pin(path)['sha256'] == expected_sha)
    entries = load(path)['files']
    check(str(root) + ':count', len(entries) == count)
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    check(str(root) + ':exact_members', actual == set(entries) | {filename})
    for name, expected in sorted(entries.items()):
        p = root / name
        check(str(p) + ':complete_bytes_sha', not p.is_symlink() and pin(p) == expected)
    return entries

def main():
    science = SOURCE / 'frozen_source'
    mf = '735052e06ae5cb3217c2960542ff9998d340a84c74dfe051ff1143ff9d2c6b6d'
    ef = '1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505'
    sm = manifest(science, 'SOURCE_MANIFEST.json', mf, 177)
    em = manifest(SOURCE / 'execution', 'EXECUTOR_MANIFEST.json', ef, 3)
    parsed = []
    for root, entries in ((science, sm), (SOURCE / 'execution', em)):
        for rel in sorted(entries):
            if rel.endswith('.py'):
                ast.parse((root / rel).read_bytes(), filename=str(root / rel))
                parsed.append(str(root / rel))
    check('all128_python_AST_without_import_compile_or_call', len(parsed) == 128)
    for label, dependency in load(SOURCE / 'DEPENDENCIES_EXACT.json').items():
        old = Path(dependency['original_root'])
        new = science / dependency['destination']
        for name, expected in dependency['files'].items():
            check(label + ':' + name, pin(old / name) == pin(new / name) == expected)
    gpu = load(SOURCE / 'GPU_INHERITANCE.json')
    for name, expected in gpu['copied_members'].items():
        new = science / gpu['destination'] / name
        old = (Path(gpu['metadata_originals'][name]['original']) if name in gpu['metadata_originals']
               else Path(gpu['source_root']) / name)
        check('GPU_V3:' + name, pin(old) == pin(new) == expected)
    check('GPU45_original_members', len(gpu['copied_members']) == 45)
    bridge = BASE / 'ndu_modal4_prospective_bridge_v2'
    for name, expected in load(SOURCE / 'DEPENDENCIES_PINNED.json')['dependencies']['bridge']['files'].items():
        old = bridge / name.replace('source/bridge/', 'source/')
        check('bridge:' + name, pin(old) == pin(science / name) == expected)
    published = load(SOURCE / 'PUBLICATION_FILES.json')
    check('publication218', len(published['files']) == 218)
    total = 0
    for name, expected in published['files'].items():
        got = pin(SOURCE / name)
        check('publication:' + name, got == expected)
        total += got['bytes']
    check('publication_bytes1964172', total == published['bytes'] == 1964172)
    plan = load(SOURCE / 'PLAN.json')
    # Source stage fields were read directly; no candidate constants are evaluated.
    check('stage_names', set(plan['stages']) == {'G','R','T','S'})
    keys, outputs = [], []
    for stage, spec in plan['stages'].items():
        t = SOURCE / 'templates_frozen'
        request = load(t / ('PENDING_NORMAL_' + stage + '.json'))
        publication = load(t / ('ROOT_PUBLICATION_' + stage + '.template.json'))
        binding = load(t / ('ROOT_BINDING_' + stage + '.template.json'))
        argv = request['args']
        opts = {argv[i]: argv[i+1] for i in range(3, len(argv), 2)}
        check(stage + ':resource_plan', request['host'] == 'rog' and request['executable'] == '/usr/bin/python3.14'
              and request['cpu_quota_percent'] == 100 and request['nice'] == 15
              and request['memory_max_bytes'] == 2 << 30 and request['timeout_seconds'] == spec['normal_seconds'])
        check(stage + ':unique_fixed_paths', request['cwd'] == plan['root']
              and opts['--output'] == plan['root'] + '/' + spec['output']
              and request['idempotency_key'] == spec['normal_key']
              and opts['--source-manifest'] == mf and opts['--executor-manifest'] == ef
              and opts['--stage'] == stage)
        check(stage + ':pending_not_fabricated', publication['commit'] is None
              and publication['source_full_readback_passed'] is False
              and publication['actual_checkpoint_export_verified'] is False
              and binding['model_freeze_identity'] is None and 'PENDING' in opts['--published-commit'])
        keys.append(request['idempotency_key']); outputs.append(opts['--output'])
    check('four_separate_keys_outputs', len(set(keys)) == len(set(outputs)) == 4)
    review = load(SOURCE / 'REVIEW_MAP.json')
    readlist = {}
    for name in review['new_own_runtime_modules']:
        readlist['frozen_source/' + name] = dict(pin(science / name), semantic_scope='full new source, independently read')
    for name in ('execution/execute_n7.py', 'execution/n7_supervise.py'):
        readlist[name] = dict(pin(SOURCE / name), semantic_scope='full executor/supervisor, independently read')
    for name in review['unchanged_bridge_modules']:
        scope = ('full unchanged bridge helper, independently read' if not name.endswith('pe_checkpoint.py')
                 else 'load_words section read; full byte identity against prior independently reviewed bridge')
        readlist['frozen_source/' + name] = dict(pin(science / name), semantic_scope=scope)
    for name, scope in {
        'vendor_b2/research/mm4_fees.py': 'full fee mapping and exact Fraction record',
        'vendor_b2/runner/mm4_public.py': 'full projection and public save',
        'vendor_b2/runner/mm4_readback.py': 'Session and complete read_all consumer blocks',
        'vendor_b2/runner/mm4_typed.py': 'validate/materialize/restore_live/compare_original blocks',
        'dependencies/window/source/pp_admission.py': 'full exporter/phase consumer',
        'dependencies/window/source/pp_contract.py': 'digest/freeze and source constants',
        'dependencies/window/source/pp_readback.py': 'collect/public receipt ABI',
    }.items():
        readlist['frozen_source/' + name] = dict(pin(science / name), semantic_scope=scope)
    result = {'schema': 'repo-audit.n7.source-identity-review.v2', 'passed': True,
        'source_sha256': mf, 'executor_sha256': ef, 'checks': CHECKS, 'python_AST_count': len(parsed),
        'candidate_imports': 0, 'candidate_function_calls': 0, 'scientific_or_target_accesses': 0,
        'identity_PASS_does_not_override_semantic_HOLD': True}
    for filename, value in (('IDENTITY_CHECKS.json', result), ('READ_LIST.json', readlist)):
        with (OUT / filename).open('x') as f:
            json.dump(value, f, ensure_ascii=False, sort_keys=True, indent=2); f.write('\n')
    print(json.dumps({'checks': len(CHECKS), 'AST': len(parsed), 'source': mf,
        'identity': pin(OUT / 'IDENTITY_CHECKS.json'), 'read_list': pin(OUT / 'READ_LIST.json')}))

if __name__ == '__main__':
    main()
