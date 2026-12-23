"""Saved successful qualification is an input, never a request to rerun it."""
import hashlib
import json
from pathlib import Path


def identity(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Expected an ordinary evidence file')
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def gate(root, qualification, terminal):
    freeze = json.loads((root/'SOURCE_FREEZE.json').read_text())
    bound = freeze['qualification']
    files = {'outer_result': qualification/'RESULT.json',
             'outer_manifest': qualification/'MANIFEST.json',
             'driver_wait': qualification/'DRIVER_WAIT.json',
             'inner_result': qualification/'science/RESULT.json',
             'inner_manifest': qualification/'science/MANIFEST.json', 'tool_terminal': terminal}
    for name, path in files.items():
        if identity(path) != bound[name]:
            raise ValueError('Qualification evidence identity differs: '+name)
    manifest = json.loads(files['outer_manifest'].read_text())
    actual_names = {str(p.relative_to(qualification)) for p in qualification.rglob('*') if p.is_file()}
    if actual_names != set(manifest)|{'MANIFEST.json'} or any(p.is_symlink() for p in qualification.rglob('*')):
        raise ValueError('Qualification evidence directory differs')
    for name, expected in manifest.items():
        if Path(name).is_absolute() or '..' in Path(name).parts or identity(qualification/name) != expected:
            raise ValueError('Qualification payload differs: '+name)
    raw = json.loads(terminal.read_text())
    observed = json.loads(raw['content'][0]['text'])
    if (observed['job_id'] != bound['job_id'] or observed['state'] != 'succeeded'
            or observed['exit_code'] != 0 or observed['timed_out']
            or not all(observed[key] for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))):
        raise ValueError('Real upstream qualification terminal was not successful')
    outer = json.loads(files['outer_result'].read_text())
    wait = json.loads(files['driver_wait'].read_text())
    result = json.loads(files['inner_result'].read_text())
    if (outer['passed'] is not True or outer['exit_code'] != 0 or outer['child_returncode'] != 0
            or outer['timed_out'] is not False or outer['identity_before'] != outer['identity_after']
            or outer['descendant_cleanup']['complete'] is not True
            or outer['descendant_cleanup']['observed'] != []
            or outer['descendant_cleanup']['final_waitid'] != 'ECHILD'
            or wait['returncode'] != 0 or wait['driver_waited'] is not True):
        raise ValueError('Owned qualification closure differs')
    if (result['passed'] is not True or result['exit_code'] != 0 or result['optimizer_updates'] != 0
            or result['identity_before'] != result['identity_after']
            or result['publication'] != bound['publication']
            or result['plan']['gradient_tensor_comparisons'] != 528
            or len(json.loads(files['inner_manifest'].read_text())) != 35):
        raise ValueError('Qualification scope or source changed')
    current = {**freeze['sources'], **freeze['inputs']}
    qualified = result['identity_before']['files']
    if any(current.get(name) != expected for name, expected in qualified.items()):
        raise ValueError('Training changed a qualified source or input')
    return dict(actual_upstream_job=bound['job_id'], source_publication=bound['publication'],
                artifacts={name: identity(path) for name, path in files.items()},
                qualified_file_count=len(qualified), scientific_reruns=0,
                scope='Consumes saved qualification closure and real upstream terminal; no new model call')
