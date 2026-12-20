"""Text, JSON and integer closure only. No proposed module import/AST/compile."""
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parent
pre, post = root / 'preimage', root / 'postimage'
checks = []


def sha(body):
    return hashlib.sha256(body).hexdigest()


def git(body):
    return hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest()


def check(label, value, evidence=None):
    checks.append({'check': label, 'passed': bool(value), 'evidence': evidence})
    if not value:
        raise ValueError(label)


def block(text, first, last):
    start = text.index(first)
    return text[start:text.index(last, start + len(first))].rstrip()


delta = json.loads((root / 'EXACT_SOURCE_DELTAS.json').read_bytes())
for name, entry in delta.items():
    before, after = (pre / name).read_text(), (post / name).read_text()
    check(name + ': preimage SHA', sha(before.encode()) == entry['before_sha256'])
    current = before
    for k, row in enumerate(entry['edits']):
        check(f'{name}: edit {k} unique preimage', current.count(row['before']) == row['count'])
        check(f'{name}: edit {k} before SHA', sha(current.encode()) == row['pre_sha256'])
        current = current.replace(row['before'], row['after'])
        check(f'{name}: edit {k} after SHA', sha(current.encode()) == row['post_sha256'])
    check(name + ': full forward equals postimage', current == after)
    for k, row in reversed(list(enumerate(entry['edits']))):
        check(f'{name}: reverse {k} unique postimage', current.count(row['after']) == row['count'])
        current = current.replace(row['after'], row['before'])
        check(f'{name}: reverse {k} intermediate SHA', sha(current.encode()) == row['pre_sha256'])
    check(name + ': full reverse equals original', current == before)

unchanged = {
 'hepta_colab.py': [
    ('Profile', '@dataclass(frozen=True)', '\n\nclass Provider'),
    ('run claim', '    def claim(self, job_id):', '\n    def problem('),
    ('read-only ledger', '@contextmanager\ndef read_only_ledger', '\ndef inspect_submission_key'),
    ('cancel delivery', '    def _deliver_cancel(', '\n    def _validate_entry('),
    ('SDK auth/session initialization', 'class OfficialSDKProvider:', '\n    def _bounded_contents('),
    ('bounded Contents', '    def _bounded_contents(', '\n    def execute('),
    ('SDK execute fixed identities', '    def execute(self, job, code_wrapper, output_hook):', '\n    def read_bytes('),
    ('download', '    def read_bytes(self, remote_path):', '\n    def write_bytes('),
 ],
 'hepta_compute_base.py': [
    ('account identity', 'def account_identity(', '\ndef input_references('),
    ('private existing manifest reader', 'def read_private_manifest(', '\ndef private_input_ready('),
    ('Kaggle submission', 'def kaggle_submit_args(', '\ndef '),
    ('allocation ownership gate', '    def require_colab_ownership(', '\n    def '),
    ('normal provider call and scoped args', '    def call(self, record, args, timeout=90):', '\n    def require_colab_ownership('),
    ('one effect journal', '    def effect(', '\n    def observe_locked('),
 ],
 'hepta_compute_adoption.py': [
    ('account lease', 'class Store(', '\n\nclass Router'),
    ('adoption state and authority', '    def _binding(', '\ndef parser('),
 ],
 'account_launcher.py': [('account configure/scoped profile', 'def configure(', '\ndef main(')],
 'release_dispatcher.py': [
    ('historical registry', 'def _release_map(', '\n\nCONTROL_BINDING_FILES'),
    ('management control identity', 'def _routing_map(', '\ndef _interpreter_target('),
    ('fixed release verification and routing', 'def _verify_release(', '\ndef main('),
 ],
 'bootstrap_fixed.py': [('owned release reads', 'def checked_file(', '\ndef main(')],
 'remote_runner.py': [('resource admission', 'def _hepta_validate_resources(', '\ndef _hepta_main(')],
}
for name, scopes in unchanged.items():
    old, new = (pre / name).read_text(), (post / name).read_text()
    for label, first, last in scopes:
        a, b = block(old, first, last), block(new, first, last)
        check(name + ': unchanged ' + label, a == b, {'bytes': len(a.encode()), 'sha256': sha(a.encode())})
