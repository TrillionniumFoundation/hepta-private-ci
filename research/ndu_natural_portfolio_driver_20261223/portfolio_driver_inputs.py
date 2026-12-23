"""Whole original artifact and original process-record binding; no graph scoring."""
import math
from pathlib import Path

from portfolio_driver_sources import ARMS, POSTERIOR_DRIVER_SHA, digest, need, sha

SPEC_FIELDS = {'schema', 'arm', 'archive', 'audit', 'posterior_root',
               'posterior_manifest', 'posterior_terminal', 'posterior_result',
               'process', 'stdout', 'stderr'}
FILE_CAPS = {'audit': 4 * 1024**2, 'process': 65536,
             'stdout': 1024**2, 'stderr': 1024**2}
POSTERIOR_FILES = {
    'posterior_manifest': ('OUTPUT_MANIFEST.json', 1024**2),
    'posterior_terminal': ('TERMINAL.private.json', 65536),
    'posterior_result': ('RESULT.private.json', 1024**2),
}


def descriptor(value, cap, with_path=True):
    keys = {'bytes', 'sha256', 'path'} if with_path else {'bytes', 'sha256'}
    need(type(value) is dict and set(value) == keys and type(value['bytes']) is int
         and 0 <= value['bytes'] <= cap and digest(value['sha256']), 'Exact bounded external descriptor')
    if with_path:
        path = Path(value['path']) if type(value['path']) is str else None
        need(path is not None and path.is_absolute() and path.resolve() == path,
             'Canonical original path without symlink components')
    return value


def specification(path, expected, io):
    raw, identity = io.read_original(path, 65536)
    need(digest(expected) and sha(raw) == expected, 'Externally sealed complete input specification')
    value = io.parse(raw, 65536)
    need(type(value) is dict and set(value) == SPEC_FIELDS
         and value['schema'] == 'fixed-generator-original-portfolio-inputs-v1'
         and value['arm'] in ARMS, 'One explicit original arm; no implicit model selection')
    descriptor(value['archive'], 128 * 1024**2)
    need(value['archive']['bytes'] > 0, 'Nonempty complete original ZIP')
    for name, cap in FILE_CAPS.items():
        descriptor(value[name], cap)
    root = Path(value['posterior_root']) if type(value['posterior_root']) is str else None
    need(root is not None and root.is_absolute() and root.resolve() == root and root.is_dir(),
         'Canonical original posterior output directory')
    for name, (_filename, cap) in POSTERIOR_FILES.items():
        descriptor(value[name], cap, False)
    names = [value[name]['path'] for name in ('archive', *FILE_CAPS)]
    need(len(set(names)) == len(names), 'Distinct original archive, audit, process and two logs')
    return value, raw, identity


def read_bound(path, expected, cap, io):
    raw, identity = io.read_original(path, cap)
    need({k: identity[k] for k in ('bytes', 'sha256')}
         == {k: expected[k] for k in ('bytes', 'sha256')}, 'Complete original bytes match external identity')
    return raw, identity


