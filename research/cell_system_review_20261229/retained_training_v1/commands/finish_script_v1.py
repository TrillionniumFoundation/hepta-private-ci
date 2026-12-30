import datetime
import difflib
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import zipfile

root = pathlib.Path('/var/tmp/hepta-rsi-1596-recovery/no-candidate-22e2')
evidence = pathlib.Path('/var/tmp/hepta-rsi-1596-recovery/no-candidate-22e2-evidence')
tested = json.loads((evidence / 'full_tests_v1/RESULT.json').read_text())
if tested['return_code'] != 0:
    raise RuntimeError('tests did not pass')
for source in tested['source_records']:
    if hashlib.sha256((root / source['path']).read_bytes()).hexdigest() != source['sha256']:
        raise RuntimeError('tested source changed')
paths = [source['path'] for source in tested['source_records'][:6]]
target = evidence / 'finish_v1'
target.mkdir(exist_ok=False)
environment = os.environ.copy()
environment.update(tested['settings'])
environment['PATH'] = '/home/qian-qi/.cargo/bin:' + environment.get('PATH', '')
record = {
    'schema': 'hepta.learning-retained.finish.v1',
    'base_commit': tested['base_commit'],
    'tested_result_sha256': hashlib.sha256((evidence / 'full_tests_v1/RESULT.json').read_bytes()).hexdigest(),
    'started_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'commands': [],
    'test_rerun_after_fix_or_format': False,
}
before = {name: (root / name).read_bytes() for name in paths}
for label, command in [('fix', ['just', 'fix', '-p', 'codex-hepta-learning-artifacts']), ('fmt', ['just', 'fmt']), ('diff_check', ['git', 'diff', '--check'])]:
    start = time.monotonic()
    with (target / (label + '.stdout.txt')).open('wb') as out, (target / (label + '.stderr.txt')).open('wb') as err:
        result = subprocess.run(command, cwd=root / 'codex-rs', env=environment, stdout=out, stderr=err)
    item = {'label': label, 'command': command, 'return_code': result.returncode, 'elapsed_seconds': time.monotonic() - start}
    for stream in ['stdout', 'stderr']:
        data = (target / (label + '.' + stream + '.txt')).read_bytes()
        item[stream] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    item['changed_from_previous'] = []
    for name in paths:
        data = (root / name).read_bytes()
        if data != before[name]:
            item['changed_from_previous'].append(name)
        before[name] = data
    record['commands'].append(item)
    print(json.dumps(item), flush=True)
    if result.returncode:
        record['finished_at_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        (target / 'RESULT.json').write_text(json.dumps(record, indent=2) + '\n')
        sys.exit(result.returncode)
source_records = []
format_diff = []
source_diff = []
with zipfile.ZipFile(evidence / 'full_tests_v1/TESTED_SOURCE.zip') as old, zipfile.ZipFile(target / 'FINAL_SOURCE.zip', 'w', compression=zipfile.ZIP_DEFLATED) as new:
    for name in paths:
        data = (root / name).read_bytes()
        new.writestr(name, data)
        source_records.append({'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + bytes([0]) + data).hexdigest()})
        format_diff.extend(difflib.unified_diff(old.read(name).decode().splitlines(keepends=True), data.decode().splitlines(keepends=True), fromfile='tested/' + name, tofile='final/' + name))
        base = subprocess.run(['git', 'show', tested['base_commit'] + ':' + name], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if base.returncode and not name.endswith(('learning_iteration_no_candidate.rs', 'learning_iteration_no_candidate_tests.rs')):
            raise RuntimeError('existing base source missing')
        original = base.stdout if base.returncode == 0 else b''
        source_diff.extend(difflib.unified_diff(original.decode().splitlines(keepends=True), data.decode().splitlines(keepends=True), fromfile='base/' + name if base.returncode == 0 else '/dev/null', tofile='final/' + name))
(target / 'FORMAT.patch').write_text(''.join(format_diff))
(target / 'SOURCE.patch').write_text(''.join(source_diff))
record['final_sources'] = source_records
record['git_status'] = subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, text=True)
record['files'] = []
for name in ['FINAL_SOURCE.zip', 'FORMAT.patch', 'SOURCE.patch']:
    data = (target / name).read_bytes()
    record['files'].append({'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
record['finished_at_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
(target / 'RESULT.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record, indent=2), flush=True)
