"""Pure saved-text/JSON metadata assembly; no proposed code is imported."""
from pathlib import Path
import copy
import hashlib
import json

root = Path(__file__).resolve().parent
pre, post = root / 'preimage', root / 'postimage'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + '\n')


def identity(domain, value):
    body = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return sha(domain.encode('ascii') + b'\0' + body)


raw_pins = {
    'runtime-files.json': '62f08c2f9fbf58779b4181c2eb985003c5ab80ea',
    'release-map.json': 'c86124f03985e015d412ba2013eb2315c965ae28',
    'hepta-compute': '8f6a2a547da5c005a1fb036445a429c502c1ee3f',
    'hepta-colab-account': '94fc7230dac4c835ec0f92427bfddeab02802c6f',
}
for name, expected in raw_pins.items():
    body = (pre / name).read_bytes()
    # apply_patch's Add File envelope may have appended one final newline.
    # Match the already issued immutable object, never guess or reserialize it.
    if git(body) != expected and body.endswith(b'\n') and git(body[:-1]) == expected:
        body = body[:-1]
        (pre / name).write_bytes(body)
    assert git(body) == expected, name

old_map = json.loads((pre / 'release-map.json').read_bytes())
old_runtime = json.loads((pre / 'runtime-files.json').read_bytes())
old_job = old_map['job_registry']['releases'][old_map['job_registry']['current']]
assert identity('hepta.colab.job-release.v1', old_job) == old_map['control']['base_job_release_sha256']
assert identity('hepta.colab.control-closure.v1', {k: v for k, v in old_map['control'].items() if k != 'sha256'}) == old_map['control']['sha256']

updated = {p.name: sha(p.read_bytes()) for p in post.glob('*.py')}
new_job = copy.deepcopy(old_job)
new_label = 'private-inputs-process-v1'
new_job['directory'] = '/home/qian-qi/.hepta-colab-releases/' + new_label
for name in ('account_launcher.py', 'hepta_colab.py', 'remote_runner.py', 'release_dispatcher.py', 'colab_private_protocol.py'):
    new_job['files'][name] = updated[name]
new_job['runner_sha256'] = updated['remote_runner.py']
new_map = copy.deepcopy(old_map)
new_map['job_registry']['releases'][new_label] = new_job
new_map['job_registry']['current'] = new_label
control = new_map['control']
control['label'] = 'private-inputs-process-control-v1'
control['directory'] = '/home/qian-qi/.hepta-colab-releases/' + control['label']
control['base_job_release'] = new_label
control['base_job_release_sha256'] = identity('hepta.colab.job-release.v1', new_job)
control['runner_sha256'] = updated['remote_runner.py']
for name in ('account_launcher.py', 'hepta_colab.py', 'remote_runner.py', 'colab_private_protocol.py'):
    control['files'][name] = updated[name]
control['sha256'] = identity('hepta.colab.control-closure.v1', {k: v for k, v in control.items() if k != 'sha256'})
dump(post / 'release-map.proposed.json', new_map)

runtime = copy.deepcopy(old_runtime)
for name in ('hepta_compute_base.py', 'hepta_compute_adoption.py', 'colab_private_protocol.py'):
    runtime['files'][name] = updated[name]
dump(post / 'runtime-files.proposed.json', runtime)

compute_old = (pre / 'hepta-compute').read_text()
compute_new = compute_old.replace('v13-colab-collection-decoupled-7201', 'v14-colab-private-inputs-process-v1')
assert compute_old.count('v13-colab-collection-decoupled-7201') == 1
(post / 'hepta-compute.proposed').write_text(compute_new)
colab_old = (pre / 'hepta-colab-account').read_text()
colab_new = colab_old.replace('20261201-manage-control-dispatch-v2/release_dispatcher.py',
                            'private-inputs-process-dispatch-v1/release_dispatcher.py')
