from pathlib import Path
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback

root = Path('/home/qian-qi/HeptaRuntimeTasks/episode-cellhead-integration-4379-v1')
repo = root / 'repo'
out = root / 'objective-feature-v3'
out.mkdir(exist_ok=False)
payload = json.load(sys.stdin)
result = {'ok': False, 'stages': [], 'scope': 'four corrected Episode join tests only; five feature tests already passed V2',
          'learned_encoder_backend': False, 'new_user_episodes': 0}
env = os.environ.copy()
env['PATH'] = '/home/qian-qi/.cargo/bin:' + env.get('PATH', '')
env['CARGO_TARGET_DIR'] = str(root / 'target')
env['CARGO_BUILD_JOBS'] = '2'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def command(name, args):
    started = time.perf_counter()
    print(json.dumps({'stage': name, 'status': 'started'}), flush=True)
    with (out / (name + '.log')).open('wb') as stream:
        done = subprocess.run(args, cwd=repo / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT)
    item = {'name': name, 'args': args, 'returncode': done.returncode,
            'wall_seconds': time.perf_counter() - started}
    result['stages'].append(item)
    print(json.dumps(item), flush=True)
    if done.returncode:
        print((out / (name + '.log')).read_text(errors='replace')[-18000:], flush=True)
        raise RuntimeError(name + ' failed')

try:
    assert subprocess.check_output(['/usr/bin/git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() == payload['base']
    assert json.loads((root / 'objective-feature-v2/RESULT.json').read_text())['ok'] is False
    rows = []
    for row in payload['files']:
        relative = Path(row['path'])
        assert not relative.is_absolute() and '..' not in relative.parts
        path = repo / relative
        raw = base64.b64decode(row['content_base64'], validate=True)
        assert sha(raw) == row['sha256']
        if row['base_sha256'] is None:
            assert not path.exists(), row['path']
        else:
            assert sha(path.read_bytes()) == row['base_sha256'], row['path']
        if row['role'] == 'exact_baseline_build_context':
            assert subprocess.check_output(['/usr/bin/git', 'hash-object', '--stdin'], input=raw, cwd=repo).decode().strip() == row['baseline_git_blob']
        rows.append((path, raw, row))
    (out / 'SOURCE_INPUT.json').write_text(json.dumps(payload, separators=(',', ':')) + '\n')
    (out / 'SOURCE_INPUT_MANIFEST.json').write_text(json.dumps({
        'base': payload['base'], 'files': [{key: value for key, value in row.items() if key != 'content_base64'} for _, _, row in rows]
    }, indent=2) + '\n')
    for path, raw, _ in rows:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    command('feature-test', ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '--lib', '-E', 'test(objective_semantic_episode_join)'])
    # Preserve unrelated, already-qualified source bytes across baseline Clippy suggestions.
    owned = {row['path'] for _, _, row in rows}
    tracked = subprocess.check_output(['/usr/bin/git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z', 'codex-rs'], cwd=repo).decode().split('\0')
    protected = {name: (repo / name).read_bytes() for name in tracked if name.endswith('.rs') and name not in owned}
    command('feature-fix', ['/home/qian-qi/.cargo/bin/just', 'fix', '-p', 'codex-hepta-agentd', '--lib'])
    command('fmt', ['/home/qian-qi/.cargo/bin/just', 'fmt'])
    excluded = []
    for name, before in protected.items():
        after = (repo / name).read_bytes()
        if before != after:
            excluded.append({'path': name, 'before_sha256': sha(before), 'after_sha256': sha(after),
                             'before_base64': base64.b64encode(before).decode(),
                             'after_base64': base64.b64encode(after).decode()})
            (repo / name).write_bytes(before)
    (out / 'EXCLUDED_UNRELATED_CLIPPY.json').write_text(json.dumps(excluded, separators=(',', ':')) + '\n')
    final = []
    for path, _, row in rows:
        raw = path.read_bytes()
        final.append({'path': row['path'], 'role': row['role'], 'bytes': len(raw), 'lines': len(raw.splitlines()),
                      'pretest_sha256': row['sha256'], 'sha256': sha(raw), 'content_base64': base64.b64encode(raw).decode()})
    (out / 'FORMATTED_SOURCE.json').write_text(json.dumps({'files': final}, separators=(',', ':')) + '\n')
    result.update(ok=True, final_files=[{key: value for key, value in row.items() if key != 'content_base64'} for row in final],
                  excluded_unrelated_files=[row['path'] for row in excluded], tests_not_rerun_after_fix_and_fmt=True)
except Exception as error:
    result.update(error=str(error), traceback=traceback.format_exc())
finally:
    result['git_status'] = subprocess.check_output(['/usr/bin/git', 'status', '--short'], cwd=repo, text=True)
    (out / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)
sys.exit(0 if result['ok'] else 1)
