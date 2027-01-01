"""Portable author-only freezer: staged bytes/JSON/AST, never candidate imports."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAFT = 'DRAFT_SOURCE_MANIFEST_V2.json'
ROOT_REVIEW = 'reviews/ROOT_QUALIFICATION_DELTA_REVIEW_V2.json'
DRAFT_SCHEMA = 'hepta.exact-finite-belief.qualification-cloud-draft.v2'
SOURCE_SCHEMA = 'hepta.exact-finite-belief.qualification-source-freeze.v2'
NEW_GROUPS = {
 '01_fixture_contract': ['__init__.py', 'qb_limits.py', 'qb_wire.py', 'qb_cases.py'],
 '02_independent_reference': ['qb_reference.py', 'qb_checks.py'],
 '03_evidence_and_execution': ['qb_io.py', 'qb_run.py'],
 '04_entry_admission': ['qb_admission.py', 'qualify_belief.py'],
}
CORE_PINS = {
 'science_repo/exact_finite_belief_v1/__init__.py':
  (85, 'a491bae1ea05751180adaab0669c43240b8b33050978edf67dfcc103919d9d27'),
 'science_repo/exact_finite_belief_v1/contract.py':
  (7432, '3b2f78cea98e494b2f8c3d1881d2ab6cc345814658d6abc8237d344748179e6d'),
 'science_repo/exact_finite_belief_v1/exact_update.py':
  (5308, '64de3f6c6c4770570c36b3b03b6035a3b86d7917680f08092a32e95a31f93f66'),
 'core_basis/MANUAL_CASE_PLAN_V1.json':
  (6072, '4c523045275d7a78119bad69af4f492d3e76b7f5cdaf6a82f1f93194c49928a8'),
}
OUTPUTS = ('SOURCE_FREEZE_V2.json', 'SOURCE_LOCATIONS_V2.json',
           'AUTHOR_STATIC_REVIEW_V2.json', 'QUALIFICATION_CANDIDATE_V2.json')
MISSING_HISTORY = {
 'SOURCE_PINS_V1.json':
  (1640, '2e3ba7a3a21d9ce2e95278522095b60074c58611dee2b1ac2b92716b61c54aed'),
 'freeze_source_only.py':
  (6375, '36ba400c26c383b3bc75dfc110b8646ff6cfa0843e440684a4fe14423851293b'),
}


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def safe_path(relative):
    if (type(relative) is not str or not relative or len(relative) > 240
            or '\\' in relative or Path(relative).is_absolute()
            or Path(relative).as_posix() != relative or '..' in Path(relative).parts):
        raise ValueError('PORTABLE_RELATIVE_PATH')
    path = HERE / relative
    if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != HERE.parent):
        raise ValueError('SOURCE_SYMLINK')
    if not path.resolve(strict=True).is_relative_to(HERE) or not path.is_file():
        raise ValueError('SOURCE_ESCAPE_OR_NONFILE')
    return path


def protected(path, mode, action):
    stream = primary = tb = result = None
    try:
        stream = path.open(mode)
        result = action(stream)
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                if primary is None:
                    primary, tb = error, error.__traceback__
    if primary is not None:
        raise primary.with_traceback(tb)
    return result


def read(relative):
    data = protected(safe_path(relative), 'rb', lambda stream: stream.read(2097153))
    if len(data) > 2097152:
        raise ValueError('SOURCE_ITEM_CAP')
    return data


def verified(relative, size, sha):
    data = read(relative)
    if identity(data) != {'bytes': size, 'sha256': sha}:
        raise ValueError('SOURCE_PIN:' + relative)
    return data


def emit(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    if len(raw) > 2097152:
        raise ValueError('AUTHOR_METADATA_CAP')
    def write(stream):
        if stream.write(raw) != len(raw):
            raise OSError('SHORT_AUTHOR_METADATA_WRITE')
        stream.flush()
        os.fsync(stream.fileno())
    protected(HERE / name, 'xb', write)
    if read(name) != raw:
        raise RuntimeError('AUTHOR_METADATA_READBACK')
    return dict(relative_path=name, **identity(raw))


def exports(tree):
    result = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            result.update(n.id for t in node.targets for n in ast.walk(t) if isinstance(n, ast.Name))
        elif isinstance(node, ast.ImportFrom):
            result.update(n.asname or n.name for n in node.names)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--draft-sha256', required=True)
    parser.add_argument('--root-review-sha256', required=True)
    args = parser.parse_args()
    if any((HERE / name).exists() for name in OUTPUTS):
        raise RuntimeError('FRESH_METADATA_OUTPUTS_REQUIRED')
    draft_raw = read(DRAFT)
    if len(draft_raw) > 65536 or identity(draft_raw)['sha256'] != args.draft_sha256:
        raise RuntimeError('DRAFT_PIN')
    draft = json.loads(draft_raw)
    if (draft['schema'] != DRAFT_SCHEMA or draft['status'] != 'DRAFT_NOT_AST_OR_EXECUTED'
            or not 1 <= len(draft['files']) <= 78
            or draft['portable_scope']['complete_original_package_recovered'] is not False):
        raise RuntimeError('PORTABLE_DRAFT_SCOPE')
    review_raw = read(ROOT_REVIEW)
    if identity(review_raw)['sha256'] != args.root_review_sha256:
        raise RuntimeError('ROOT_REVIEW_PIN')
    if type(json.loads(review_raw)) is not dict:
        raise RuntimeError('ROOT_REVIEW_OBJECT_REQUIRED')
    own = {}
    for group, names in NEW_GROUPS.items():
        for name in names:
            own['science_repo/exact_finite_belief_qualification_v1/' + name] = group
    for name in ('PRE_RUN_PROTOCOL_V2_ZH.md', 'QUALIFICATION_CONTRACT_V2.json',
                 'freeze_qualification.py'):
        own[name] = '05_protocol_and_source_freezer'
    rows, trees, groups, seen = [], {}, {}, set()
    for row in draft['files']:
        relative = row['relative_path']
        if relative in seen or relative in (DRAFT, ROOT_REVIEW) or relative in OUTPUTS:
            raise RuntimeError('DUPLICATE_OR_RESERVED_SOURCE_ROW')
        seen.add(relative)
        data = verified(relative, row['bytes'], row['sha256'])
        group = own.get(relative, row['group'])
        rows.append(dict(relative_path=relative, group=group, **identity(data)))
        if relative in own:
            groups[group] = groups.get(group, 0) + len(data.splitlines())
        if relative.endswith('.py'):
            trees[relative] = ast.parse(data, filename=relative)
    if not set(own).issubset(seen) or not set(CORE_PINS).issubset(seen):
        raise RuntimeError('MISSING_ACTIVE_SOURCE')
    for relative, (size, sha) in CORE_PINS.items():
        verified(relative, size, sha)
    for name in MISSING_HISTORY:
        if 'core_basis/' + name in seen:
            raise RuntimeError('UNRECOVERED_HISTORY_MISLABELLED')
    if any(count >= 500 for count in groups.values()):
        raise RuntimeError('NEW_LOGICAL_GROUP_AT_LEAST_500_LINES')
    for relative, raw in ((DRAFT, draft_raw), (ROOT_REVIEW, review_raw)):
        rows.append(dict(relative_path=relative, group='portable_metadata_and_review',
                         **identity(raw)))
    allowed = {row['relative_path'] for row in rows}
    actual = set()
    entries = 0
    for path in HERE.rglob('*'):
        entries += 1
        if entries > 180 or path.is_symlink():
            raise RuntimeError('STAGED_TREE_CAP_OR_SYMLINK')
        if path.is_file():
            actual.add(path.relative_to(HERE).as_posix())
    if actual != allowed or len(rows) > 80 or sum(r['bytes'] for r in rows) > 8388608:
        raise RuntimeError('EXACT_STAGED_FILES_AND_SOURCE_CAP')
    imports = []
    for relative, tree in trees.items():
        if not relative.startswith('science_repo/'):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level:
                if node.level != 1 or not node.module:
                    raise RuntimeError('UNSUPPORTED_RELATIVE_IMPORT')
                target = str(Path(relative).parent / (node.module.replace('.', '/') + '.py'))
                if target not in trees or any(a.name not in exports(trees[target]) for a in node.names):
                    raise RuntimeError('RELATIVE_IMPORT_EXPORT_NOT_CLOSED')
                imports.append({'source': relative, 'target': target,
                                'symbols': [a.name for a in node.names]})
    run_path = 'science_repo/exact_finite_belief_qualification_v1/qb_run.py'
    sites = [n for n in ast.walk(trees[run_path]) if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute) and n.func.attr == 'update'
        and isinstance(n.func.value, ast.Name) and n.func.value.id == 'core']
    if len(sites) != 1:
        raise RuntimeError('SINGLE_UPDATE_CALLSITE')
    for row in rows:
        verified(row['relative_path'], row['bytes'], row['sha256'])
    scope = {'complete_original_package_recovered': False,
        'original_runtime_files_exact': 3, 'manual_plan_exact': True,
        'unavailable_original_metadata': [
            dict(path=name, bytes=pin[0], sha256=pin[1], restored=False)
            for name, pin in MISSING_HISTORY.items()],
        'old_mathematical_and_review_pins': 'REFERENCE_ONLY_UNLESS_EXPLICITLY_STAGED',
        'fresh_review': dict(relative_path=ROOT_REVIEW, **identity(review_raw)),
        'science_authorization': False}
    freeze = emit('SOURCE_FREEZE_V2.json', {'schema': SOURCE_SCHEMA, 'status': 'SOURCE_ONLY',
        'files': sorted(rows, key=lambda r: r['relative_path']), 'portable_scope': scope,
        'new_logical_group_lines': groups, 'candidate_imports': 0, 'update_calls': 0,
        'reference_evaluations': 0})
    locations = emit('SOURCE_LOCATIONS_V2.json', {'schema': 'hepta.source-locations.v2',
        'source_root': '.', 'files': rows, 'all_paths_relative': True})
    review = emit('AUTHOR_STATIC_REVIEW_V2.json', {'status': 'PASS_AUTHOR_AST_IDENTITY_ONLY',
        'source_files': len(rows), 'ast_files': len(trees), 'relative_imports': imports,
        'new_logical_group_lines': groups, 'update_call_sites': 1, 'candidate_imports': 0,
        'fixture_constructions': 0, 'update_calls': 0, 'integer_reference_evaluations': 0,
        'portable_scope': scope})
    candidate = emit('QUALIFICATION_CANDIDATE_V2.json', {
        'schema': 'hepta.exact-finite-belief.qualification-candidate.v2',
        'status': 'SOURCE_ONLY_NOT_EXECUTED', 'source_root': '.', 'freeze': freeze,
        'locations': locations, 'author_static_review': review, 'portable_scope': scope,
        'fixed_cases': 28, 'future_update_calls': 28, 'future_integer_reference_cases': 8,
        'actual_update_calls': 0, 'model_calls': 0, 'numerical_root_calls': 0})
    print(json.dumps({'candidate': candidate, 'freeze': freeze, 'locations': locations,
                      'author_review': review}), flush=True)


if __name__ == '__main__':
    main()
