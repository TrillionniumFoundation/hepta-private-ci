"""Author-only source copier/freezer: bytes, JSON, AST; no candidate imports."""
import ast
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path('/workspace/scratch/ca8ebade3ce1')
CORE = WORK / 'natural_persistent/exact_finite_belief_source_v1'
CORE_FREEZE_SHA = '9b3a5caec508983d763e27e2556aae407dc83872473cead7a63f10fba30050a9'
NEW_GROUPS = {
 '01_fixture_contract': ['__init__.py', 'qb_limits.py', 'qb_wire.py', 'qb_cases.py'],
 '02_independent_reference': ['qb_reference.py', 'qb_checks.py'],
 '03_evidence_and_execution': ['qb_io.py', 'qb_run.py'],
 '04_entry_admission': ['qb_admission.py', 'qualify_belief.py'],
}
METADATA = [
 ('SOURCE_FREEZE_V1.json', 3547, CORE_FREEZE_SHA),
 ('SOURCE_CANDIDATE_V1.json', 1548, 'cbbf0ff865cc417a210a289e505a9e882b2e15f19260ea593e1a975441e0e46d'),
 ('SOURCE_LOCATIONS_V1.json', 2891, '815e45161fbc3d4da102bdc366c24e1a19557b7e8c5d629a7f39818fdd8d1bc5'),
 ('AUTHOR_STATIC_REVIEW_V1.json', 1137, 'f5d6e2f3fed559a4be7514806107cb25c17a6adbbbe53ecf6310ce69d5e3de3a'),
]
BASIS = [
 ('root_persistent/belief_ndu_control_source_v2/BELIEF_NDU_CONTROL_V2_ZH.md', 14369,
  '14e4f546e2b5849e26835cd37f10d116530d90a74023e6b780e8bca1b0cccf49'),
 ('root_persistent/belief_ndu_control_source_v2/SOURCE_FREEZE_V2.json', 4963,
  '28f007a1868c3a5e4ffbf6bdcc11bdac72204a9bebb9abe43ebac623dd495487'),
 ('root_persistent/root_belief_control_acceptance_v2/ROOT_SOURCE_ACCEPTANCE_V2.json', 7413,
  '77531355def86fa4b9b5459addec1c551a6f525b32d0ed18894fc0ac0ab99c4c'),
 ('root_persistent/approximate_belief_policy_source_v1/APPROXIMATE_BELIEF_POLICY_V1_ZH.md', 12921,
  '20ca12e6de5945af737d95c3bec2f785282e677f06e247a20d081367f1625127'),
 ('root_persistent/approximate_belief_policy_source_v1/SOURCE_FREEZE_V1.json', 3301,
  '90bf8020b960d2afcd8c41e1f494538ca29e1a642ae186569aced5d0c02b7b97'),
 ('root_persistent/root_approximate_belief_policy_acceptance_v1/ROOT_SOURCE_ACCEPTANCE_V1.json', 6137,
  '6f43eae15469b401d5d846cc5b3b750f3fff8552142ec066e07ed23c65bbc4fb'),
 ('root_persistent/root_exact_finite_belief_source_review_v1/INDEPENDENT_IMPLEMENTATION_REVIEW_V1.json', 6637,
  'e452b8c3ad8bbfaec09408888484a09b521100a388483f7ae61ae591d1afc481'),
 ('root_persistent/root_exact_finite_belief_source_review_v1/SOURCE_IDENTITY_V1.json', 11572,
  'd870d31a9bf1774f44a2c9a6bdf0c05fab5f1c21b628db21515e96e99542d6be'),
]


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def emit(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    with (HERE / name).open('xb') as stream:
        if stream.write(raw) != len(raw):
            raise OSError('SHORT_AUTHOR_METADATA_WRITE')
        stream.flush()
        os.fsync(stream.fileno())
    if (HERE / name).read_bytes() != raw:
        raise RuntimeError('AUTHOR_METADATA_READBACK')
    return dict(relative_path=name, **identity(raw))


def verified(path, size, sha):
    raw = path.read_bytes()
    if identity(raw) != {'bytes': size, 'sha256': sha}:
        raise RuntimeError('AUTHOR_SOURCE_PIN:' + str(path))
    return raw


def copy_exact(source, relative, size, sha, rows):
    raw = verified(source, size, sha)
    target = HERE / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if target.read_bytes() != raw:
            raise RuntimeError('EXISTING_COPY_DIFFERENT')
    else:
        with target.open('xb') as stream:
            stream.write(raw)
    rows.append({'source_path': str(source), 'relative_path': relative,
                 'bytes': size, 'sha256': sha})


def exports(tree):
    result = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            result.update(n.id for t in node.targets for n in ast.walk(t) if isinstance(n, ast.Name))
        elif isinstance(node, ast.ImportFrom):
            result.update(n.asname or n.name for n in node.names)
    return result


def main():
    if (HERE / 'SOURCE_FREEZE_V1.json').exists():
        raise RuntimeError('ALREADY_FROZEN_NO_REWRITE')
    copied = []
    raw = verified(CORE / 'SOURCE_FREEZE_V1.json', 3547, CORE_FREEZE_SHA)
    inherited = json.loads(raw)
    for row in inherited['files']:
        relative = row['relative_path']
        target = relative if relative.startswith('science_repo/') else 'core_basis/' + relative
        copy_exact(CORE / relative, target, row['bytes'], row['sha256'], copied)
    for name, size, sha in METADATA:
        copy_exact(CORE / name, 'core_basis/identities/' + name, size, sha, copied)
    for relative, size, sha in BASIS:
        path = WORK / relative
        target = 'basis/' + path.parent.name + '/' + path.name
        copy_exact(path, target, size, sha, copied)
    emit('COPIED_SOURCE_BINDINGS_V1.json', {'schema': 'hepta.finite-belief.copied-sources.v1',
        'status': 'SOURCE_ONLY', 'files': copied, 'candidate_imports': 0})
    rows, groups, trees = [], {}, {}
    own = {}
    for group, names in NEW_GROUPS.items():
        for name in names:
            own['science_repo/exact_finite_belief_qualification_v1/' + name] = group
    for name in ('PRE_RUN_PROTOCOL_V1_ZH.md', 'QUALIFICATION_CONTRACT_V1.json', 'freeze_qualification.py'):
        own[name] = '05_protocol_and_source_freezer'
    relative_paths = list(own) + [r['relative_path'] for r in copied] + ['COPIED_SOURCE_BINDINGS_V1.json']
    for relative in sorted(relative_paths):
        path = HERE / relative
        data = path.read_bytes()
        group = own.get(relative, 'inherited_exact_basis')
        rows.append(dict(relative_path=relative, group=group, **identity(data)))
        if relative in own:
            groups[group] = groups.get(group, 0) + len(data.splitlines())
        if path.suffix == '.py':
            trees[relative] = ast.parse(data, filename=relative)
    if any(value >= 500 for value in groups.values()):
        raise RuntimeError('NEW_LOGICAL_GROUP_AT_LEAST_500_LINES')
    imports = []
    for relative, tree in trees.items():
        if not relative.startswith('science_repo/'):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level:
                if node.level != 1 or not node.module:
                    raise RuntimeError('UNSUPPORTED_RELATIVE_IMPORT')
                target = str(Path(relative).parent / (node.module.replace('.', '/') + '.py'))
                if target not in trees:
                    raise RuntimeError('RELATIVE_IMPORT_NOT_CLOSED:' + target)
                names = exports(trees[target])
                if any(alias.name not in names for alias in node.names):
                    raise RuntimeError('RELATIVE_EXPORT_NOT_CLOSED')
                imports.append({'source': relative, 'target': target,
                                'symbols': [alias.name for alias in node.names]})
    run_path = 'science_repo/exact_finite_belief_qualification_v1/qb_run.py'
    update_sites = [n for n in ast.walk(trees[run_path]) if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute) and n.func.attr == 'update'
        and isinstance(n.func.value, ast.Name) and n.func.value.id == 'core']
    if len(update_sites) != 1:
        raise RuntimeError('SINGLE_UPDATE_CALLSITE')
    for row in copied:
        verified(Path(row['source_path']), row['bytes'], row['sha256'])
        verified(HERE / row['relative_path'], row['bytes'], row['sha256'])
    freeze = emit('SOURCE_FREEZE_V1.json', {
        'schema': 'hepta.exact-finite-belief.qualification-source-freeze.v1',
        'status': 'SOURCE_ONLY', 'files': rows, 'new_logical_group_lines': groups,
        'candidate_imports': 0, 'update_calls': 0, 'reference_evaluations': 0})
    locations = emit('SOURCE_LOCATIONS_V1.json', {'schema': 'hepta.source-locations.v1',
        'files': [dict(row, source_path=str(HERE / row['relative_path'])) for row in rows]})
    review = emit('AUTHOR_STATIC_REVIEW_V1.json', {'status': 'PASS_AUTHOR_AST_IDENTITY_ONLY',
        'source_files': len(rows), 'ast_files': len(trees), 'copied_exact_files': len(copied),
        'relative_imports': imports, 'new_logical_group_lines': groups,
        'update_call_sites': 1, 'candidate_imports': 0, 'fixture_constructions': 0,
        'update_calls': 0, 'integer_reference_evaluations': 0,
        'case_contract': '8 functional or contract results +20 rejections; one call each'})
    candidate = emit('QUALIFICATION_CANDIDATE_V1.json', {
        'schema': 'hepta.exact-finite-belief.qualification-candidate.v1',
        'status': 'SOURCE_ONLY_NOT_EXECUTED', 'source_root': str(HERE),
        'freeze': freeze, 'locations': locations, 'author_static_review': review,
        'core_freeze_sha256': CORE_FREEZE_SHA, 'fixed_cases': 28,
        'future_update_calls': 28, 'future_integer_reference_cases': 8,
        'actual_update_calls': 0, 'model_calls': 0, 'numerical_root_calls': 0})
    print(json.dumps({'candidate': candidate, 'freeze': freeze, 'locations': locations,
                      'author_review': review, 'source_files': len(rows), 'ast_files': len(trees)}))


if __name__ == '__main__':
    main()
