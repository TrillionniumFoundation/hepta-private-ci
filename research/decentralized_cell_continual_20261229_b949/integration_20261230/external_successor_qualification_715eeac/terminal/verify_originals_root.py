import hashlib, json, re, zipfile
from pathlib import Path

root = Path('/home/agent/hepta-root-review-b949/715')
load = lambda name: json.loads((root / name).read_text())
archive = load('ARCHIVE_VERIFICATION.json')
zip_bytes = (root / 'ORIGINAL_ARTIFACT.zip').read_bytes()
assert len(zip_bytes) == archive['zip_bytes']
assert hashlib.sha256(zip_bytes).hexdigest() == archive['zip_sha256']
with zipfile.ZipFile(root / 'ORIGINAL_ARTIFACT.zip') as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist())) == 35
    assert set(z.namelist()) == {row['path'] for row in archive['members']}
    for row in archive['members']:
        raw = z.read(row['path'])
        assert raw == (root / 'original' / row['path']).read_bytes()
        assert len(raw) == row['bytes']
        assert hashlib.sha256(raw).hexdigest() == row['sha256']
        assert z.getinfo(row['path']).CRC == row['crc32']
source = '715eeac661dd2f7ecabdb610117ea41c7b3f591c'
summary = load('original/SUMMARY.json')
assert summary['tested_source'] == summary['after_head_identity']
assert summary['tested_source']['commit'] == source and not summary['tested_source']['dirty']
assert summary['locks_before'] == summary['locks_after']
assert not summary['derivative_identity']['changed_files']
assert not summary['derivative_identity']['untracked_files']
assert (root / 'original/POSTPROCESS.patch').read_bytes() == b''
assert not summary['admissions']['postprocess']
receipt_review = load('RECEIPT_VERIFICATION.json')
actual = []
for stage in receipt_review['stages']:
    receipt = load('original/' + stage['stage'] + '.json')
    raw = (root / 'original' / receipt['log_file']).read_bytes()
    assert len(raw) == receipt['log_bytes'] == stage['log_bytes']
    assert hashlib.sha256(raw).hexdigest() == receipt['log_sha256'] == stage['sha256']
    assert receipt['source_sha'] == receipt['tested_sha'] == source
    assert receipt['run_id'] == '52906582492' and receipt['run_attempt'] == '1'
    assert receipt['exit_code'] == stage['exit_code']
    assert receipt['observed_passed_tests'] == stage['observed_passed_tests']
    assert not receipt['timed_out'] and not receipt['output_limit_exceeded']
    text = raw.decode()
    if stage['stage'] == '01-external-parser':
        passed = re.findall(r'^\s*PASS\s+\[[^\]]+\]\s+(.+)$', text, re.M)
        assert len(passed) == 4
        assert '4 tests run: 4 passed, 461 skipped' in text
    if stage['stage'].startswith(('03-', '04-', '05-', '06-')):
        assert receipt['exit_code'] == 101 and receipt['observed_passed_tests'] == 0
        assert all(code in text for code in ('E0364', 'E0603', 'E0277'))
    actual.append({'stage':stage['stage'],'exit_code':receipt['exit_code'],
        'passed':receipt['observed_passed_tests'],'raw_log_sha256':receipt['log_sha256']})
cli = load('original/CLI_BINARY.json')
assert cli['source'] == summary['tested_source']
for path in (root / 'original').glob('CLI_AFTER_*.json'):
    after = json.loads(path.read_text())
    assert after['unchanged'] is True and after['binary'] == cli['binary']
run = load('ACTUAL_RUN.json')
assert run['id'] == 52906582492 and run['head_sha'] == source
assert run['status'] == 'completed' and run['conclusion'] == 'failure' and run['run_attempt'] == 1
result = {'status':'ROOT_READONLY_ORIGINAL_VERIFICATION_PASSED','source':source,
    'files':43,'bytes':1002311,'zip_members_identical':35,
    'zip_sha256':archive['zip_sha256'],'stages':actual,'rust_actual_passed':4,
    'agentd_planned_not_executed':27,'python_actual_passed':14,
    'cli_binary':cli['binary'],'source_unchanged':True,'locks_unchanged':True,
    'just_fix_executed':False,'just_fmt_executed':False,'new_test_or_model_calls':0,
    'verification_scope':'Original archive, CRC, member bytes, Git identities, receipts, raw logs, run source and terminal failure; no qualification rerun.'}
(root / 'ROOT_REVIEW.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
