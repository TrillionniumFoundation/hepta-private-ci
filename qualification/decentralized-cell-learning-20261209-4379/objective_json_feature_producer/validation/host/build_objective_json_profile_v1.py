from pathlib import Path
import base64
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
out = root / 'objective-json-feature-v1'
out.mkdir(exist_ok=False)
payload = json.loads(zlib.decompress(base64.b64decode(sys.stdin.read(), validate=True)))
env = os.environ.copy()
env['PATH'] = '/home/qian-qi/.cargo/bin:' + env.get('PATH', '')
env['CARGO_TARGET_DIR'] = str(root / 'target')
env['CARGO_BUILD_JOBS'] = '2'
result = {'ok': False, 'stages': [], 'scope': 'five new canonical JSON input profile tests only; native-byte and prior Episode tests are not repeated', 'learned_encoder_calls': 0, 'new_user_episodes': 0}
protected = {}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2) + '\n')

def git(*args):
    return subprocess.check_output(['/usr/bin/git', *args], cwd=repo)

def command(name, args):
    print(json.dumps({'stage': name, 'status': 'started'}), flush=True)
    started = time.perf_counter()
    with (out / (name + '.log')).open('wb') as stream:
        done = subprocess.run(args, cwd=repo / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT)
    stage = {'name': name, 'args': args, 'returncode': done.returncode, 'wall_seconds': time.perf_counter() - started}
    result['stages'].append(stage)
    print(json.dumps(stage), flush=True)
    if done.returncode:
        print((out / (name + '.log')).read_text(errors='replace')[-14000:], flush=True)
        raise RuntimeError(name + ' failed')

try:
    assert git('rev-parse', 'HEAD').decode().strip() == payload['base']
    assert json.loads((root / 'hcsn-consumer-v2-final-gates/RESULT.json').read_text())['ok']
    assert sha((repo / 'codex-rs/Cargo.lock').read_bytes()) == payload['cargo_lock_sha256']
    for row in payload['qualified_source_guards']:
        assert sha((repo / row['path']).read_bytes()) == row['sha256'], row['path']
    for row in payload['files']:
        path = repo / row['path']
        raw = base64.b64decode(row['content_base64'], validate=True)
        assert sha(raw) == row['source_sha256']
        if row['prior_sha256'] is None:
            assert not path.exists(), row['path']
        else:
            assert sha(path.read_bytes()) == row['prior_sha256'], row['path']
    write_json(out / 'SOURCE_INPUT.json', payload)
    for row in payload['files']:
        (repo / row['path']).write_bytes(base64.b64decode(row['content_base64'], validate=True))
    command('json-test', ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '--lib', '-E', 'test(objective_json_features)'])
    owned = {row['path'] for row in payload['files']}
    names = git('ls-files', '--cached', '--others', '--exclude-standard', '-z', 'codex-rs').decode().split('\0')
    protected = {name: (repo / name).read_bytes() for name in names if name.endswith('.rs') and name not in owned}
    command('json-fix', ['/home/qian-qi/.cargo/bin/just', 'fix', '-p', 'codex-hepta-agentd', '--lib'])
    write_json(out / 'POST_FIX_SOURCE.json', {'files': [{'path': row['path'], 'sha256': sha((repo / row['path']).read_bytes()), 'content_base64': base64.b64encode((repo / row['path']).read_bytes()).decode()} for row in payload['files']]})
    command('fmt', ['/home/qian-qi/.cargo/bin/just', 'fmt'])
    result['ok'] = True
except Exception as error:
    result.update(error=str(error), traceback=traceback.format_exc())
finally:
    excluded = []
    for name, before in protected.items():
        after = (repo / name).read_bytes()
        if after != before:
            excluded.append({'path': name, 'before_sha256': sha(before), 'after_sha256': sha(after), 'before_base64': base64.b64encode(before).decode(), 'after_base64': base64.b64encode(after).decode()})
            (repo / name).write_bytes(before)
    write_json(out / 'EXCLUDED_UNRELATED_CHANGES.json', excluded)
    final = []
    for row in payload['files']:
        raw = (repo / row['path']).read_bytes()
        final.append({'path': row['path'], 'pretest_sha256': row['source_sha256'], 'sha256': sha(raw), 'bytes': len(raw), 'lines': len(raw.splitlines()), 'content_base64': base64.b64encode(raw).decode()})
    write_json(out / 'FINAL_SOURCE.json', {'files': final})
    result.update(final_files=[{key: value for key, value in row.items() if key != 'content_base64'} for row in final], excluded_unrelated_files=[row['path'] for row in excluded], git_status=git('status', '--short').decode(), tests_not_rerun_after_fix_or_fmt=True, guarded_sources_match=all(sha((repo / row['path']).read_bytes()) == row['sha256'] for row in payload['qualified_source_guards']))
    write_json(out / 'RESULT.json', result)
    archive = root / 'objective-json-feature-v1-originals.tar.xz'
    with tarfile.open(archive, 'x:xz') as tar:
        for path in sorted(out.rglob('*')):
            if path.is_file():
                tar.add(path, arcname=str(path.relative_to(root)), recursive=False)
    print(json.dumps({'result': result, 'archive': str(archive), 'archive_bytes': archive.stat().st_size, 'archive_sha256': sha(archive.read_bytes())}), flush=True)
sys.exit(0 if result['ok'] else 1)
