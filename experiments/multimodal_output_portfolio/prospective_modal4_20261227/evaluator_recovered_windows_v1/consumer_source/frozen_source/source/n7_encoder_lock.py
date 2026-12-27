"""Actual CPU preselection lock and complete saved execution binding."""
import importlib
from pathlib import Path
import sys
from pp_io import external, parse, read, file_pin, relative, pin


def load_port(port, source_root):
    if (port['schema'] != 'ndu.modal4.n7.cpu-admission-port.v1'
            or port['frozen'] is not True or port['backend'] != 'desktop-cpu-f32'
            or port['module'] != 'admit_encoder' or port['function'] != 'admit_encoder'
            or port['entry_member'] != 'admit_encoder.py'):
        raise ValueError('Explicit frozen CPU source port; GPU evidence is not interchangeable')
    root = Path(source_root) / 'dependencies/cpu'
    for name, record in port['files'].items():
        if file_pin(relative(root, name), 2 << 20) != record:
            raise ValueError('Whole unchanged CPU dependency: ' + name)
    raw = read(root/'SOURCE_MANIFEST.json', 1 << 20)
    manifest = parse(raw)
    if (pin(raw)['sha256'] != port['source_manifest_sha256']
            or port['files'] != {**manifest['files'], 'SOURCE_MANIFEST.json': pin(raw)}):
        raise ValueError('CPU port includes its entire exact original source manifest')
    # Shared return readers are byte-identical to the original B2 dependency.
    # A different already-imported implementation is rejected before use.
    for name, record in manifest['files'].items():
        if name.endswith('.py') and name[:-3] in sys.modules:
            module = sys.modules[name[:-3]]
            if file_pin(Path(module.__file__).resolve(), 2 << 20) != record:
                raise ValueError('Conflicting loaded CPU reader module: ' + name)
    sys.path.insert(0, str(root))
    gate = importlib.import_module('cpu_environment')
    gate.source_gate(root, port['source_manifest_sha256'])
    module = importlib.import_module(port['module'])
    if Path(module.__file__).resolve() != (root/port['entry_member']).resolve():
        raise ValueError('CPU admission entry comes from the declared readonly dependency')
    return root, module


def actual_lock(descriptor, *, port, source_root):
    root, _ = load_port(port, source_root)
    value = parse(external(descriptor, 2 << 20))
    from cpu_lock import validate_lock
    proof = validate_lock(value, root, port['source_manifest_sha256'])
    return value, {'lock': descriptor, 'environment_actual': value['environment_actual'],
        'environment_admission': proof, 'backend': 'desktop-cpu-f32',
        'eleven_original_sources_checked': True,
        'actual_metadata_only_scope_preserved': True,
        'plan_points_to_lock_and_lock_has_no_reverse_plan_identity': True}


def bind_saved_execution(returned, lock_descriptor, lock, *, port):
    if (returned['schema'] != 'ndu.modal4.cpu-encoder-admission.v1'
            or returned['passed'] is not True or returned['backend'] != 'desktop-cpu-f32'
            or returned['source_manifest_sha256'] != port['source_manifest_sha256']
            or returned['model_freeze_identity'] != lock['model_freeze_identity']
            or {k:returned['encoder_lock'][k] for k in ('bytes','sha256')}
               != {k:lock_descriptor[k] for k in ('bytes','sha256')}
            or returned['new_scientific_calls'] != 0
            or returned['target_release_authorized'] is not False):
        raise ValueError('Complete CPU consumer must bind the exact preselection lock original')
    # The frozen CPU consumer validates the archived original lock, normal,
    # both full archives and every retained typed word independently.
    if external(returned['encoder_lock'], 2 << 20) != external(lock_descriptor, 2 << 20):
        raise ValueError('Exact original preselection lock bytes used by the saved encoder')
    return {'encoder_lock_matches_saved_execution': True, 'backend': 'desktop-cpu-f32',
        'source_manifest_sha256': port['source_manifest_sha256'],
        'new_environment_model_or_scientific_calls': 0}
