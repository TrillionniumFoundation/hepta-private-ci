"""Apply the observed fixture owner fix and run one prescribed focused gate."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time

ROOT = Path('/home/qian-qi/agentd-cell-current-evidence-84ee')
Q = ROOT / 'qualification/agentd_cell_current_evidence_20261202_84ee/preflight'
EXPECTED = 'af1cc6414034b7bc253d006a8e84b7f0834b5cc7'
FIX = '9e83a1d9bc939dd8fdd030c5ace34e5c4c026dfe'
BUNDLE = Path('/home/qian-qi/agentd-cell-startup-owner-fix-84ee.bundle')
RUNNER = '/home/qian-qi/agentd-cell-current-evidence-84ee-run.py'


def main():
    with (Q / 'owner-fix-campaign-started.json').open('x') as stream:
        json.dump({'expected_source_head': EXPECTED, 'fixture_fix_commit': FIX,
                   'started_unix': time.time(),
                   'purpose': 'Release only the unused fixture prompt owner; retain real run gates.'}, stream)
    records = []

    def run(args):
        result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        record = {'command': args, 'exit_code': result.returncode,
                  'stdout': result.stdout, 'stderr': result.stderr}
        records.append(record)
        (Q / 'owner-fix-source-commands.json').write_text(json.dumps(records, indent=2) + '\n')
        assert result.returncode == 0, record
        return result.stdout

    assert run(['git', 'rev-parse', 'HEAD']).strip() == EXPECTED
    assert not run(['git', 'diff', 'HEAD', '--name-only']).strip()
    assert hashlib.sha256(BUNDLE.read_bytes()).hexdigest() == '3db64e7875e6790d6dbae1e100fdd658fcd676eb201611e727999e40df4f0222'
    run(['git', 'fetch', str(BUNDLE), 'HEAD:refs/remotes/local/agentd-cell-startup-owner-fix-84ee'])
    run(['git', 'merge', '--no-ff', FIX, '-m', 'Merge real-run fixture owner release into qualified host candidate'])
    head = run(['git', 'rev-parse', 'HEAD']).strip()
    roots = {'codex-rs', 'docs', 'scripts', '.github', 'bazel', 'patches', 'third_party', 'tools'}
    files = []
    for entry in subprocess.check_output(['git', 'ls-tree', '-rz', 'HEAD'], cwd=ROOT).split(b'\0'):
        if not entry:
            continue
        meta, raw_name = entry.split(b'\t', 1)
        mode, kind, blob = meta.decode().split()
        name = raw_name.decode()
        if '/' in name and name.split('/', 1)[0] not in roots:
            continue
        assert kind == 'blob', (name, kind)
        path = ROOT / name
        data = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        assert actual == blob, (name, actual, blob)
        files.append({'path': name, 'git_blob': blob, 'bytes': len(data),
                      'sha256': hashlib.sha256(data).hexdigest()})
    manifest = Q / 'owner-fix-git-inputs.json'
    manifest.write_text(json.dumps(files, indent=2) + '\n')
    campaign = {'source_head': head, 'source_parent': EXPECTED, 'fixture_fix_commit': FIX,
                'git_verified_inputs': len(files),
                'manifest_sha256': hashlib.sha256(manifest.read_bytes()).hexdigest(),
                'stage': 'same-source binary build'}
    receipt = Q / 'owner-fix-campaign.json'
    receipt.write_text(json.dumps(campaign, indent=2) + '\n')
    print(json.dumps(campaign), flush=True)
    result = subprocess.run(['/usr/bin/python3', RUNNER, 'build', '3', head], cwd=ROOT)
    campaign['build_exit_code'] = result.returncode
    if result.returncode == 0:
        campaign['stage'] = 'original focused gate with corrected fixture ownership'
        receipt.write_text(json.dumps(campaign, indent=2) + '\n')
        result = subprocess.run(['/usr/bin/python3', RUNNER, 'focused', '4', head,
                                 '--build-attempt', '3'], cwd=ROOT)
        campaign['focused_exit_code'] = result.returncode
    campaign['stage'] = 'finished'
    receipt.write_text(json.dumps(campaign, indent=2) + '\n')
    print(json.dumps(campaign), flush=True)
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
