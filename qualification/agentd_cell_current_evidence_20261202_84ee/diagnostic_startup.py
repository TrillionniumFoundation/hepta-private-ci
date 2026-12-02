"""Capture the real startup error without changing the failing owner setup."""
from pathlib import Path
import hashlib
import json
import subprocess
import time

ROOT = Path('/home/qian-qi/agentd-cell-current-evidence-84ee')
Q = ROOT / 'qualification/agentd_cell_current_evidence_20261202_84ee/preflight'
EXPECTED = '61830c749b1b30481cb592d7b541b583ff8364ce'
DIAGNOSTIC = '325c0ea07a05e3e147ea18f3fc0a889f9a6ea7d0'
BUNDLE = Path('/home/qian-qi/agentd-cell-startup-diagnostic-84ee.bundle')
RUNNER = '/home/qian-qi/agentd-cell-current-evidence-84ee-run.py'


def main():
    with (Q / 'diagnostic-campaign-started.json').open('x') as stream:
        json.dump({'expected_source_head': EXPECTED, 'diagnostic_commit': DIAGNOSTIC,
                   'started_unix': time.time(), 'purpose': 'Expose the real run error; preserve the failing duplicate-state fixture and all gates.'}, stream)
    records = []

    def run(args):
        result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        record = {'command': args, 'exit_code': result.returncode,
                  'stdout': result.stdout, 'stderr': result.stderr}
        records.append(record)
        (Q / 'diagnostic-source-commands.json').write_text(json.dumps(records, indent=2) + '\n')
        assert result.returncode == 0, record
        return result.stdout

    assert run(['git', 'rev-parse', 'HEAD']).strip() == EXPECTED
    assert not run(['git', 'diff', '--name-only']).strip()
    assert hashlib.sha256(BUNDLE.read_bytes()).hexdigest() == '0413c504348b8ef5d54995c882cb431f0647bb88c6fe5b96d86eef5e87318d5d'
    run(['git', 'fetch', str(BUNDLE), 'refs/heads/integration/agentd-cell-current-evidence-20261202-84ee:refs/remotes/local/agentd-cell-startup-diagnostic-84ee'])
    run(['git', 'merge', '--no-ff', DIAGNOSTIC, '-m', 'Merge diagnostic-only host startup reporting into frozen candidate'])
    head = run(['git', 'rev-parse', 'HEAD']).strip()
    campaign = {'source_head': head, 'source_parent': EXPECTED,
                'diagnostic_commit': DIAGNOSTIC, 'stage': 'same-source binary build'}
    (Q / 'diagnostic-campaign.json').write_text(json.dumps(campaign, indent=2) + '\n')
    print(json.dumps(campaign), flush=True)
    result = subprocess.run(['/usr/bin/python3', RUNNER, 'build', '2', head], cwd=ROOT)
    campaign['build_exit_code'] = result.returncode
    if result.returncode == 0:
        campaign['stage'] = 'original focused gate with startup error reporting'
        (Q / 'diagnostic-campaign.json').write_text(json.dumps(campaign, indent=2) + '\n')
        result = subprocess.run(['/usr/bin/python3', RUNNER, 'focused', '3', head,
                                 '--build-attempt', '2'], cwd=ROOT)
        campaign['focused_exit_code'] = result.returncode
    campaign['stage'] = 'finished'
    (Q / 'diagnostic-campaign.json').write_text(json.dumps(campaign, indent=2) + '\n')
    print(json.dumps(campaign), flush=True)
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
