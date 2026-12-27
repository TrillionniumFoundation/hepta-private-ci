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
out = root / 'objective-feature-v1'
out.mkdir(exist_ok=False)
payload = json.load(sys.stdin)
result = {'ok': False, 'stages': [], 'scope': 'new objective semantic feature tests only',
          'learned_encoder_backend': False, 'new_user_episodes': 0}
env = os.environ.copy()
env['PATH'] = '/home/qian-qi/.cargo/bin:' + env.get('PATH', '')
env['CARGO_TARGET_DIR'] = str(root / 'target')
env['CARGO_BUILD_JOBS'] = '2'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def command(name, args):
    started = time.perf_counter()
    with (out / (name + '.log')).open('wb') as stream:
        done = subprocess.run(args, cwd=repo / 'codex-rs', env=env, stdout=stream, stderr=subprocess.STDOUT)
    item = {'name': name, 'args': args, 'returncode': done.returncode,
            'wall_seconds': time.perf_counter() - started}
    result['stages'].append(item)
    print(json.dumps(item), flush=True)
    if done.returncode:
        raise RuntimeError(name + ' failed')

try:
    assert subprocess.check_output(['/usr/bin/git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() == payload['base']
    rows = []
    for row in payload['files']:
        path = repo / row['path']
        raw = base64.b64decode(row['content_base64'], validate=True)
        assert sha(raw) == row['sha256']
        if row['base_sha256'] is None:
            assert not path.exists()
        else:
            assert sha(path.read_bytes()) == row['base_sha256']
        rows.append((path, raw, row))
    (out / 'SOURCE_INPUT.json').write_text(json.dumps(payload, separators=(',', ':')) + '\n')
    (out / 'SOURCE_INPUT_MANIFEST.json').write_text(json.dumps({
        'base': payload['base'], 'files': [{key: value for key, value in row.items() if key != 'content_base64'} for _, _, row in rows]
    }, indent=2) + '\n')
    for path, raw, _ in rows:
        path.write_bytes(raw)
    command('feature-test', ['/home/qian-qi/.cargo/bin/just', 'test', '-p', 'codex-hepta-agentd', '--lib', '-E', 'test(objective_semantic_features)'])
    baseline = repo / 'codex-rs/hepta-intelligence/src/intuition_qualification_v3.rs'
    baseline_before = baseline.read_bytes()
    command('feature-fix', ['/home/qian-qi/.cargo/bin/just', 'fix', '-p', 'codex-hepta-agentd', '--lib'])
    command('fmt', ['/home/qian-qi/.cargo/bin/just', 'fmt'])
    if baseline.read_bytes() != baseline_before:
        (out / 'EXCLUDED_BASELINE_CLIPPY.diff').write_bytes(subprocess.check_output([
            '/usr/bin/git', 'diff', '--', 'codex-rs/hepta-intelligence/src/intuition_qualification_v3.rs'], cwd=repo))
        baseline.write_bytes(baseline_before)
    final = []
    for path, _, row in rows:
        raw = path.read_bytes()
        final.append({'path': row['path'], 'bytes': len(raw), 'lines': len(raw.splitlines()),
                      'pretest_sha256': row['sha256'], 'sha256': sha(raw), 'content_base64': base64.b64encode(raw).decode()})
    (out / 'FORMATTED_SOURCE.json').write_text(json.dumps({'files': final}, separators=(',', ':')) + '\n')
    result.update(ok=True, final_files=[{key: value for key, value in row.items() if key != 'content_base64'} for row in final])
except Exception as error:
    result.update(error=str(error), traceback=traceback.format_exc())
finally:
    result['git_status'] = subprocess.check_output(['/usr/bin/git', 'status', '--short'], cwd=repo, text=True)
    (out / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)
sys.exit(0 if result['ok'] else 1)