colab_new = colab_new.replace('6c94197c4da9211201fbbac3a748804eb37619f7ddf24c475230bc1d95cc4800', updated['release_dispatcher.py'])
assert colab_new != colab_old
(post / 'hepta-colab-account.proposed').write_text(colab_new)

copies = []
for new, old, names in ((new_job, old_job, new_job['files']),
                        (control, old_map['control'], control['files'])):
    for name, expected in names.items():
        local = post / name
        changed = name in updated and updated[name] == expected and old['files'].get(name) != expected
        if not changed:
            assert old['files'][name] == expected
        copies.append({'destination': new['directory'] + '/' + name,
                       'source_kind': 'prepared_local_postimage' if changed else 'unchanged_deployed_file_with_required_hash',
                       'source': str(local) if changed else old['directory'] + '/' + name,
                       'sha256': expected})
router_old = '/home/qian-qi/.hepta-kaggle-adoption-releases/v13-colab-collection-decoupled-7201'
router_new = '/home/qian-qi/.hepta-kaggle-adoption-releases/v14-colab-private-inputs-process-v1'
for name, expected in runtime['files'].items():
    changed = name in ('hepta_compute_base.py', 'hepta_compute_adoption.py', 'colab_private_protocol.py')
    copies.append({'destination': router_new + '/' + name,
                   'source_kind': 'prepared_local_postimage' if changed else 'unchanged_deployed_file_with_required_hash',
                   'source': str(post / name) if changed else router_old + '/' + name,
                   'sha256': expected})
for name, target in (
    ('bootstrap_fixed.py', router_new + '/bootstrap_fixed.py'),
    ('runtime-files.proposed.json', router_new + '/runtime-files.json'),
    ('release_dispatcher.py', '/home/qian-qi/.hepta-colab-releases/private-inputs-process-dispatch-v1/release_dispatcher.py'),
    ('release-map.proposed.json', '/home/qian-qi/.config/hepta-colab/release-map.json'),
    ('hepta-compute.proposed', '/home/qian-qi/.local/bin/hepta-compute'),
    ('hepta-colab-account.proposed', '/home/qian-qi/.local/bin/hepta-colab-account')):
    copies.append({'destination': target, 'source_kind': 'prepared_local_postimage',
                   'source': str(post / name), 'sha256': sha((post / name).read_bytes())})
dump(root / 'INSTALL_COPY_PLAN.json', {
    'schema': 'hepta-colab-private-inputs-install-copy-plan-v1', 'status': 'PREPARED_NOT_DEPLOYED',
    'deployment_authority': 'ROOT after review', 'source_read_only_now': True,
    'source_paths_must_be_rechecked_at_install': True,
    'unread_unchanged_files_not_claimed_newly_reviewed': True,
    'preserve_all_historical_release_entries': True, 'do_not_overwrite_existing_release_directories': True,
    'mutable_entrypoint_changes_require_original_full_hash_match': raw_pins,
    'copies': copies,
})
dump(root / 'RELEASE_METADATA_DELTA.json', {
    'schema': 'hepta-colab-private-inputs-release-metadata-delta-v1',
    'original_job_registry_unchanged_except_current_and_one_added_entry': True,
    'original_control_management_logic_unchanged': True,
    'old': {name: {'git_blob': git((pre / name).read_bytes()), 'sha256': sha((pre / name).read_bytes())}
            for name in raw_pins},
    'new': {name: {'git_blob_computed_not_yet_published': git((post / name).read_bytes()),
                  'sha256': sha((post / name).read_bytes()), 'bytes': (post / name).stat().st_size}
            for name in ('release-map.proposed.json', 'runtime-files.proposed.json',
                         'hepta-compute.proposed', 'hepta-colab-account.proposed')},
    'deployment_performed': False,
})
print(json.dumps({'postimage_files': len(list(post.iterdir())), 'copy_plan_entries': len(copies),
                  'new_job_release': new_label, 'control_binding_sha256': control['sha256']}))