def validate_process(spec, receipt, stdout, original_log_words):
    """The real original receipt has no argv or output path; never invent either."""
    need(type(receipt) is dict and set(receipt) == {'archive_sha256', 'audit_sha256', 'error',
         'original_logs', 'returncode', 'source_manifest_sha256', 'wall_seconds'},
         'Exact retained original process-control record schema')
    need(type(receipt['returncode']) is int and receipt['returncode'] == 0
         and receipt['error'] is None and receipt['source_manifest_sha256'] == POSTERIOR_DRIVER_SHA
         and receipt['archive_sha256'] == spec['archive']['sha256']
         and receipt['audit_sha256'] == spec['audit']['sha256'],
         'Original successful process binds the same old source, complete ZIP and independent audit')
    need(type(receipt['wall_seconds']) in (int, float) and math.isfinite(receipt['wall_seconds'])
         and receipt['wall_seconds'] >= 0, 'Recorded finite nonnegative original duration')
    expected_logs = {Path(spec[name]['path']).name: {k: spec[name][k] for k in ('bytes', 'sha256')}
                     for name in ('stdout', 'stderr')}
    need(len(expected_logs) == 2 and receipt['original_logs'] == expected_logs,
         'Both complete original logs bind to the externally sealed record')
    for name in ('stdout', 'stderr'):
        raw = original_log_words[name]
        need(type(raw) is bytes and len(raw) == spec[name]['bytes']
             and sha(raw) == spec[name]['sha256'], 'Original stdout/stderr words are retained unchanged')
    need(type(stdout) is dict and set(stdout) == {'arm', 'mode', 'passed', 'progress'}
         and stdout['arm'] == spec['arm'] and stdout['mode'] == 'train' and stdout['passed'] is True,
         'Original CLI stdout agrees with the fixed arm and complete training conversion')
    progress = stdout['progress']
    need(type(progress) is dict and set(progress) == {'stage', 'pending', 'original_trees_written',
         'typed_laws_written', 'batches_completed'} and progress['stage'] == 'complete'
         and progress['pending'] is None and all(type(progress[k]) is int and progress[k] == v
             for k, v in {'original_trees_written': 56, 'typed_laws_written': 56,
                          'batches_completed': 7}.items()), 'Original process completed all seven batches')
    return dict(passed=True, original_exit_code=0, original_source_manifest_sha256=POSTERIOR_DRIVER_SHA,
        original_control_record_has_argv=False, original_control_record_has_output_path=False,
        output_directory_association='externally sealed spec plus complete gate using the same source/ZIP/audit',
        original_logs_bound=True, process_reexecuted=False)


def bind_inputs(spec, io, modules, output):
    identities, words = {}, {}
    for name, cap in FILE_CAPS.items():
        raw, identities[name] = read_bound(spec[name]['path'], spec[name], cap, io)
        words[name] = raw
        output.write('original/' + name + '.original', raw, cap)
    process = validate_process(spec, io.parse(words['process'], 65536),
                               io.parse(words['stdout'], 1024**2), words)
    root = Path(spec['posterior_root'])
    for name, (filename, cap) in POSTERIOR_FILES.items():
        raw, identities[name] = read_bound(root / filename, spec[name], cap, io)
        words[name] = raw
        output.write('original/' + filename, raw, cap)
    gate = modules['posterior_gate'].verify_complete(root, POSTERIOR_DRIVER_SHA,
        spec['audit']['sha256'], spec['archive']['sha256'], process['original_exit_code'])
    need(gate['passed'] is True and gate['mode'] == 'train' and gate['arm'] == spec['arm']
         and gate['batches'] == 7 and gate['original_trees'] == 56
         and gate['original_terminal_projections'] == 4088,
         'Complete seven-batch original posterior gate; no selective directory admission')
    for name, (filename, cap) in POSTERIOR_FILES.items():
        raw, after = read_bound(root / filename, spec[name], cap, io)
        need(after == identities[name] and raw == words[name], 'Critical originals stable through complete gate')
    posterior_result = io.parse(words['posterior_result'], 1024**2)
    output.json('ORIGINAL_PROCESS_BINDING.json', process)
    output.json('ORIGINAL_POSTERIOR_GATE_BEFORE.json', gate)
    output.json('INPUT_IDENTITIES_BEFORE.json', identities, 262144)
    return words, identities, posterior_result, gate


def recheck_inputs(spec, io, modules, identities, previous_gate):
    after = {}
    for name, cap in FILE_CAPS.items():
        _raw, after[name] = read_bound(spec[name]['path'], spec[name], cap, io)
    root = Path(spec['posterior_root'])
    for name, (filename, cap) in POSTERIOR_FILES.items():
        _raw, after[name] = read_bound(root / filename, spec[name], cap, io)
    need(after == identities, 'All original process, logs, audit and critical posterior bytes/stat unchanged')
    gate = modules['posterior_gate'].verify_complete(root, POSTERIOR_DRIVER_SHA,
        spec['audit']['sha256'], spec['archive']['sha256'], 0)
    need(gate == previous_gate, 'Complete original posterior namespace remains fully bound after solver work')
    for name, (filename, cap) in POSTERIOR_FILES.items():
        _raw, current = read_bound(root / filename, spec[name], cap, io)
        need(current == identities[name], 'Final manifest and terminal remain unchanged through recheck')
    return after, gate
