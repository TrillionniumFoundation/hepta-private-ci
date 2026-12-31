"""Validate the exact runtime-fixture candidate with a short owned TMPDIR and real CLI."""
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path('/home/qian-qi/hepta-cell-audit-222d-20261227')
DRIVER_SHA = 'b7b498d4072a5a9ff82e0314e7ef91d02caa807415cb63bf8b72ee56b3e03d76'
PREVIOUS_SHA = 'c8f88207ae0a9022fb78fe4febde1a7de2e2d4fa5d083ef1136fab4b768a3752'
PREVIOUS = ROOT / 'objective-validation-compilefix-c8f882-v1'
TARGET = ROOT / 'objective-validation-bd3b-v1/target'
SHORT_TMP = Path('/tmp/h222d-obj4')
RUN_NAME = 'objective-validation-runtimefix-v1'

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def identity(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError('not a regular file: ' + str(path))
    return {'bytes': path.stat().st_size, 'sha256': sha(path)}

def verify(path, expected):
    actual = identity(path)
    if actual != {'bytes': expected['bytes'], 'sha256': expected['sha256']}:
        raise RuntimeError('identity differs: ' + str(path))
    return actual

def main():
    if len(sys.argv) != 3 or sys.argv[2] != RUN_NAME:
        raise SystemExit('usage: remote_validate_runtime_resume_v1.py MANIFEST ' + RUN_NAME)
    manifest_path = Path(sys.argv[1]).resolve()
    if manifest_path.parent != ROOT:
        raise RuntimeError('manifest is outside the owned task root')
    manifest = json.loads(manifest_path.read_text())
    previous = manifest['observed_runtime_failure']
    if previous['run_name'] != PREVIOUS.name:
        raise RuntimeError('unexpected runtime predecessor')
    result_path = PREVIOUS / 'evidence/RESULT.json'
    result_identity = verify(result_path, previous['result'])
    archive_identity = verify(PREVIOUS / 'evidence.tar.gz', previous['evidence_archive'])
    supplemental = ROOT / 'objective-runtime-failure-c8f882-v1/evidence.tar.gz'
    supplemental_identity = verify(supplemental, previous['supplemental_evidence_archive'])
    junit_path = ROOT / 'objective-runtime-failure-c8f882-v1/evidence/test.junit.xml'
    verify(junit_path, previous['junit'])
    cases = ET.parse(junit_path).getroot().findall('.//testcase')
    failed = sum(c.find('failure') is not None or c.find('error') is not None for c in cases)
    if len(cases) != 331 or failed != 35:
        raise RuntimeError('prior actual test counts changed')
    prior = json.loads(result_path.read_text())
    tests = [s for s in prior['stages'] if s['name'] == 'test']
    if (prior['status'] != 'failed' or prior['candidate_patch_sha256'] != PREVIOUS_SHA
            or len(tests) != 1 or tests[0]['exit_code'] != 100
            or prior['dependencies_unchanged'] is not True):
        raise RuntimeError('predecessor is not the observed real runtime failure')
    normalized = subprocess.run(['git', 'diff', '--binary', '--abbrev=10', 'HEAD'],
                                cwd=PREVIOUS / 'source', capture_output=True, check=True).stdout
    if hashlib.sha256(normalized).hexdigest() != PREVIOUS_SHA:
        raise RuntimeError('predecessor source changed')
    prior_identity = json.loads((ROOT / 'candidate-compilefix-c8f88207ae0a.json').read_text())
    for name, expected in prior_identity['files'].items():
        verify(PREVIOUS / 'source' / name, expected)
    for name in ['source_archive', 'nextest_archive']:
        if prior['inputs'][name] != manifest['inputs'][name]:
            raise RuntimeError('original immutable input changed: ' + name)
    if previous['terminal_job'] != {
            'job_id': '1a2b7afeaf5-d253-3df2e', 'state': 'failed',
            'exit_code': 1, 'timed_out': False}:
        raise RuntimeError('predecessor terminal receipt differs')
    if TARGET.is_symlink() or not TARGET.is_dir():
        raise RuntimeError('owned warm target unavailable')
    if (TARGET / 'nextest/local/junit.xml').exists():
        raise RuntimeError('unexpected shared-target JUnit; do not reuse stale reports')
    driver = ROOT / 'remote_validate_v1.py'
    if identity(driver)['sha256'] != DRIVER_SHA:
        raise RuntimeError('standard driver changed')
    verify(Path(__file__), manifest['inputs']['resume_wrapper'])
    spec = importlib.util.spec_from_file_location('hepta_standard_validation_v1', driver)
    standard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(standard)
    original = standard.Validation

    class RuntimeResume(original):
        def __init__(self, run, *args):
            super().__init__(run, *args)
            SHORT_TMP.mkdir(mode=0o700)
            (run / 'target').symlink_to(TARGET, target_is_directory=True)
            self.env['CARGO_TARGET_DIR'] = str(TARGET)
            self.env['TMPDIR'] = str(SHORT_TMP)
            self.report['environment']['CARGO_TARGET_DIR'] = str(TARGET)
            self.report['environment']['TMPDIR'] = str(SHORT_TMP)
            self.report['cache_resume'] = {
                'previous_validation_status': 'failed',
                'previous_test_exit_code': 100,
                'previous_actual_tests': 331,
                'previous_passed': 296,
                'previous_failed': 35,
                'previous_default_ignored': 6,
                'previous_result_identity': result_identity,
                'previous_evidence_archive_identity': archive_identity,
                'previous_supplemental_evidence_archive_identity': supplemental_identity,
                'previous_candidate_patch_sha256': PREVIOUS_SHA,
                'target': str(TARGET),
                'source_policy': 'fresh extraction from the original verified source archive',
                'previous_source_or_evidence_writes': False,
            }
            self.report['environment_correction'] = {
                'variable': 'TMPDIR', 'value': str(SHORT_TMP),
                'reason': '30 prior tests explicitly failed the Unix-domain SUN_LEN limit',
                'creation': 'create-only private directory mode 0700',
                'sandbox_network_or_credentials_changed': False,
            }
            self.report['host_contention'] = {
                'other_owned_bounded_task_may_overlap': True,
                'observed_cost_is_not_a_dedicated_host_benchmark': True,
            }
            self.report['resume_wrapper_sha256'] = sha(Path(__file__))
            shutil.copyfile(result_path, self.out / 'FAILED_PREDECESSOR_RESULT.json')
            shutil.copyfile(ROOT / 'C8_RUNTIME_CLASSIFICATION.json',
                            self.out / 'FAILED_PREDECESSOR_CLASSIFICATION.json')
            self.save()

        def execute(self, name, command):
            if name != 'test':
                return super().execute(name, command)
            source_root = self.source
            self.report['cli_prerequisite'] = {
                'command': ['cargo', 'build', '--locked', '--profile', 'dev-small',
                            '-p', 'codex-cli', '--bin', 'codex'],
                'cwd': str(source_root / 'codex-rs'),
                'base_commit': self.report['base_commit'],
                'candidate_patch_sha256': self.report['candidate_patch_sha256'],
                'workspace_lock_sha256': sha(source_root / 'codex-rs/Cargo.lock'),
                'cli_manifest_sha256': sha(source_root / 'codex-rs/cli/Cargo.toml'),
                'reason': 'three actual integration tests require the real workspace codex binary',
            }
            self.save()
            try:
                self.source = source_root / 'codex-rs'
                super().execute('build-codex-prerequisite', self.report['cli_prerequisite']['command'])
            finally:
                self.source = source_root
            binary = TARGET / 'dev-small/codex'
            self.report['cli_prerequisite']['binary'] = {'path': str(binary), **identity(binary)}
            self.save()
            try:
                return super().execute(name, command)
            finally:
                candidates = [source_root / 'codex-rs/target/nextest/local/junit.xml',
                              source_root / 'target/nextest/local/junit.xml',
                              TARGET / 'nextest/local/junit.xml']
                found = [p for p in candidates if p.is_file()]
                if found:
                    junit = found[0]
                    shutil.copyfile(junit, self.out / 'ACTUAL_TEST.junit.xml')
                    actual_cases = ET.parse(junit).getroot().findall('.//testcase')
                    outcomes = []
                    for required in manifest.get('required_test_names', []):
                        matched = [c for c in actual_cases
                                   if c.attrib.get('name', '').split('::')[-1] == required]
                        outcomes.append({
                            'name': required, 'matches': len(matched),
                            'passed': len(matched) == 1 and all(
                                matched[0].find(tag) is None for tag in ['failure', 'error', 'skipped']),
                        })
                    self.report['actual_test_observation'] = {
                        'junit': identity(junit), 'testcases': len(actual_cases),
                        'failures_or_errors': sum(c.find('failure') is not None or
                                                 c.find('error') is not None for c in actual_cases),
                        'skipped_nodes': sum(c.find('skipped') is not None for c in actual_cases),
                        'required_outcomes': outcomes,
                    }
                    self.save()

    standard.Validation = RuntimeResume
    return standard.main()

if __name__ == '__main__':
    raise SystemExit(main())
