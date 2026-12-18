from pathlib import Path
import base64
import difflib
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import time
import traceback
import zlib

root = Path('/home/qian-qi/HeptaRuntimeTasks/episode-cellhead-integration-4379-v1')
repo = root / 'repo'
out = root / 'objective-feature-v4-gate-recovery'
out.mkdir(exist_ok=False)
payload = json.loads(zlib.decompress(base64.b64decode(sys.stdin.read(), validate=True)))
result = {'ok': False, 'stages': [], 'scope': 'restore unrelated Clippy edits, recover exact baseline Git object, run failed fmt gate only', 'tests_rerun': False, 'fix_rerun': False}
env = os.environ.copy()
env['PATH'] = '/home/qian-qi/.cargo/bin:' + env.get('PATH', '')
env['CARGO_TARGET_DIR'] = str(root / 'target')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git(*args, input=None):
    return subprocess.check_output(['/usr/bin/git', *args], cwd=repo, input=input)

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')

def diff(name, before, after):
    return ''.join(difflib.unified_diff(before.decode().splitlines(True), after.decode().splitlines(True), fromfile='before/' + name, tofile='after/' + name))

try:
    assert git('rev-parse', 'HEAD').decode().strip() == payload['base']
    v3raw = (root / 'objective-feature-v3/RESULT.json').read_bytes()
    v3 = json.loads(v3raw)
    assert [stage['returncode'] for stage in v3['stages']] == [0, 0, 2]
    assert sha(v3raw) == payload['v3_result_sha256']
    v2 = json.loads((root / 'objective-feature-v2/RESULT.json').read_text())
    write_json(out / 'RECOVERY_INPUT.json', payload)
    excluded = []
    for row in payload['baseline_restore']:
        name = row['path']
        assert name not in v2['git_status']
        before = base64.b64decode(row['content_base64'], validate=True)
        after = (repo / name).read_bytes()
        assert sha(before) == row['sha256']
        assert git('rev-parse', 'HEAD:' + name).decode().strip() == row['git_blob']
        assert git('hash-object', '--stdin', input=before).decode().strip() == row['git_blob']
        excluded.append({'path': name, 'baseline_sha256': sha(before), 'clippy_sha256': sha(after), 'baseline_base64': base64.b64encode(before).decode(), 'clippy_base64': base64.b64encode(after).decode(), 'diff': diff(name, before, after)})
        (repo / name).write_bytes(before)
    write_json(out / 'EXCLUDED_UNRELATED_CLIPPY.json', excluded)
    context = payload['baseline_context']
    context_raw = base64.b64decode(context['content_base64'], validate=True)
    assert sha(context_raw) == context['sha256']
    assert (repo / context['path']).read_bytes() == context_raw
    assert git('rev-parse', 'HEAD:' + context['path']).decode().strip() == context['baseline_git_blob']
    assert git('hash-object', '-w', '--stdin', input=context_raw).decode().strip() == context['baseline_git_blob']
    result['restored_baseline_git_blob'] = context['baseline_git_blob']
    guarded = {}
    for row in payload['qualified_source_guards']:
        raw = (repo / row['path']).read_bytes()
        assert sha(raw) == row['sha256'], row['path']
        guarded[row['path']] = raw
    owned_before = {row['path']: (repo / row['path']).read_bytes() for row in payload['owned_source']}
    write_json(out / 'POST_FIX_PRE_FMT_SOURCE.json', {'files': [{'path': name, 'sha256': sha(raw), 'content_base64': base64.b64encode(raw).decode()} for name, raw in owned_before.items()]})
    before_status = git('status', '--short').decode()
    started = time.perf_counter()
    print(json.dumps({'stage': 'fmt', 'status': 'started', 'tests_rerun': False}), flush=True)
    with (out / 'fmt.log').open('wb') as stream:
        done = subprocess.run(['/home/qian-qi/.cargo/bin/just', 'fmt'], cwd=repo / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT)
    result['stages'].append({'name': 'fmt', 'args': ['/home/qian-qi/.cargo/bin/just', 'fmt'], 'returncode': done.returncode, 'wall_seconds': time.perf_counter() - started})
    changed_guarded = []
    for name, before in guarded.items():
        after = (repo / name).read_bytes()
        if after != before:
            changed_guarded.append({'path': name, 'before_sha256': sha(before), 'after_sha256': sha(after), 'diff': diff(name, before, after)})
            (repo / name).write_bytes(before)
    write_json(out / 'GUARDED_SOURCE_CHANGES.json', changed_guarded)
    assert not changed_guarded, 'prior qualified source unexpectedly changed; restored and preserved diff'
    assert done.returncode == 0, 'fmt gate failed'
    final = []
    changes = []
    for row in payload['owned_source']:
        name = row['path']
        raw = (repo / name).read_bytes()
        final.append({'path': name, 'pretest_sha256': row['pretest_sha256'], 'postfix_sha256': sha(owned_before[name]), 'sha256': sha(raw), 'bytes': len(raw), 'lines': len(raw.splitlines()), 'content_base64': base64.b64encode(raw).decode()})
        changes.append({'path': name, 'pretest_to_postfix': diff(name, base64.b64decode(row['pretest_base64'], validate=True), owned_before[name]), 'postfix_to_formatted': diff(name, owned_before[name], raw)})
    write_json(out / 'FORMATTED_SOURCE.json', {'files': final})
    write_json(out / 'OWNED_FIX_FORMAT_DIFFS.json', changes)
    result.update(ok=True, final_files=[{key: value for key, value in row.items() if key != 'content_base64'} for row in final], guarded_sources=payload['qualified_source_guards'], excluded_unrelated_files=[row['path'] for row in excluded], git_status_before_fmt=before_status)
except Exception as error:
    result.update(error=str(error), traceback=traceback.format_exc())
finally:
    result['git_status'] = git('status', '--short').decode()
    write_json(out / 'RESULT.json', result)
    archive = root / 'objective-feature-v4-gate-recovery.tar.xz'
    with tarfile.open(archive, 'x:xz') as tar:
        for path in sorted(out.rglob('*')):
            if path.is_file():
                tar.add(path, arcname=str(path.relative_to(root)), recursive=False)
    print(json.dumps({'result': result, 'archive': str(archive), 'archive_bytes': archive.stat().st_size, 'archive_sha256': sha(archive.read_bytes())}), flush=True)
sys.exit(0 if result['ok'] else 1)
