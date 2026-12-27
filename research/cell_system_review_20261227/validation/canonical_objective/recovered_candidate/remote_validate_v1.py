"""Frozen-input standard validation; run with the H supervisor's 3600s bound."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import posixpath
import re
import resource
import shutil
import subprocess
import sys
import tarfile
import time
import xml.etree.ElementTree as ET

TASK_ROOT = Path('/home/qian-qi/hepta-cell-audit-222d-20261227')


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError('not a regular file: ' + str(path))
    return {'bytes': path.stat().st_size, 'sha256': digest(path)}


def verify(path, expected):
    actual = identity(path)
    if actual != {'bytes': expected['bytes'], 'sha256': expected['sha256']}:
        raise RuntimeError('file identity differs: ' + str(path))
    return actual


def extract(path, destination):
    destination.mkdir()
    with tarfile.open(path, 'r:gz') as archive:
        members = archive.getmembers()
        links = {member.name.rstrip('/') for member in members if member.issym()}
        for member in members:
            name = PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts or not name.parts:
                raise RuntimeError('unsafe archive path: ' + member.name)
            if any(member.name.startswith(link + '/') for link in links):
                raise RuntimeError('archive member traverses a symlink')
            if not (member.isdir() or member.isfile() or member.issym()):
                raise RuntimeError('unsupported archive entry')
            if member.issym():
                target = posixpath.normpath(posixpath.join(str(name.parent), member.linkname))
                if member.linkname.startswith('/') or target == '..' or target.startswith('../'):
                    raise RuntimeError('archive symlink escapes destination')
            if member.mode & 0o7000:
                raise RuntimeError('special permission bits in archive')
        expanded = sum(member.size for member in members if member.isfile())
        if expanded > 2 * 1024**3:
            raise RuntimeError('archive exceeds expansion bound')
        # Inputs are SHA256-verified, the directory is new, and all entry paths,
        # types, symlink targets and symlink ancestors were checked above.
        archive.extractall(destination)
    return {'entries': len(members), 'expanded_bytes': expanded, 'symlinks': len(links)}


def dependencies(source):
    paths = list(source.rglob('Cargo.toml')) + list(source.rglob('Cargo.lock'))
    paths.append(source / 'MODULE.bazel.lock')
    return {str(path.relative_to(source)): digest(path) for path in sorted(paths) if path.is_file() and '.git' not in path.parts}


class Validation:
    def __init__(self, run, manifest, candidate, payloads, manifest_path):
        self.run, self.source, self.out = run, run / 'source', run / 'evidence'
        self.out.mkdir()
        self.started = time.monotonic()
        self.env = dict(os.environ)
        self.env.update(PATH=str(run / 'tools/bin') + ':/home/qian-qi/.cargo/bin:' + self.env.get('PATH', ''), RUSTUP_TOOLCHAIN='1.96.0', RUSTUP_AUTO_INSTALL='0', CARGO_TARGET_DIR=str(run / 'target'), CARGO_BUILD_JOBS='1', CARGO_INCREMENTAL='0', CARGO_NET_RETRY='0', CARGO_HTTP_TIMEOUT='30', TMPDIR=str(run / 'tmp'))
        (run / 'tmp').mkdir()
        self.report = {'schema': 'hepta-owned-host-standard-validation-v1', 'base_commit': manifest['base_commit'], 'candidate_patch_sha256': candidate['patch_sha256'], 'candidate_identity_sha256': digest(payloads['candidate_identity']), 'driver_sha256': digest(Path(__file__)), 'input_manifest_sha256': digest(manifest_path), 'inputs': manifest['inputs'], 'source_scope': manifest['source_scope'], 'host': 'rog', 'run_dir': str(run), 'outer_supervisor_timeout_seconds': 3600, 'stages': [], 'status': 'preparing'}
        self.report['environment'] = {key: self.env.get(key) for key in ['RUSTUP_TOOLCHAIN', 'CARGO_HOME', 'CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL', 'CARGO_NET_OFFLINE', 'HEPTA_NEXTTEST_FULL_METADATA', 'CODEX_SANDBOX_NETWORK_DISABLED', 'CODEX_SANDBOX']}
        self.report['cargo_home_effective'] = self.env.get('CARGO_HOME', str(Path.home() / '.cargo'))
        self.save()

    def save(self):
        write_json(self.out / 'RESULT.json', self.report)

    def execute(self, name, command):
        if time.monotonic() - self.started > 3500:
            raise RuntimeError('no new stage within final supervisor deadline window')
        before, start = resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic()
        print(json.dumps({'stage': name, 'event': 'started', 'command': command}), flush=True)
        with (self.out / (name + '.stdout.log')).open('wb') as stdout, (self.out / (name + '.stderr.log')).open('wb') as stderr:
            process = subprocess.run(command, cwd=self.source, env=self.env, stdout=stdout, stderr=stderr)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        stage = {'name': name, 'command': command, 'exit_code': process.returncode, 'wall_seconds': time.monotonic() - start, 'child_user_cpu_seconds': after.ru_utime - before.ru_utime, 'child_system_cpu_seconds': after.ru_stime - before.ru_stime, 'children_cumulative_maxrss_kib': after.ru_maxrss, 'stdout': name + '.stdout.log', 'stderr': name + '.stderr.log'}
        self.report['stages'].append(stage)
        self.save()
        print(json.dumps({'stage': name, 'event': 'finished', 'exit_code': process.returncode, 'wall_seconds': stage['wall_seconds']}), flush=True)
        if process.returncode:
            raise RuntimeError('stage failed: ' + name)
        return (self.out / (name + '.stdout.log')).read_text()


def main():
    if len(sys.argv) != 3 or not re.fullmatch('[a-z0-9-]+', sys.argv[2]):
        raise SystemExit('usage: remote_validate.py INPUT_MANIFEST.json UNIQUE_RUN_NAME')
    manifest_path = Path(sys.argv[1]).resolve()
    if manifest_path.parent != TASK_ROOT:
        raise RuntimeError('input manifest must be in the owned task root')
    manifest = json.loads(manifest_path.read_text())
    payloads = {}
    for key, expected in manifest['inputs'].items():
        if expected['file'] in {'.', '..'} or Path(expected['file']).name != expected['file']:
            raise RuntimeError('input file must be a basename')
        path = TASK_ROOT / expected['file']
        verify(path, expected)
        payloads[key] = path
    candidate = json.loads(payloads['candidate_identity'].read_text())
    if candidate['base_commit'] != manifest['base_commit'] or candidate['patch_sha256'] != digest(payloads['patch']):
        raise RuntimeError('source, candidate or patch identity differs')
    run = TASK_ROOT / sys.argv[2]
    run.mkdir()
    validation = Validation(run, manifest, candidate, payloads, manifest_path)
    source, out, report = validation.source, validation.out, validation.report
    execute = validation.execute
    dependency_before = None
    try:
        report['source_extraction'] = extract(payloads['source_archive'], source)
        report['tool_extraction'] = extract(payloads['nextest_archive'], run / 'tools')
        dependency_before = dependencies(source)
        write_json(out / 'DEPENDENCIES_BEFORE.json', dependency_before)
        execute('git-init', ['git', 'init', '--quiet'])
        execute('git-autocrlf', ['git', 'config', '--local', 'core.autocrlf', 'false'])
        execute('git-add-baseline', ['git', 'add', '--force', '--all'])
        execute('git-snapshot-baseline', ['git', '-c', 'user.name=Hepta validation', '-c', 'user.email=hepta-validation@local.invalid', '-c', 'commit.gpgSign=false', 'commit', '--quiet', '-m', 'Local validation archive baseline; original source identity is recorded separately'])
        report['local_archive_snapshot_commit'] = execute('git-local-head', ['git', 'rev-parse', 'HEAD']).strip()
        execute('patch-check', ['git', 'apply', '--check', str(payloads['patch'])])
        execute('patch-apply', ['git', 'apply', str(payloads['patch'])])
        execute('git-track-new-paths', ['git', 'add', '--intent-to-add', '--all'])
        report['tested_source_identity'] = {name: verify(source / name, expected) for name, expected in candidate['files'].items()}
        if dependencies(source) != dependency_before:
            raise RuntimeError('patch changed dependency state')
        for name, command in [('rustc-version', ['rustc', '--version']), ('cargo-version', ['cargo', '--version']), ('nextest-version', ['cargo', 'nextest', '--version']), ('clippy-version', ['cargo', 'clippy', '--version']), ('rustfmt-version', ['rustfmt', '--version']), ('just-version', ['just', '--version'])]:
            report[name] = execute(name, command).strip()
        execute('diff-check', ['git', 'diff', '--check'])
        report['status'] = 'running_standard_tests'
        validation.save()
        execute('test', ['just', 'test', '-p', 'codex-hepta-agentd', '--locked', '--retries', '0', '--cargo-profile', 'dev-small'])
        candidates = [run / 'target/nextest/local/junit.xml', source / 'codex-rs/target/nextest/local/junit.xml', source / 'target/nextest/local/junit.xml']
        junits = [path for path in candidates if path.is_file()]
        if not junits:
            raise RuntimeError('zero test exit without a JUnit report')
        junit = junits[0]
        shutil.copyfile(junit, out / 'test.junit.xml')
        cases = ET.parse(junit).getroot().findall('.//testcase')
        failures = sum(case.find('failure') is not None or case.find('error') is not None for case in cases)
        skipped = sum(case.find('skipped') is not None for case in cases)
        report['junit'] = {'sha256': digest(junit), 'testcases': len(cases), 'failures_or_errors': failures, 'skipped': skipped}
        write_json(out / 'TEST_NAMES.json', [case.attrib for case in cases])
        required = manifest.get('required_test_names', [])
        missing = []
        for name in required:
            matched = [case for case in cases if case.attrib.get('name', '').split('::')[-1] == name]
            if len(matched) != 1 or matched[0].find('skipped') is not None:
                missing.append(name)
        report['required_test_names'] = required
        report['missing_or_skipped_required_tests'] = missing
        if not cases or failures or len(cases) == skipped or missing:
            raise RuntimeError('JUnit does not establish a passing suite')
        execute('fix', ['just', 'fix', '-p', 'codex-hepta-agentd', '--locked', '--profile', 'dev-small'])
        execute('fmt', ['just', 'fmt'])
        execute('final-diff-check', ['git', 'diff', '--check'])
        report['status'] = 'standard_commands_passed_pending_final_diff_review'
    except Exception as exc:
        report['status'] = 'failed'
        report['error'] = type(exc).__name__ + ': ' + str(exc)
    finally:
        report['wall_seconds'] = time.monotonic() - validation.started
        report['disk_after'] = dict(zip(['total', 'used', 'free'], shutil.disk_usage(TASK_ROOT)))
        if source.exists():
            dependency_after = dependencies(source)
            report['dependencies_unchanged'] = dependency_after == dependency_before
            write_json(out / 'DEPENDENCIES_AFTER.json', dependency_after)
            report['final_candidate_files'] = {name: identity(source / name) for name in candidate['files'] if (source / name).is_file()}
            if (source / '.git').is_dir():
                with (out / 'FINAL.patch').open('wb') as patch:
                    subprocess.run(['git', 'diff', '--binary', 'HEAD'], cwd=source, env=validation.env, stdout=patch, stderr=subprocess.DEVNULL, check=False)
                report['final_patch_sha256'] = digest(out / 'FINAL.patch')
        if report.get('dependencies_unchanged') is False:
            report['status'] = 'failed'
            report['dependency_state_error'] = 'manifest or lock identity changed'
        validation.save()
        shutil.copyfile(manifest_path, out / 'INPUT_MANIFEST.json')
        shutil.copyfile(payloads['candidate_identity'], out / 'INPUT_CANDIDATE_SOURCE_IDENTITY.json')
        with tarfile.open(run / 'evidence.tar.gz', 'w:gz') as archive:
            archive.add(out, arcname='evidence', recursive=True)
        print(json.dumps({'status': report['status'], 'run_dir': str(run), 'evidence_bytes': (run / 'evidence.tar.gz').stat().st_size, 'evidence_sha256': digest(run / 'evidence.tar.gz')}), flush=True)
    return 0 if report['status'] == 'standard_commands_passed_pending_final_diff_review' else 1


if __name__ == '__main__':
    raise SystemExit(main())