old_adapter, new_adapter = (pre / 'hepta_colab.py').read_text(), (post / 'hepta_colab.py').read_text()
old_control = block(old_adapter, '    def write_bytes(self, remote_path, data):', '\n    def close(')
new_control = block(new_adapter, '    def write_bytes(self, remote_path, data):', '\n    def upload_private_archive(')
check('original 65536 control writer unchanged', old_control == new_control)
check('resource_profiles.py entirely unchanged', (pre / 'resource_profiles.py').read_bytes() == (post / 'resource_profiles.py').read_bytes())
check('standalone helper postimage identical', (root / 'colab_private_protocol.py').read_bytes() == (post / 'colab_private_protocol.py').read_bytes())

old_map, new_map = [json.loads(p.read_bytes()) for p in (pre / 'release-map.json', post / 'release-map.proposed.json')]
for name, row in old_map['job_registry']['releases'].items():
    check('historical registry unchanged: ' + name, new_map['job_registry']['releases'][name] == row)
new_job = new_map['job_registry']['releases'][new_map['job_registry']['current']]
check('one new job release only', len(new_map['job_registry']['releases']) == len(old_map['job_registry']['releases']) + 1 <= 16)
check('new runner maps uniquely', len({r['runner_sha256'] for r in new_map['job_registry']['releases'].values()}) == len(new_map['job_registry']['releases']))
for name in ('account_launcher.py', 'hepta_colab.py', 'remote_runner.py', 'colab_private_protocol.py'):
    actual = sha((post / name).read_bytes())
    check('new job/control dependency: ' + name, new_job['files'][name] == new_map['control']['files'][name] == actual)
check('control management implementation unchanged', new_map['control']['files']['manage_colab.py'] == old_map['control']['files']['manage_colab.py'])
check('SDK interpreter binding unchanged', all(new_job[k] == old_map['control'][k] == new_map['control'][k] for k in ('python', 'python_sha256')))
old_runtime, new_runtime = [json.loads(p.read_bytes()) for p in (pre / 'runtime-files.json', post / 'runtime-files.proposed.json')]
for name, value in old_runtime['files'].items():
    if name not in ('hepta_compute_base.py', 'hepta_compute_adoption.py'):
        check('router authority/dependency unchanged: ' + name, new_runtime['files'][name] == value)
check('router helper hash exact', new_runtime['files']['colab_private_protocol.py'] == sha((post / 'colab_private_protocol.py').read_bytes()))

budget = json.loads((root / 'BUDGET.json').read_bytes())
upper = 8388608 + 131072 + 22 + 17*76 + 2*(13 + 16*120)
check('STORED size bound', upper == budget['stored_archive_static_size_upper_from_declared_caps'] < budget['archive_bytes_hard_admission_maximum'])
check('distinct SDK phases, no control chunk count', budget['official_sdk_execute_calls_per_private_dispatch'] == 2 and budget['private_control_chunk_upload_calls'] == 0)
check('process scope explicit', budget['scientific_child_process']['cgroup_enforced'] is False and budget['aggregate_memory_limit'] is None and budget['aggregate_cpu_quota'] is None)
check('no run claimed', budget['actual_private_cloud_run'] is None and budget['source_preparation_executes_proposed_code'] is False)

index = []
for path in sorted(post.iterdir()):
    body = path.read_bytes()
    index.append({'name': 'postimage/' + path.name, 'bytes': len(body), 'lines': body.count(b'\n'),
                  'sha256': sha(body), 'computed_git_blob_not_yet_published': git(body)})
report = {'schema': 'hepta-colab-private-inputs-static-review-v1', 'status': 'TEXT_AND_DATA_CHECKS_PASSED',
          'checks': checks, 'count': len(checks), 'postimage': index,
          'syntax_or_behavior_test_performed': False, 'source_import_or_AST_or_compile_performed': False,
          'remote_execution_or_upload_performed': False, 'root_deployment_review_required': True}
(root / 'STATIC_REVIEW.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
print(json.dumps({'checks': len(checks), 'all_passed': all(x['passed'] for x in checks),
                  'postimage_files': len(index), 'bytes': sum(x['bytes'] for x in index)}))
