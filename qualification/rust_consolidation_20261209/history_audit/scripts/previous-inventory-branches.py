import collections
import concurrent.futures
import json
from pathlib import Path
import subprocess
import time

ROOT = Path('/workspace/scratch/60d150e34ecd/hepta-private-ci')
OUT = ROOT.parent / 'audit-state'
rows = json.loads((OUT / 'branch-inventory.json').read_text())
main = next(row['sha'] for row in rows if row['name'] == 'main')

def run(*args):
    p = subprocess.run(['git', '-C', str(ROOT), *args], text=True, capture_output=True, timeout=90)
    if p.returncode:
        raise RuntimeError(p.stderr[-1500:] or f'git returned {p.returncode}: {args[:2]}')
    return p.stdout

def classify(sha):
    result = {'sha': sha}
    try:
        bases = run('merge-base', '--all', main, sha).splitlines()
        result['bases'] = bases
        if len(bases) != 1:
            result['classification'] = 'review_multiple_bases'
            return result
        paths = [p for p in run('diff', '--no-renames', '--name-only', '-z', bases[0], sha).split('\0') if p]
        result['paths'] = paths
        result['rust_paths'] = [p for p in paths if p.endswith('.rs') or Path(p).name in ('Cargo.toml', 'Cargo.lock')]
        result['hia_paths'] = [p for p in paths if 'hia' in p.lower() or p.lower().endswith('.hia')]
        result['classification'] = 'protect_hia_delta' if result['hia_paths'] else ('rust_delta' if result['rust_paths'] else ('other_delta' if paths else 'empty_delta'))
    except Exception as e:
        result['classification'] = 'review_error'
        result['error'] = str(e)
    return result

start = time.time()
tips = sorted(set(row['sha'] for row in rows))
results = {}
with (OUT / 'branch-tip-deltas.jsonl').open('w') as stream:
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        pending = {pool.submit(classify, sha): sha for sha in tips}
        for completed, task in enumerate(concurrent.futures.as_completed(pending), 1):
            result = task.result()
            results[result['sha']] = result
            stream.write(json.dumps(result, ensure_ascii=True) + '\n')
            if completed % 500 == 0:
                stream.flush()
                print(json.dumps({'completed': completed, 'total': len(tips), 'elapsed_seconds': round(time.time()-start)}), flush=True)

for row in rows:
    row['delta'] = results[row['sha']]
    row['classification'] = 'keep_main' if row['name'] == 'main' else ('protect_hia_name' if 'hia' in row['name'].lower() else row['delta']['classification'])
(OUT / 'branch-classification.json').write_text(json.dumps(rows, ensure_ascii=True) + '\n')
print(json.dumps({'branches': len(rows), 'counts': dict(collections.Counter(row['classification'] for row in rows)), 'elapsed_seconds': round(time.time()-start)}), flush=True)
