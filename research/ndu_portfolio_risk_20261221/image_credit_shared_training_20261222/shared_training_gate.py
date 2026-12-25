"""Consume the completed shared-expression qualification; never execute it again."""
import hashlib
import json
from pathlib import Path


CORE = ('model.py', 'path_math.py', 'selected_paths.py', 'coupled_uniforms.py',
        'conditional_credit.py', 'conditional_credit_shared.py', 'proposal_masses.py',
        'selected_risk.py', 'selected_state.py', 'torch_objective.py')


def identity(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Expected ordinary qualification evidence')
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def gate(root, qualification, terminal):
    freeze = json.loads((root/'SOURCE_FREEZE.json').read_text())
    bound = freeze['qualification']
    files = dict(outer_result=qualification/'RESULT.json', outer_manifest=qualification/'MANIFEST.json',
                 driver_wait=qualification/'DRIVER_WAIT.json', inner_result=qualification/'science/RESULT.json',
                 inner_manifest=qualification/'science/MANIFEST.json', tool_terminal=terminal)
    for name, path in files.items():
        if identity(path) != bound[name]:
            raise ValueError('Qualification evidence identity differs: '+name)
    manifest = json.loads(files['outer_manifest'].read_text())
    names = {str(p.relative_to(qualification)) for p in qualification.rglob('*') if p.is_file()}
    if names != set(manifest)|{'MANIFEST.json'} or any(p.is_symlink() for p in qualification.rglob('*')):
        raise ValueError('Qualification evidence closure differs')
    for name, expected in manifest.items():
        if Path(name).is_absolute() or '..' in Path(name).parts or identity(qualification/name) != expected:
            raise ValueError('Qualification member differs: '+name)
    observed = json.loads(json.loads(terminal.read_text())['content'][0]['text'])
    if (observed['job_id'] != bound['job_id'] or observed['state'] != 'succeeded'
            or observed['exit_code'] != 0 or observed['timed_out']
            or not all(observed[k] for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))):
        raise ValueError('Actual upstream qualification did not pass')
    outer, wait, result = (json.loads(files[k].read_text()) for k in ('outer_result', 'driver_wait', 'inner_result'))
    if (outer['passed'] is not True or outer['exit_code'] != 0 or outer['child_returncode'] != 0
            or outer['publication'] != bound['publication'] or outer['timed_out'] is not False
            or outer['identity_before'] != outer['identity_after'] or outer['journal_failures']
            or outer['output_complete'] is not True or wait['returncode'] != 0 or wait['driver_waited'] is not True
            or outer['descendant_cleanup']['complete'] is not True
            or outer['descendant_cleanup']['observed'] != [] or outer['descendant_cleanup']['final_waitid'] != 'ECHILD'):
        raise ValueError('Owned qualification exit or cleanup differs')
    before = json.loads((qualification/'science/IDENTITY_BEFORE.json').read_text())
    after = json.loads((qualification/'science/IDENTITY_AFTER.json').read_text())
    if (before != after or before['files'] != outer['identity_before']['science']
            or before['freeze'] != bound['scientific_freeze']
            or outer['identity_before']['source_freeze'] != bound['scientific_freeze']
            or outer['identity_before']['execution_freeze'] != bound['execution_freeze']):
        raise ValueError('Qualified scientific identity differs')
    if (result['passed'] is not True or result['plan'] != bound['plan']
            or result['pairs'] != 18 or result['gradient_comparisons'] != 396 or result['selected_paths'] != 768
            or result['optimizer_updates'] != 0 or result['full_tree_calls'] != 0
            or len(json.loads(files['inner_manifest'].read_text())) != 39
            or len(result['cases']) != 18 or any(len(c['gradients']) != 22 or not all(g['passed'] for g in c['gradients'])
                                               for c in result['cases'])):
        raise ValueError('Shared qualification scope differs')
    current = {**freeze['sources'], **freeze['inputs']}
    for name in (*CORE, 'data.npz', 'generator.npz', 'actor.npz'):
        if current.get(name) != before['files'][name]:
            raise ValueError('Training changed a qualified kernel or input: '+name)
    return dict(actual_upstream_job=bound['job_id'], source_publication=bound['publication'],
                artifacts={name: identity(path) for name, path in files.items()},
                qualified_core_files=len(CORE), qualified_training_inputs=3, scientific_reruns=0,
                qualification_only_dependencies_not_imported=True,
                scope='Saved finite compatibility, full artifact closure and actual exit; no universal training-equivalence claim')


def unshared_reference(root, seed, initial):
    folder = root/'unshared_baselines'/str(seed)
    manifest = json.loads((folder/'MANIFEST.json').read_text())
    if identity(folder/'RESULT.json') != manifest['RESULT.json']:
        raise ValueError('Retained unshared result differs')
    result = json.loads((folder/'RESULT.json').read_text())
    if (result['seed'] != seed or result['arm'] != 'iid_credit' or result['completed'] is not True
            or result['updates'] != 600 or result['selected_paths'] != 76800
            or result['selected_update_full_tree_calls'] != 0 or result['initial_state'] != initial):
        raise ValueError('Retained unshared scope or initial state differs')
    return result
