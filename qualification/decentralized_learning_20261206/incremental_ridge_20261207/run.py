"""Run a bounded qualification and retain failures and exact source hashes."""
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUST = Path('/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin')


def execute(name, command, timeout=240):
    started = time.time()
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    (ROOT / (name + '.stdout.jsonl')).write_text(completed.stdout)
    (ROOT / (name + '.stderr.log')).write_text(completed.stderr)
    entry = {'command': command, 'exit_code': completed.returncode,
             'wall_seconds': time.time() - started,
             'stdout_sha256': hashlib.sha256(completed.stdout.encode()).hexdigest(),
             'stderr_sha256': hashlib.sha256(completed.stderr.encode()).hexdigest()}
    (ROOT / (name + '.command.json')).write_text(json.dumps(entry, indent=2) + '\n')
    print(json.dumps({'name': name, **entry}), flush=True)
    if completed.returncode:
        print(completed.stderr, flush=True)
        raise SystemExit(completed.returncode)


def main():
    manifest = {'machine': platform.platform(), 'python': sys.version, 'files': {}}
    for name in ['ridge.rs', 'qualify.rs', 'native_baseline.rs', 'PROTOCOL.json', 'exact_reference.py', 'run.py']:
        content = (ROOT / name).read_bytes()
        manifest['files'][name] = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()}
    (ROOT / 'SOURCE_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    execute('compile', [str(RUST / 'rustc'), '--edition=2024', '-C', 'opt-level=3', 'qualify.rs', '-o', 'qualify'])
    execute('run', [str(ROOT / 'qualify')])
    execute('exact', [sys.executable, str(ROOT / 'exact_reference.py')])
    records = [json.loads(line) for line in (ROOT / 'run.stdout.jsonl').read_text().splitlines()]
    summaries = []
    for p in [4, 15, 65]:
        timing = {r['mode']: r['seconds'] for r in records if r['kind'] == 'timing' and r['p'] == p}
        median = {mode: sorted(samples)[len(samples) // 2] for mode, samples in timing.items()}
        summaries.append({'p': p, 'median_seconds': median,
                          'stats_native_div_qr_checked': median[1] / median[3],
                          'stats_native_div_qr_kernel_unqualified': median[1] / median[2],
                          'rebuild_div_incremental_stats': median[0] / median[1]})
    output = {'schema': 'hepta.incremental-ridge.observed.v1', 'timing': summaries,
              'quality_records': [r for r in records if r['kind'] != 'timing'],
              'native_integration': False, 'independent_task_quality': False,
              'production_pouw': False, 'end_to_end_training_speedup': False}
    (ROOT / 'OBSERVED.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output), flush=True)


if __name__ == '__main__':
    main()
