"""Copy exact prior source and freeze new source; never import a candidate module."""
import ast
import hashlib
import json
from pathlib import Path

W = Path('/workspace/scratch/ca8ebade3ce1')
ROOT = Path(__file__).resolve().parent
ROBUST = W / 'general_persistent/conditional_robust_tree_ndu_source_v2'
MATH = W / 'root_persistent/continuation_moment_calibration_source_v1'
PEER = W / 'general_persistent/continuation_moment_calibration_source_review_v1'


def identity(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'lines': len(raw.splitlines())}


def exact(path, sha256):
    row = identity(path)
    assert row['sha256'] == sha256, (str(path), row)
    return row


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, ('existing bytes differ', str(path))
    else:
        path.write_bytes(raw)


def save(name, value):
    write(ROOT / name, (json.dumps(value, indent=2, ensure_ascii=False,
                                   allow_nan=False) + '\n').encode())


def main():
    assert not (ROOT / 'SOURCE_CANDIDATE_V1.json').exists(), 'already frozen'
    basis, originals = [], {}

    def copy(source, target, sha, role):
        source = Path(source)
        row = exact(source, sha)
        originals[str(source)] = row
        destination = ROOT / target
        write(destination, source.read_bytes())
        assert identity(destination) == row
        basis.append({'source_path': str(source), 'relative_path': target,
                      **row, 'role': role})

    rf = ROBUST / 'SOURCE_FREEZE_V2.json'
    exact(rf, '940acefb2557b332e120b8fa23eb9585400c59e3ce0aa4365c1baacae65ce424')
    frozen = {x['relative_path']: x for x in json.loads(rf.read_text())['files']}
    for name in ('__init__.py', 'interval_fixed.py', 'elementary.py'):
        rel = 'science_repo/finite_census_interval_v2/' + name
        copy(ROBUST / rel, rel, frozen[rel]['sha256'], 'unchanged_runtime_arithmetic')
    for name in ('__init__.py', 'tree_contract.py', 'tree_solver.py'):
        rel = 'science_repo/causal_information_tree_v1/' + name
        copy(ROBUST / rel, 'basis/original_tree/' + name,
             frozen[rel]['sha256'], 'prior_equal_depth_tree_not_imported')
    copy(rf, 'basis/ROBUST_CORE_SOURCE_FREEZE_V2.json',
         '940acefb2557b332e120b8fa23eb9585400c59e3ce0aa4365c1baacae65ce424', 'prior_arithmetic_provenance')
    mf = MATH / 'SOURCE_FREEZE_V1.json'
    copy(mf, 'basis/MOMENT_CALIBRATION_SOURCE_FREEZE_V1.json',
         '06561713bcb35dd003f8cda256bfa135766d00756bf236d0cf7ca1079b9e6db2', 'prior_math_freeze')
    for i, row in enumerate(json.loads(mf.read_text())['files']):
        source = Path(row['path'])
        copy(source, f'basis/moment_basis_{i:02d}/' + source.name,
             row['sha256'], 'prior_math_and_review_not_new_core_acceptance')
    for name, sha in (
        ('INDEPENDENT_SOURCE_REVIEW_V1.json', '91780431a509dfb51953748dba41cac49853b2f63e8c5cf4db63925e8f2bb6f2'),
        ('SOURCE_IDENTITY_READBACK_V1.json', 'bfb4d648dbbb77bfab33fdc8cfe126b3a38c1ded73b88fbe3347b5126b4db620'),
        ('REVIEW_MANIFEST_V1.json', '2ae6a1a95a0b96929b69bdce0c7c21a8a495e4d173dc6e72b9960806a98db619')
    ):
        copy(PEER / name, 'basis/moment_math_peer/' + name, sha, 'prior_math_peer')
    copy(W / 'root_persistent/root_robust_core_source_review_v2/DELTA_REVIEW_V2.json',
         'basis/ROBUST_CORE_DELTA_REVIEW_V2.json',
         'b685efe49f974692c1d323a8bbec4a00e725c312c9cc259d603e479d6bfe5fcd', 'prior_timeout_and_arithmetic_review')
    copy(ROBUST / 'basis/PARAMETER_CORE_SOURCE_FREEZE_V1.json',
         'basis/PARAMETER_CORE_SOURCE_FREEZE_V1.json',
         '5b2456bb6e465cdc2f84384c260f90a4ea548eab9635a66967f635d7173233ae', 'original_arithmetic_source_provenance')
    save('BASIS_IDENTITIES_V1.json', {'schema': 'hepta.moment-residual-basis.v1',
         'files': basis, 'candidate_imports': 0, 'scientific_executions': 0})
    scope = {
        'schema': 'hepta.moment-residual-declared-scope.v1', 'status': 'SOURCE_ONLY',
        'profile': 'original M4 recorded binary64 delta1/rho/lambda/beta; rate 1/32',
        'exact_input_numerator_denominator_bits': 256,
        'maximum_nodes': 127, 'maximum_actions': 64, 'maximum_children': 8,
        'maximum_actions_per_node': 4, 'maximum_depth': 4, 'early_leaves_allowed': True,
        'per_call_core_attempt_cap': 8192, 'per_shared_deadline_seconds': 120,
        'per_call_arithmetic_caps': {'inverse_calls': 64, 'inverse_point_calls': 128,
            'inverse_iterations': 16384, 'h_evaluations': 16448,
            'cosh_series_terms': 1315840, 'log_series_terms': 2105344,
            'integer_square_root_calls': 98944},
        'qualification_entry_exists': False, 'transport_or_RUN_exists': False,
        'candidate_imports': 0, 'candidate_calls': 0, 'reference_roots': 0,
        'native_or_neural_calls': 0, 'natural_population_coverage': None,
        'actual_host_fee': None, 'authority': 'DENY_ALL',
        'conditional_inputs': ['true continuation moments of one complete frozen critic',
            'all actual successor states covered by the declared children',
            'same fixed legal actions, profile and task',
            'known leaf payoff bounds and deterministic fee bounds'],
        'not_implemented': ['confidence radius dataflow', 'natural calibration',
            'owner transaction', 'random fee law', 'critic training', 'data collection'],
    }
    save('DECLARED_SCOPE_V1.json', scope)
    runtime = sorted((ROOT / 'science_repo').rglob('*.py'))
    assert len(runtime) == 10
    modules, parsed = {}, {}
    for path in runtime:
        relative = path.relative_to(ROOT / 'science_repo')
        parts = relative.with_suffix('').parts
        module = '.'.join(parts[:-1] if parts[-1] == '__init__' else parts)
        modules[module] = path
        parsed[module] = ast.parse(path.read_text(), filename=str(path))
    exports = {}
    for module, tree in parsed.items():
        names = set()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names.update(a.asname or a.name.split('.')[0] for a in node.names)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names.update(x.id for t in targets for x in ast.walk(t) if isinstance(x, ast.Name))
        exports[module] = names
    edges, imports = {name: set() for name in modules}, []
    stdlib = {'dataclasses', 'fractions', 'math', 'time', 'json', 'hashlib'}
    for module, tree in parsed.items():
        package = module if modules[module].name == '__init__.py' else module.rsplit('.', 1)[0]
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert all(x.name.split('.')[0] in stdlib for x in node.names)
            if not isinstance(node, ast.ImportFrom):
                continue
            if node.level:
                parts = package.split('.')
                assert 0 < node.level <= len(parts)
                base = '.'.join(parts[:len(parts) - node.level + 1] +
                                ([] if node.module is None else node.module.split('.')))
            else:
                base = node.module
            if base.split('.')[0] in stdlib:
                continue
            assert base in modules, (module, base)
            for alias in node.names:
                child = base + '.' + alias.name
                target = child if child in modules else base
                assert child in modules or alias.name in exports[base], (module, base, alias.name)
                edges[module].add(target)
                imports.append({'source': module, 'target': target, 'symbol': alias.name,
                                'line': node.lineno})
    visiting, done = set(), set()

    def visit(module):
        assert module not in visiting, ('import cycle', module)
        if module in done:
            return
        visiting.add(module)
        for target in edges[module]:
            visit(target)
        visiting.remove(module)
        done.add(module)

    for module in modules:
        visit(module)
    before = {str(p): identity(p) for p in ROOT.rglob('*') if p.is_file()}
    python_all = sorted(ROOT.rglob('*.py'))
    for path in python_all:
        ast.parse(path.read_text(), filename=str(path))
    mechanical = {'schema': 'hepta.moment-residual-static-readback.v1',
        'status': 'AUTHOR_STATIC_ONLY', 'runtime_modules': len(runtime),
        'all_python_ast_count': len(python_all), 'internal_from_import_symbols': len(imports),
        'imports': imports, 'acyclic_runtime_graph': True,
        'all_original_identities_before_after_equal': True,
        'candidate_imports': 0, 'candidate_calls': 0, 'numerical_reference_calls': 0,
        'review_scope': 'AST, dependency closure, hashes, byte copies only; not independent mathematical acceptance'}
    for path, row in originals.items():
        assert identity(Path(path)) == row
    for path, row in before.items():
        assert identity(Path(path)) == row
    save('STATIC_READBACK_V1.json', mechanical)
    files = [p for p in sorted(ROOT.rglob('*')) if p.is_file()]
    groups = []
    core = 'science_repo/continuation_moment_ndu_v1/'
    selected = [
        ('core_moments_and_work', [core + n for n in ('__init__.py', 'types.py', 'work.py', 'moments.py')]),
        ('core_residual_and_binding', [core + n for n in ('residual_contract.py', 'bindings.py', 'residual_solver.py')]),
        ('original_arithmetic', [str(p.relative_to(ROOT)) for p in runtime if 'finite_census_interval_v2' in p.parts]),
    ]
    grouped = set()
    for name, paths in selected:
        lines = sum(identity(ROOT / p)['lines'] for p in paths)
        assert lines < 500
        groups.append({'name': name, 'files': paths, 'expanded_source_lines': lines})
        grouped.update(paths)
    for path in files:
        rel = str(path.relative_to(ROOT))
        if rel not in grouped:
            lines = identity(path)['lines']
            assert lines < 500, (rel, lines)
            groups.append({'name': 'source_' + str(len(groups) + 1).zfill(2),
                           'files': [rel], 'expanded_source_lines': lines})
            grouped.add(rel)
    rows = [{'relative_path': str(p.relative_to(ROOT)), **identity(p)} for p in files]
    freeze = {'schema': 'hepta.moment-residual-source-freeze.v1', 'status': 'SOURCE_ONLY_REVIEW_PENDING',
        'files': rows, 'groups': groups, 'candidate_imports': 0, 'scientific_executions': 0,
        'authority': 'DENY_ALL'}
    save('SOURCE_FREEZE_V1.json', freeze)
    save('SOURCE_LOCATIONS_V1.json', {'schema': 'hepta.moment-residual-source-locations.v1',
        'source_root': str(ROOT), 'files': [dict(row, path=str(ROOT / row['relative_path'])) for row in rows]})
    candidate = {'schema': 'hepta.moment-residual-source-candidate.v1',
        'status': 'SOURCE_ONLY_INDEPENDENT_REVIEW_PENDING', 'source_root': str(ROOT),
        'files': len(rows), 'runtime_modules': len(runtime), 'new_runtime_modules': 7,
        'unchanged_runtime_dependencies': 3, 'all_python_ast_count': len(python_all),
        'core_reading_groups': groups[:3], 'maximum_group_expanded_lines': max(g['expanded_source_lines'] for g in groups),
        'source_freeze': identity(ROOT / 'SOURCE_FREEZE_V1.json'),
        'source_locations': identity(ROOT / 'SOURCE_LOCATIONS_V1.json'),
        'static_readback': identity(ROOT / 'STATIC_READBACK_V1.json'),
        'scope': scope, 'original_identity_count': len(originals),
        'inherited_copies': len(basis), 'candidate_calls': 0, 'reference_calls': 0,
        'qualification_entry': None, 'RUN_FREEZE': None, 'authority': 'DENY_ALL'}
    save('SOURCE_CANDIDATE_V1.json', candidate)
    for path, row in originals.items():
        assert identity(Path(path)) == row
    for row in rows:
        assert identity(ROOT / row['relative_path']) == {k: row[k] for k in ('bytes', 'sha256', 'lines')}
    print(json.dumps({'candidate': identity(ROOT / 'SOURCE_CANDIDATE_V1.json'),
        'freeze': identity(ROOT / 'SOURCE_FREEZE_V1.json'),
        'locations': identity(ROOT / 'SOURCE_LOCATIONS_V1.json'),
        'static': identity(ROOT / 'STATIC_READBACK_V1.json'),
        'files': len(rows), 'runtime': len(runtime), 'ast': len(python_all),
        'max_group_lines': max(g['expanded_source_lines'] for g in groups),
        'candidate_imports': 0, 'candidate_calls': 0}, indent=2))


if __name__ == '__main__':
    main()
