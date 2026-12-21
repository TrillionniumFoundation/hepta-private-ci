"""Fixed paired-training identity and real qualification gates; stdlib only."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SOURCES = ('DESIGN_ZH.md', 'PROTOCOL_CANDIDATE.md', 'objectives.py', 'paired_contract.py',
           'paired_state.py', 'paired_fit.py', 'train.py', 'compare_saved.py')
PLAN = {'seeds': [1103, 2207, 3301], 'implementations': ['dense_joint', 'shared_joint'],
    'sequence': [[1103, 'dense_joint'], [1103, 'shared_joint'], [2207, 'shared_joint'],
                 [2207, 'dense_joint'], [3301, 'dense_joint'], [3301, 'shared_joint']],
    'steps': 600, 'batch_size': 64, 'training_rows': 1078, 'batch_seed_offset': 1200000,
    'theta_lr': 1e-4, 'phi_lr': 1e-3, 'adam_betas': [0.9, 0.999], 'adam_epsilon': 1e-8,
    'weight_decay': 0, 'foreach': False, 'fused': False, 'amsgrad': False,
    'parameters': 18, 'parameter_elements': 14471, 'budget': 18000, 'fee': 5e-6,
    'dtype': 'float64', 'intraop_threads': 2, 'interop_threads': 1, 'categorical_draws': 0,
    'fits': 6, 'updates': 3600, 'diagnostic_passes': 12, 'diagnostic_batches': 204,
    'training_forward_macs': 92167372800, 'diagnostic_forward_macs': 5174813952,
    'total_forward_macs': 97342186752, 'backward_macs': None,
    'science_wait_seconds': 7200, 'whole_job_seconds': 7800,
    'diagnostic_utility_atol': 2e-10, 'diagnostic_gradient_atol': 2e-9,
    'diagnostic_gradient_rtol': 2e-8, 'parameter_equivalence_tolerance': None,
    'finite_equivalence_failure_triggers_retry': False, 'validation_or_test': False}
QUALIFICATION = {
    'publication': 'fa71c67c61f57515b15ff844db4c22d0ef4c49b4',
    'outer_manifest': '49b3186d2683d97627aca96ab3b4ae224d0baac7db54aef1be420b68b7de3511',
    'inner_manifest': 'f3c521bb620603b988027d80fdb1359622c40a2534688b537294070330bd7904',
    'receipt': '247f02d34b458852f62a90589d5af923714a8df25b652ec080baf129c3d6629d',
    'actual_wait': '9a09fcde11a0c792cbef13ea4a96fb50b9de62d8c9d1be0f4ed8a2f86bfb9653',
    'h_terminal': '98cf3a94d564e509698fdb7aa14404705841ffefe9008a72d0f1029bc5df412c',
    'job_id': '1a2991d3b66-d253-417c'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected regular identity input: '+str(path))
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def read(path):
    return json.loads(Path(path).read_bytes())


def closed(root, sha):
    require(identity(root/'MANIFEST.json')['sha256'] == sha, 'Qualification manifest identity changed')
    expected = read(root/'MANIFEST.json')
    paths = {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file() and p != root/'MANIFEST.json'}
    require(set(paths) == set(expected) and all(not p.is_symlink() for p in root.rglob('*')), 'Unclosed qualification inventory')
    for name, path in paths.items():
        require(path.resolve().is_relative_to(root.resolve()) and identity(path) == expected[name], 'Changed qualification member: '+name)
    return expected


def qualification(args):
    root = args.qualification
    files = closed(root, QUALIFICATION['outer_manifest'])
    require(len(files) == 26, 'Wrong qualification closure size')
    require(identity(root/'qualification/MANIFEST.json')['sha256'] == QUALIFICATION['inner_manifest'], 'Inner qualification changed')
    require(read(root/'qualification/MANIFEST.json') == {k[14:]: v for k, v in files.items()
        if k.startswith('qualification/') and k != 'qualification/MANIFEST.json'}, 'Inner closure does not match outer')
    for name, key in (('EXIT_RECEIPT.json', 'receipt'), ('DRIVER_WAIT.json', 'actual_wait')):
        require(identity(root/name)['sha256'] == QUALIFICATION[key], 'Prior actual wait/receipt changed')
    require(identity(args.qualification_terminal)['sha256'] == QUALIFICATION['h_terminal'], 'Original H terminal changed')
    raw = read(args.qualification_terminal)
    require(raw.get('isError') is False and len(raw['content']) == 1 and raw['content'][0]['type'] == 'text', 'Not original H terminal')
    status = json.loads(raw['content'][0]['text'])
    require(status['job_id'] == QUALIFICATION['job_id'] and status['state'] == 'succeeded'
        and status['exit_code'] == 0 and status['timed_out'] is False and status['cancelled'] is False
        and all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed')), 'Qualification outer did not exit successfully')
    outer, inner = read(root/'RESULT.json'), read(root/'qualification/RESULT.json')
    receipt, wait = read(root/'EXIT_RECEIPT.json'), read(root/'DRIVER_WAIT.json')
    require(outer['passed'] is True and inner['passed'] is True and receipt['actual_exit_code']
        == wait['actual_exit_code'] == outer['driver_exit_code'] == outer['exit_code'] == inner['exit_code'] == 0,
        'Qualification exit chain failed')
    require(outer['identity_before'] == outer['identity_after'] == outer['final_identity']
        and inner['identity_before'] == inner['identity_after'] and inner['publication'] == QUALIFICATION['publication'], 'Qualification identity changed')
    require(outer['descendant_cleanup']['complete'] is True and outer['descendant_cleanup']['final_waitid'] == 'ECHILD'
        and outer['descendant_cleanup']['observed'] == [] and outer['timed_out'] is False
        and outer['journal_complete'] is True and outer['journal_failures'] == [], 'Qualification cleanup/logs did not close')
    require(inner['completed_seeds'] == [1103, 2207, 3301] and inner['optimizer_updates'] == 0
        and inner['gradient_tensor_comparisons'] == 324 and inner['difference_comparisons'] == 216
        and inner['actual_forward_macs'] == 72386880 and inner['categorical_draws'] == 0
        and inner['validation_or_test_arrays_opened'] is False, 'Different scientific qualification')
    checks = [json.loads(line) for line in (root/'qualification/checks.jsonl').read_text().splitlines()]
    require(len(checks) == inner['checks'] == 3448 and all(row['passed'] is True for row in checks), 'Qualification checks not all passed')
    return inner['identity_before'], dict(outer_manifest=identity(root/'MANIFEST.json'),
        inner_manifest=identity(root/'qualification/MANIFEST.json'), receipt=identity(root/'EXIT_RECEIPT.json'),
        actual_wait=identity(root/'DRIVER_WAIT.json'), terminal=identity(args.qualification_terminal), actual_outer_exit=0)


def bind(args):
    require(len(args.publication) == 40 and all(c in '0123456789abcdef' for c in args.publication), 'Exact publication required')
    require(identity(HERE/'SOURCE_FREEZE.json')['sha256'] == args.freeze_sha256, 'Paired source freeze changed')
    frozen = read(HERE/'SOURCE_FREEZE.json')
    require(frozen['schema'] == 'hepta.factorized-paired-training.freeze.v1' and frozen['plan'] == PLAN
        and set(frozen['sources']) == set(SOURCES), 'Different paired training plan')
    own = {name: identity(HERE/name) for name in SOURCES}
    require(own == frozen['sources'], 'Paired source bytes changed')
    previous, gate = qualification(args)
    observed = dict(shared_freeze=identity(args.shared_source/'SOURCE_FREEZE.json'),
        helper_freeze=identity(args.helpers/'SOURCE_FREEZE.json'), reference_model=identity(args.reference_model),
        interpreter=identity(Path(sys.executable).resolve()))
    require(observed['shared_freeze'] == previous['freeze'] and observed['helper_freeze'] == previous['helper_freeze']
        and observed['reference_model'] == previous['reference_model'] and observed['interpreter'] == previous['interpreter'], 'Changed fixed dependency/ABI runtime')
    for key, root, expected in (('shared', args.shared_source, previous['sources']),
                               ('helpers', args.helpers, previous['helpers']), ('inputs', args.inputs, previous['inputs'])):
        observed[key] = {name: identity(root/name) for name in expected}
        require(observed[key] == expected, 'Changed fixed '+key)
    require(sys.version_info[:3] == (3, 14, 4) and Path(sys.prefix).resolve() == args.runtime_prefix.resolve(), 'Wrong isolated interpreter')
    return dict(freeze=identity(HERE/'SOURCE_FREEZE.json'), sources=own, dependencies=observed, qualification=gate)


def load_runtime(args):
    """Only call after bind; no scientific array is opened by this loader."""
    sys.path.insert(0, str(args.helpers.resolve()))
    sys.path.insert(0, str(args.shared_source.resolve()))
    io = importlib.import_module('experiment_io')
    runtime = io.runtime(args.runtime_prefix)
    model_class = io.model_class(args.reference_model)
    importlib.import_module('objectives')
    require_origins(args)
    return io, model_class, runtime


def require_origins(args):
    expected = {'experiment_io': args.helpers/'experiment_io.py', 'path_math': args.helpers/'path_math.py',
        'estimators': args.helpers/'estimators.py', 'selected_paths': args.helpers/'selected_paths.py',
        'complete_diagnostics': args.helpers/'complete_diagnostics.py',
        'shared_objective': args.shared_source/'shared_objective.py', 'objectives': HERE/'objectives.py'}
    for name, path in expected.items():
        require(name in sys.modules and Path(sys.modules[name].__file__).resolve() == path.resolve(), 'Unexpected loaded module: '+name)
    return {name: str(path.resolve()) for name, path in expected.items()}


def options():
    parser = argparse.ArgumentParser(__doc__)
    for name in ('inputs', 'reference-model', 'helpers', 'shared-source', 'runtime-prefix',
                 'qualification', 'qualification-terminal', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--publication', required=True)
    args = parser.parse_args()
    protected = [HERE, args.inputs, args.reference_model.parent, args.helpers, args.shared_source,
                 args.runtime_prefix, args.qualification, args.qualification_terminal.parent]
    require(all(p.is_absolute() for p in (*protected, args.output)), 'Absolute paths required')
    require(all(not args.output.resolve().is_relative_to(p.resolve()) and not p.resolve().is_relative_to(args.output.resolve())
                for p in protected), 'Output overlaps fixed source or data')
    args.output.mkdir(parents=True, exist_ok=False)
    return args
