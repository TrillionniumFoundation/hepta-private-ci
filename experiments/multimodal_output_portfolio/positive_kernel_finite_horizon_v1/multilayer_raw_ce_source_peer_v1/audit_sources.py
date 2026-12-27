"""Read-only metadata/hash/AST observations; never imports reviewed candidates."""
from pathlib import Path
import ast
import hashlib
import json
import os

ROOT = Path('/workspace/scratch/29c21622cfa1/ndu_multilayer_raw_ce_composition_v1')
OUT = Path(__file__).resolve().parent
ANCHORS = {
    'HANDOFF.json': (2820, '476c38e572dc45ac44b1e32159ce3862344c65a3426200ffddb5601edc8745e6'),
    'SOURCE_MANIFEST.json': (1331, '70a0a26d3e4a921f751a87ef07a83ebfb99e10afc83dd9eb8a1ea76145dac211'),
    'source/raw_ce_composition.py': (21865, 'cce545a24224c6468d34a60f48004362c99132516c9107fc9102997b386c5766'),
    'THEORY_ZH.md': (10535, '9311eb9bacf7047e58cee1bcac579cd72b0cba826eeef50313e5eab1697105df'),
}


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    path = OUT / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise RuntimeError('Own metadata readback failed')
    descriptor = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def main():
    for filename in ('READ_LIST.json', 'SOURCE_AS_READ.json', 'CHECKS.json', 'RESULT.json'):
        if (OUT / filename).exists():
            raise RuntimeError('Create-only output already exists: ' + filename)
    checks = []

    def check(name, passed):
        checks.append({'name': name, 'passed': bool(passed)})

    manifest = json.loads((ROOT / 'SOURCE_MANIFEST.json').read_bytes())
    index = json.loads((ROOT / 'INDEX.json').read_bytes())
    handoff = json.loads((ROOT / 'HANDOFF.json').read_bytes())
    dependencies = json.loads((ROOT / 'DEPENDENCIES.json').read_bytes())
    names = sorted(set(index['files']) | {'INDEX.json', 'HANDOFF.json'})
    before = {name: pin(ROOT / name) for name in names}
    check('complete_package_member_count_is_15', len(names) == 15)
    check('source_manifest_member_count_is_8', len(manifest['files']) == 8)
    check('index_member_count_is_13', index['member_count'] == len(index['files']) == 13)
    for name, (size, sha) in ANCHORS.items():
        check('independent_anchor_size:' + name, before[name]['bytes'] == size)
        check('independent_anchor_sha:' + name, before[name]['sha256'] == sha)

    for label, declared in (('source_manifest', manifest['files']),
                            ('index', index['files']), ('handoff', handoff['files'])):
        for name, expected in declared.items():
            actual = before[name]
            check(label + ':size:' + name, actual['bytes'] == expected['bytes'])
            check(label + ':sha:' + name, actual['sha256'] == expected['sha256'])
            if 'path' in expected:
                check(label + ':path:' + name, actual['path'] == expected['path'])

    external = {}
    for name, declared in dependencies['copies'].items():
        for role in ('source', 'copied'):
            expected = declared[role]
            actual = pin(Path(expected['path']))
            check('dependency:' + role + ':size:' + name, actual['bytes'] == expected['bytes'])
            check('dependency:' + role + ':sha:' + name, actual['sha256'] == expected['sha256'])
            if role == 'source':
                external[name] = actual
        check('dependency:whole_bytes_equal:' + name,
              Path(declared['source']['path']).read_bytes() == Path(declared['copied']['path']).read_bytes())
    expected = dependencies['original_manifest']
    actual = pin(Path(expected['path']))
    external['original_manifest'] = actual
    check('dependency:original_manifest:size', actual['bytes'] == expected['bytes'])
    check('dependency:original_manifest:sha', actual['sha256'] == expected['sha256'])

    parsed = []
    for name in names:
        raw = (ROOT / name).read_bytes()
        if name.endswith('.py'):
            tree = ast.parse(raw, filename=str(ROOT / name))
            parsed.append({'file': name,
                           'top_level_definitions': [node.name for node in tree.body
                              if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))],
                           'AST_parsed_only': True, 'compiled': False, 'executed': False})
            check('AST_parse:' + name, True)
    check('AST_python_file_count_5_including_preparer', len(parsed) == 5)
    core = ast.parse((ROOT / 'source/raw_ce_composition.py').read_bytes())
    constants = {}
    for node in core.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ('MAX_NODES', 'MAX_CONTEXTS', 'MAX_SUCCESSORS_PER_ACTION', 'SEMANTICS'):
                constants[node.targets[0].id] = ast.literal_eval(node.value)
    check('AST_structural_limits_and_modes', constants == {
        'MAX_NODES': 64, 'MAX_CONTEXTS': 7, 'MAX_SUCCESSORS_PER_ACTION': 16,
        'SEMANTICS': ('normalized', 'raw_log_words')})
    for flag, count in (('actual_certificate', 3),
                        ('physical_error_and_domain_premises_verified', 3),
                        ('dependency_identities_verified_here', 1),
                        ('physical_error_and_common_domain_verified_here', 1),
                        ('actual_regret_certificate', 1), ('production_IEEE_error_included', 1)):
        values = [node.value for node in ast.walk(core)
                  if isinstance(node, ast.keyword) and node.arg == flag]
        check('AST_false_claim_flag:' + flag,
              len(values) == count and all(isinstance(v, ast.Constant) and v.value is False for v in values))
    after = {name: pin(ROOT / name) for name in names}
    for name in names:
        check('original_unchanged_after_read:' + name, before[name] == after[name])
    for name, old in external.items():
        check('dependency_unchanged_after_read:' + name, pin(Path(old['path'])) == old)

    read_list = {
        'schema': 'ndu.multilayer-ce.independent-read-list.v1',
        'original_package': before,
        'read_scope': 'Complete text source/proofs/contracts/metadata; no candidate import or numerical evaluation',
        'external_identity_rechecks': external,
        'AST_observations': parsed,
        'whole_source_text_reviewed': True,
    }
    save('READ_LIST.json', read_list)
    save('SOURCE_AS_READ.json', {'before': before, 'after': after, 'external': external})
    save('CHECKS.json', checks)
    passed = all(item['passed'] for item in checks)
    result = {
        'schema': 'ndu.multilayer-ce.independent-static-identity-review.v1',
        'passed': passed, 'checks': len(checks), 'failed': [c for c in checks if not c['passed']],
        'original_package_files': len(names), 'source_manifest_members': len(manifest['files']),
        'python_AST_parsed': len(parsed), 'candidate_imports': 0, 'candidate_function_calls': 0,
        'numerical_cases': 0, 'model_native_target_remote_Git_Rust_CI_calls': 0,
        'checks_are_metadata_and_AST_observations_not_scientific_cases': True,
        'mathematical_review': 'Separate human-readable conditional proof review; not proven by these checks',
        'frozen_sources_modified': False,
    }
    save('RESULT.json', result)
    print(json.dumps({'passed': passed, 'checks': len(checks), 'AST': len(parsed),
                      'candidate_calls': 0, 'result': str(OUT / 'RESULT.json')}, sort_keys=True))
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
