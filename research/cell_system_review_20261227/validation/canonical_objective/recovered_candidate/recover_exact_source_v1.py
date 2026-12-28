"""Recover exact reviewed candidates from immutable GitHub blobs and original failure evidence."""
from pathlib import Path
import difflib
import hashlib
import json
import resource
import subprocess
import tarfile
import time

ROOT = Path('/tmp/hepta-objective-recovery-222d-architecture')
SOURCE = ROOT / 'minimal-source'
BD3 = 'bd3bdb55d5044bba87e8342956fa549e74986e4e48f1783b8a46651502130fca'
C8 = 'c8f88207ae0a9022fb78fe4febde1a7de2e2d4fa5d083ef1136fab4b768a3752'
BASE = '9f1ae4287ce04762858634d5551618aa94c6cfb4'
FIXTURE = 'codex-rs/hepta-agentd/src/state_isolation_tests.rs'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def identity(data):
    return {'bytes': len(data), 'sha256': sha(data),
            'git_blob_sha': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()}

def write_new(path, data):
    with path.open('xb') as stream:
        stream.write(data)

def jbytes(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + '\n').encode()

def main():
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    archive = ROOT / 'bd3-original-failure.tar.gz'
    assert sha(archive.read_bytes()) == 'c35e18bf3c8ab3f4209f6052356ea420b0e7c15566aa9cdae95cb1d9e6512421'
    with tarfile.open(archive) as tar:
        patch = tar.extractfile('evidence/FINAL.patch').read()
        old_identity_bytes = tar.extractfile('evidence/INPUT_CANDIDATE_SOURCE_IDENTITY.json').read()
        report_bytes = tar.extractfile('evidence/RESULT.json').read()
    old = json.loads(old_identity_bytes)
    report = json.loads(report_bytes)
    assert old['patch_sha256'] == BD3 and old['base_commit'] == BASE
    assert sha(patch) == report['final_patch_sha256']
    assert sha(old_identity_bytes) == '44186b4dc505079a1d4a005096b9c53332e6a8694e1982230df5b88eea73e1aa'
    original_path = ROOT / 'recovered-bd3-raw.patch'
    write_new(original_path, patch)
    write_new(ROOT / 'recovered-bd3-source-identity.json', old_identity_bytes)
    commands = []
    def git(*args):
        p = subprocess.run(['git', *args], cwd=SOURCE, capture_output=True)
        commands.append({'command': ['git', *args], 'exit_code': p.returncode})
        if p.returncode:
            raise RuntimeError(p.stderr.decode(errors='replace'))
        return p.stdout
    git('init', '--quiet')
    git('config', '--local', 'core.autocrlf', 'false')
    git('add', '--all')
    git('-c', 'user.name=Hepta recovery', '-c', 'user.email=hepta-recovery@local.invalid',
        '-c', 'commit.gpgSign=false', 'commit', '--quiet', '-m',
        'Minimal 10-file source snapshot; authoritative original source is pinned separately')
    local_head = git('rev-parse', 'HEAD').decode().strip()
    git('apply', '--check', str(original_path))
    git('apply', str(original_path))
    git('add', '--intent-to-add', '--all')
    normalized_bd3 = git('diff', '--binary', '--abbrev=10', 'HEAD')
    assert sha(normalized_bd3) == BD3
    write_new(ROOT / ('recovered-' + BD3[:12] + '.patch'), normalized_bd3)
    for name, expected in old['files'].items():
        data = (SOURCE / name).read_bytes()
        assert {'bytes': len(data), 'sha256': sha(data)} == expected, name
    corrected_names = [
        'codex-rs/hepta-agentd/src/objective_prompt_registry_tests.rs',
        'codex-rs/hepta-agentd/src/prompt_runtime_registry_tests.rs',
    ]
    for name in corrected_names:
        path = SOURCE / name
        data = path.read_bytes()
        needle = b'use pretty_assertions::assert_eq;\n'
        assert data.count(needle) == 1
        path.write_bytes(data.replace(needle, b''))
    prompt = (SOURCE / corrected_names[1]).read_text()
    assert 'use codex_hepta_types::AuthorityPosture;' in prompt
    assert 'assert_eq!(actual.receipt.authority, AuthorityPosture::DENY_ALL);' in prompt
    normalized_c8 = git('diff', '--binary', '--abbrev=10', 'HEAD')
    assert sha(normalized_c8) == C8
    c8_path = ROOT / ('recovered-' + C8[:12] + '.patch')
    write_new(c8_path, normalized_c8)
    c8_files = {name: identity((SOURCE / name).read_bytes()) for name in old['files']}
    assert c8_files[corrected_names[0]]['sha256'] == 'd01e07185a415426b43e10687a751d1050561b1485fd7eb3d4b44fd919afac46'
    assert c8_files[corrected_names[1]]['sha256'] == 'd19e25ef4f0ca51e1814d8c066138e4b532fd481de9c5e9c30267b80a478f39c'
    write_new(ROOT / 'C8_SOURCE_RECOVERY_IDENTITY.json', jbytes({
        'schema': 'hepta-minimal-source-recovery-v1', 'base_commit': BASE,
        'recovered_patch': identity(normalized_c8),
        'original_remote_identity': {
            'bytes': 3994, 'sha256': '3b4fe123f6486060b89de6a269016629956301287bbfed34daaa2d276e4010bf'},
        'files': c8_files, 'scope': 'Exact 17 changed files, not a complete buildable workspace.',
        'git_head_is_minimal_local_snapshot_not_original_commit': local_head,
        'original_candidate_was_executed_on_ROG_and_failed': {'selected': 331, 'passed': 296, 'failed': 35, 'default_ignored': 6},
        'rust_execution_in_this_recovery': False,
    }))
    path = SOURCE / FIXTURE
    previous = path.read_text()
    needle = '    expired.admission.deadline_unix_micros = now_ms * 1_000;\n'
    insertion = ('    expired.admission.observed_at_unix_micros =\n'
                 '        now_ms.checked_sub(1).expect("positive host time") * 1_000;\n')
    assert previous.count(needle) == 1
    current = previous.replace(needle, insertion + needle)
    assert current.replace(insertion, '') == previous
    path.write_text(current)
    delta = 'diff --git a/' + FIXTURE + ' b/' + FIXTURE + '\n'
    delta += ''.join(difflib.unified_diff(previous.splitlines(True), current.splitlines(True),
                                        fromfile='a/' + FIXTURE, tofile='b/' + FIXTURE))
    write_new(ROOT / 'expired-admission-fixture-v1.patch', delta.encode())
    git('diff', '--check')
    final_patch = git('diff', '--binary', '--abbrev=10', 'HEAD')
    candidate_sha = sha(final_patch)
    patch_path = ROOT / ('patch-runtimefix-' + candidate_sha[:12] + '.patch')
    write_new(patch_path, final_patch)
    files = {name: identity((SOURCE / name).read_bytes()) for name in old['files']}
    changed_from_c8 = [name for name in files if files[name] != c8_files[name]]
    assert changed_from_c8 == [FIXTURE]
    assert len(files) == 17
    assert set(git('diff', '--name-only', 'HEAD').decode().splitlines()) == set(files)
    final_identity = {
        'schema': 'hepta-runtime-fixture-recovery-candidate-v1',
        'base_commit': BASE, 'previous_candidate_patch_sha256': C8,
        'patch_sha256': candidate_sha, 'patch': {'path': str(patch_path), **identity(final_patch)},
        'files': files,
        'fixture_delta': {'path': str(ROOT / 'expired-admission-fixture-v1.patch'), **identity(delta.encode())},
        'changed_from_c8': changed_from_c8, 'production_changes_from_c8': False,
        'assertions_or_deadline_or_real_authbus_WAL_gates_changed': False,
        'fixture_observed_at': '(now_ms - 1) * 1000, checked subtraction',
        'fixture_deadline': 'unchanged: now_ms * 1000',
        'required_additional_test': 'current_durable_run_start_requires_live_owner_trust',
        'complete_workspace_available_here': False, 'not_a_build_or_test_pass': True,
        'scope': '17 exact changed source files, recovered from original failed evidence and pinned GitHub baseline blobs.',
    }
    identity_path = ROOT / 'RUNTIMEFIX_SOURCE_IDENTITY.json'
    write_new(identity_path, jbytes(final_identity))
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {
        'status': 'source_recovered_and_fixture_candidate_prepared_not_tested',
        'base_commit': BASE, 'recovered_bd3_sha256': sha(normalized_bd3),
        'recovered_c8_sha256': sha(normalized_c8), 'candidate_patch_sha256': candidate_sha,
        'patch': final_identity['patch'], 'fixture_delta': final_identity['fixture_delta'],
        'identity': {'path': str(identity_path), **identity(identity_path.read_bytes())},
        'source': str(SOURCE), 'files': 17,
        'commands': commands, 'wall_seconds': time.monotonic() - start,
        'child_user_cpu_seconds': after.ru_utime - before.ru_utime,
        'child_system_cpu_seconds': after.ru_stime - before.ru_stime,
        'remote_H_calls': 0, 'rust_executions': 0,
    }
    write_new(ROOT / 'RECOVERY_PREPARED.json', jbytes(receipt))
    print(json.dumps({'receipt': receipt, 'fixture_delta': delta}, sort_keys=True))

if __name__ == '__main__':
    main()
